"""Build a first-pass KiCad 10 board from a schematic netlist, without pcbnew/IPC.

Use it only to create a board (or to rebuild one nobody has edited yet). Once the user has
touched the board in KiCad, their saved file is the baseline: edit it, never regenerate it.

  uv run python -I netlist2pcb.py dump-placement BOARD.kicad_pcb > place.json
      ref -> [x, y, rot, side] from an existing board (a sibling to start from, or this one).

  uv run python -I netlist2pcb.py build NET.xml place.json TEMPLATE.kicad_pcb OUT.kicad_pcb
      [--outline X0,Y0,W,H] [--zone NET:LAYER ...] [--lib NICK=DIR.pretty ...]

  NET.xml       kicad-cli sch export netlist --format kicadxml -o NET.xml PROJECT.kicad_sch
  place.json    {"U1": [118, 129, 0, "F"], "J6": [123, 120, 90, "B"], ...}; unplaced parts are
                stacked off-board to the right and reported.
  TEMPLATE      any board whose header to keep (layers, stackup, setup, title block): a blank
                board saved once from KiCad with the right layer count, or a sibling board.
                Its footprints/tracks/vias/zones/graphics are dropped.
  --outline     rectangle on Edge.Cuts (mm). Omit to keep nothing (draw it in KiCad).
  --zone        pour over the outline, NET:LAYER[,LAYER...]; e.g. --zone GND:F.Cu,In1.Cu,B.Cu.
                All layers of one net become ONE multi-layer zone (house style: a single GND fill on
                every GND layer, never one zone per layer). Non-GND zones get a higher priority, so a
                power zone on a shared GND layer cuts its island out of the GND fill (draw its real
                outline in KiCad). Pads connect solid for SMD and with reliefs for PTH only.
                Then add KiCad's Via Stitching (Poisson, 1.5 mm, 0.5/0.25) on GND in the UI.
  --lib         extra footprint library (project libs come from ./fp-lib-table automatically).

Then: kicad-cli pcb drc --refill-zones --save-board OUT.kicad_pcb (fills zones; project files
must sit next to OUT so the netclasses and .kicad_dru apply).

Format facts this relies on (KiCad 10, version 2026xxxx): footprints carry
(transform (translate x y) (rotate r) (scale 1 1)) and local child coordinates; pad and text angles
are ABSOLUTE (local + footprint rotation); nets are named inline, (net "NAME"), with no net table;
back-side parts have local y negated, F/B layers swapped and (justify mirror) on text;
'/' inside auto net names Net-(...) is written {slash}.
"""
import copy
import json
import math
import os
import re
import sys
import uuid
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import Str, balanced, dump, find, first, parse, q  # noqa: E402

KFP = os.environ.get("KICAD_FOOTPRINT_DIR", "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")
NS = uuid.UUID("5d1c1f40-7a0e-4c8b-9d0e-6f1b2a3c4d5e")


def U(*k):
    return str(uuid.uuid5(NS, "/".join(str(x) for x in k)))


def fmt(v):
    v = round(float(v) + 0.0, 4)
    return str(int(v)) if v == int(v) else ("%.4f" % v).rstrip("0").rstrip(".")


def rot(x, y, r):
    a = math.radians(r)
    return (x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a))


FLIPL = {}
for a, b in [("F.Cu", "B.Cu"), ("F.Mask", "B.Mask"), ("F.Paste", "B.Paste"), ("F.SilkS", "B.SilkS"),
             ("F.CrtYd", "B.CrtYd"), ("F.Fab", "B.Fab"), ("F.Adhes", "B.Adhes")]:
    FLIPL[a], FLIPL[b] = b, a


