"""Import the routed (non-protected) wires and vias of a Freerouting .ses into a KiCad board file.

  uv run python -I ses2pcb.py BOARD.ses BOARD.kicad_pcb [--min-width 0.1] [--skip-net GND ...]

kicad-cli cannot import SES, so this appends segments and vias before the board's closing paren.
Protected wires (locked copper that was exported to the DSN) are skipped, because they are already in the board.
--min-width clamps Freerouting's necked tracks (it necks to 0.095 mm); --skip-net drops tracks on nets
that the planes/pours should carry (GND). SES coordinates: resolution unit / value, y negated.
Re-running it duplicates tracks: import into a fresh copy of the pre-route board.
"""
import os, re, sys, uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import parse, find, first, q, balanced

args = sys.argv[1:]
opt = lambda f: [args[i + 1] for i, a in enumerate(args) if a == f]
pos = [a for i, a in enumerate(args) if not a.startswith('--') and (i == 0 or not args[i - 1].startswith('--'))]
if len(pos) != 2:
    sys.exit(__doc__)
ses_path, pcb_path = pos
MINW = float((opt('--min-width') or ['0.1'])[0])
SKIP = set(opt('--skip-net'))
NS = uuid.UUID('1f0e2d3c-4b5a-4968-8776-a5b4c3d2e1f0')
ses = parse(open(ses_path).read())[0]
routes = first(ses, 'routes')
res = first(routes, 'resolution')
scale = {'um': 1e-3, 'mil': 0.0254, 'mm': 1.0}[str(res[1])] / float(res[2])

def fmt(v):
    v = round(v, 4)
    return str(int(v)) if v == int(v) else ('%.4f' % v).rstrip('0').rstrip('.')

out = []
nw = nv = 0
for net in find(first(routes, 'network_out'), 'net'):
    name = str(net[1])
    if name in SKIP:
        print('skip net', name); continue
    for w in find(net, 'wire'):
        if first(w, 'type') is not None and str(first(w, 'type')[1]) == 'protect':
            continue
        path = first(w, 'path')
        if path is None:
            print('skip', name, str(w)[:80]); continue
        layer, width = str(path[1]), max(float(path[2]) * scale, MINW)
        c = [float(v) * scale for v in path[3:]]
        pts = [(c[i], -c[i + 1]) for i in range(0, len(c), 2)]
        for a, b in zip(pts, pts[1:]):
            if a == b:
                continue
            out.append(f'(segment (start {fmt(a[0])} {fmt(a[1])}) (end {fmt(b[0])} {fmt(b[1])}) (width {fmt(width)}) '
                       f'(layer {q(layer)}) (net {q(name)}) (uuid {q(str(uuid.uuid5(NS, f"s{name}{a}{b}{layer}")))}))')
            nw += 1
    for v in find(net, 'via'):
        if first(v, 'type') is not None and str(first(v, 'type')[1]) == 'protect':
            continue
        m = re.search(r'_(\d+):(\d+)_um', str(v[1]))
        size, drill = int(m[1]) / 1000, int(m[2]) / 1000
        x, y = float(v[2]) * scale, -float(v[3]) * scale
        out.append(f'(via (at {fmt(x)} {fmt(y)}) (size {fmt(size)}) (drill {fmt(drill)}) (layers "F.Cu" "B.Cu") '
                   f'(net {q(name)}) (uuid {q(str(uuid.uuid5(NS, f"v{name}{x}{y}")))}))')
        nv += 1

pcb = open(pcb_path).read()
i = pcb.rindex(')')  # before the board's closing paren
new = pcb[:i].rstrip() + '\n' + '\n'.join(out) + '\n)\n'
assert balanced(new)
open(pcb_path, 'w').write(new)
print('imported', nw, 'segments', nv, 'vias')