def flip_tree(e):
    """Mirror a footprint child (local coords) to the back: y -> -y, angles negated, layers swapped."""
    if not isinstance(e, list) or not e:
        return
    if e[0] in ("at", "start", "end", "mid", "center", "xy") and len(e) >= 3:
        e[2] = fmt(-float(e[2]))
        if e[0] == "at" and len(e) >= 4:
            e[3] = fmt(-float(e[3]))
    if e[0] == "effects":
        j = first(e, "justify")
        if j is None:
            e.append(["justify", "mirror"])
        elif "mirror" not in [str(v) for v in j[1:]]:
            j.append("mirror")
    if e[0] in ("layer", "layers"):
        for i in range(1, len(e)):
            if str(e[i]) in FLIPL:
                e[i] = Str(FLIPL[str(e[i])])
    for c in e[1:]:
        flip_tree(c)


# ---------------------------------------------------------------- libraries
def lib_dirs(project_dir, extra):
    dirs = {}
    t = os.path.join(project_dir, "fp-lib-table")
    if os.path.exists(t):
        for name, uri in re.findall(r'\(name "?([^")\s]+)"?\).*?\(uri "?([^")\s]+)"?\)', open(t).read()):
            dirs[name] = uri.replace("${KIPRJMOD}", project_dir)
    for kv in extra:
        k, v = kv.split("=", 1)
        dirs[k] = os.path.expanduser(v)
    return dirs


def load_fp(lib_id, dirs):
    lib, name = lib_id.split(":", 1)
    path = os.path.join(dirs.get(lib, os.path.join(KFP, lib + ".pretty")), name + ".kicad_mod")
    if not os.path.exists(path):
        sys.exit(f"footprint not found: {lib_id} ({path})")
    return parse(open(path).read())[0]


# ---------------------------------------------------------------- netlist
def read_netlist(path):
    root = ET.parse(path).getroot()
    comps, padnet = {}, {}
    for c in root.find("components"):
        props = {p.get("name"): p.get("value") for p in c.findall("property")}
        sp = c.find("sheetpath")
        comps[c.get("ref")] = dict(
            value=c.findtext("value") or "", fp=c.findtext("footprint") or "",
            desc=c.findtext("description") or "", props=props, datasheet=c.findtext("datasheet") or "",
            path=(sp.get("tstamps") if sp is not None else "/") + (c.findtext("tstamps") or "").split()[0],
            sheetname=props.get("Sheetname", ""), sheetfile=props.get("Sheetfile", ""),
            dnp="dnp" in props, exclude_board="exclude_from_board" in props,
            exclude_bom="exclude_from_bom" in props, exclude_pos="exclude_from_pos_files" in props)
    for n in root.find("nets"):
        nm = n.get("name")
        if nm.startswith(("unconnected-(", "Net-(")):
            nm = nm[: nm.index("(") + 1] + nm[nm.index("(") + 1:].replace("/", "{slash}")
        for nd in n:
            padnet[(nd.get("ref"), nd.get("pin"))] = nm
    return comps, padnet


SKIP = ("version", "generator", "generator_version", "layer", "property", "fp_text", "uuid", "attr",
        "embedded_fonts", "tedit", "descr", "tags")


def instance(ref, c, place, padnet, dirs):
    x, y, r, side = place
    t = load_fp(c["fp"], dirs)
    body = [e for e in t[2:] if isinstance(e, list) and (e[0] not in SKIP or (e[0] == "fp_text" and str(e[1]) == "user"))]
    if side == "B":
        for e in body:
            flip_tree(e)
    silk, fab = ("B.SilkS", "B.Fab") if side == "B" else ("F.SilkS", "F.Fab")
    mir = " (justify mirror)" if side == "B" else ""
    ta = fmt(r % 180)  # keep refdes readable: absolute 0 or 90
    out = [f'(footprint {q(c["fp"])}', f'(layer "{"B.Cu" if side == "B" else "F.Cu"}")', f"(uuid {q(U(ref, 'fp'))})",
           f"(transform (translate {fmt(x)} {fmt(y)}) (rotate {fmt(r)}) (scale 1 1))"]
    for k in ("descr", "tags"):
        d = first(t, k)
        if d:
            out.append(f"({k} {q(d[1])})")
    # reference sits at the footprint's own Reference position
    rp = next((e for e in find(t, "property") if str(e[1]) == "Reference"), None)
    rx, ry = (float(first(rp, "at")[1]), float(first(rp, "at")[2])) if rp else (0.0, 0.0)
    if side == "B":
        ry = -ry
    out.append(f'(property "Reference" {q(ref)} (at {fmt(rx)} {fmt(ry)} {ta}) (layer "{silk}") (uuid {q(U(ref, "pref"))}) '
               f"(effects (font (face \"Obel Mono Black\") (size 0.8 0.8) (thickness 0.16) (bold yes)){mir}))")
    out.append(f'(property "Value" {q(c["value"])} (at 0 0 {ta}) (layer "{fab}") (hide yes) (uuid {q(U(ref, "pval"))}) '
               f"(effects (font (size 0.6 0.6) (thickness 0.1)){mir}))")
    for k in ["Datasheet", "Description"] + [k for k in ("Manufacturer", "MPN", "DigiKey PN", "LCSC") if k in c["props"]]:
        v = {"Description": c["desc"], "Datasheet": c["datasheet"]}.get(k, c["props"].get(k, ""))
        out.append(f'(property {q(k)} {q(v)} (at 0 0 0) (layer "{fab}") (hide yes) (uuid {q(U(ref, "p", k))}) '
                   f"(effects (font (size 1 1) (thickness 0.15)){mir}))")
    out.append(f'(path {q(c["path"])})')
    out.append(f'(sheetname {q(c["sheetname"])}) (sheetfile {q(c["sheetfile"])})')
    attr = first(t, "attr")
    a = [str(v) for v in attr[1:]] if attr else []
    for flag, want in (("dnp", c["dnp"]), ("exclude_from_bom", c["exclude_bom"]), ("exclude_from_pos_files", c["exclude_pos"])):
        if want and flag not in a:
            a.append(flag)
        elif not want and flag in a:
            a.remove(flag)
    if a:
        out.append("(attr " + " ".join(a) + ")")
    missing = []
    for e in body:
        e = copy.deepcopy(e)
        if e[0] == "pad":
            num = str(e[1])
            at = first(e, "at")
            ab = ((float(at[3]) if len(at) > 3 else 0.0) + r) % 360
            del at[3:]
            if ab:
                at.append(fmt(ab))
            e[:] = [k for k in e if not (isinstance(k, list) and k and k[0] in ("net", "uuid"))]
            net = padnet.get((ref, num))
            if net:
                e.append(["net", Str(net)])
            elif num and str(e[2]) != "np_thru_hole":
                missing.append(num)
            e.append(["uuid", Str(U(ref, "pad", num, at[1], at[2]))])
        elif e[0] in ("fp_line", "fp_rect", "fp_circle", "fp_arc", "fp_poly", "fp_text"):
            e[:] = [k for k in e if not (isinstance(k, list) and k and k[0] == "uuid")]
            e.append(["uuid", Str(U(ref, "g", len(out)))])
        out.append(dump(e, 1))
    return "\n".join(out) + ")", missing


def zone(net, layers, x0, y0, w, h, priority=0):
    pts = " ".join(f"(xy {fmt(px)} {fmt(py)})" for px, py in [(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)])
    lay = f"(layer {q(layers[0])})" if len(layers) == 1 else "(layers " + " ".join(q(l) for l in layers) + ")"
    pri = f" (priority {priority})" if priority else ""
    return (f"(zone (net {q(net)}) {lay} (uuid {q(U('zone', net, *layers))}) (hatch edge 0.5){pri} "
            f"(connect_pads thru_hole_only (clearance 0.2)) (min_thickness 0.2) (filled_areas_thickness no) "
            f"(fill yes (thermal_gap 0.3) (thermal_bridge_width 0.3) (island_removal_mode 0)) "
            f"(polygon (pts {pts})))")


def build(args):
    opt = lambda flag: [args[i + 1] for i, a in enumerate(args) if a == flag]
    pos = [a for i, a in enumerate(args) if not a.startswith("--") and (i == 0 or not args[i - 1].startswith("--"))]
    net_xml, place_json, template, out_path = pos[:4]
    project_dir = os.path.dirname(os.path.abspath(out_path))
    dirs = lib_dirs(project_dir, opt("--lib"))
    comps, padnet = read_netlist(net_xml)
    place = json.load(open(place_json))

    tpl = parse(open(template).read())[0]
    keep = [e for e in tpl[1:] if isinstance(e, list) and e[0] in
            ("version", "generator", "generator_version", "general", "paper", "title_block", "layers", "setup",
             "property", "embedded_fonts")]
    body = []
    outline = opt("--outline")
    x0 = y0 = w = h = None
    if outline:
        x0, y0, w, h = map(float, outline[0].split(","))
        body.append(f'(gr_rect (start {fmt(x0)} {fmt(y0)}) (end {fmt(x0 + w)} {fmt(y0 + h)}) '
                    f'(stroke (width 0.05) (type solid)) (fill no) (layer "Edge.Cuts") (uuid {q(U("outline"))}))')
    spill_x, spill_y = (x0 + w + 10 if outline else 200.0), (y0 if outline else 100.0)
    unplaced, warn = [], []
    for ref in sorted(comps, key=lambda s: (s.rstrip("0123456789"), int("".join(ch for ch in s if ch.isdigit()) or 0))):
        c = comps[ref]
        if c["exclude_board"] or not c["fp"]:
            continue
        p = place.get(ref)
        if p is None:
            unplaced.append(ref)
            p = [spill_x, spill_y, 0, "F"]
            spill_y += 4
        fp, missing = instance(ref, c, p, padnet, dirs)
        if missing:
            warn.append(f"{ref}: pads with no net in the netlist: {','.join(missing)}")
        body.append(fp)
    zones = {}  # net -> layers, merged so each net is one zone
    for z in opt("--zone"):
        net, lays = z.rsplit(":", 1)
        for l in lays.split(","):
            if l not in zones.setdefault(net, []):
                zones[net].append(l)
    if zones and not outline:
        sys.exit("--zone needs --outline")
    for net, lays in zones.items():
        body.append(zone(net, lays, x0, y0, w, h, priority=0 if net == "GND" else 1))

    text = "(kicad_pcb\n" + "\n".join("\t" + dump(e, 1) for e in keep) + "\n\t" + "\n\t".join(body) + "\n)\n"
    assert balanced(text), "unbalanced output"
    open(out_path, "w").write(text)
    print(f"wrote {out_path}: {len(body)} items, {len(comps)} parts")
    if unplaced:
        print("not in place.json (stacked right of the board):", " ".join(unplaced))
    for line in warn:
        print("warning:", line)


def dump_placement(board):
    b = parse(open(board).read())[0]
    out = {}
    for fp in find(b, "footprint"):
        ref = next((str(p[2]) for p in find(fp, "property") if str(p[1]) == "Reference"), None)
        tr = first(fp, "transform")
        if tr is not None:
            t, rr = first(tr, "translate"), first(tr, "rotate")
            x, y, r = float(t[1]), float(t[2]), float(rr[1]) if rr else 0.0
        else:  # older format: (at x y [r])
            at = first(fp, "at")
            x, y, r = float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0
        out[ref] = [x, y, r, "B" if str(first(fp, "layer")[1]) == "B.Cu" else "F"]
    print(json.dumps(out, indent=1, sort_keys=True))


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "dump-placement":
        dump_placement(sys.argv[2])
    elif len(sys.argv) >= 6 and sys.argv[1] == "build":
        build(sys.argv[2:])
    else:
        sys.exit(__doc__)
