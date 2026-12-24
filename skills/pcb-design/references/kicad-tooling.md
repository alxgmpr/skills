# KiCad tooling: what works, what bites

KiCad nightly (10.x, board format `2026xxxx`), driven from the CLI. These are the findings from two boards built this way.

## Pick the edit path before touching anything

| Situation | Path |
|---|---|
| KiCad has **this** project open | Ask the user to save and close it, or make the edit through Konnect/IPC, which acts on the live board. Don't write the files. |
| KiCad is open on **another** project | Konnect PCB tools act on *that* live board, so don't use them. Edit the files directly. |
| KiCad closed | Edit the files directly (s-expression scripts), or use Konnect schematic tools. |

Run `scripts/kicad-guard.sh <project dir>` before every direct write. An open KiCad rewrites `.kicad_pro`, `.kicad_pcb` and `.kicad_sch` when it saves, which silently undid direct edits twice: silk changes were lost, and the RF netclass width was reverted. Writing netclasses in `.kicad_pro` is especially exposed. After the user saves and closes, re-read the files before editing. Their save is the baseline.

To see what someone else's save changed: `kicad-cli pcb diff --format text old.kicad_pcb new.kicad_pcb`. KiCad's `.history/` folder is itself a git repo (`git --git-dir=.history/.git log`).

The bundled KiCad has no pcbnew SWIG Python (`import pcbnew` fails), so there is no scripting through pcbnew.

## Schematic

- Konnect MCP works for schematic building: `create_project`, `create_symbol` (multi-unit), `add_hierarchical_sheet`, `batch_place_components`, `batch_add_wire`, `batch_connect_to_net`, `edit_sheet_pin`, `update_symbols_from_library(allow_pin_moves)`, `run_erc`, `render_schematic_png`. Known quirks:
  - `batch_edit_schematic_components` can't **add** new fields (MPN, Manufacturer), so add them with an s-expression edit. A regex over symbol blocks has to stop at the block's own closing paren: `\n\t\(symbol\n\t\t\(lib_id.*?\n\t\)(?=\n)` with DOTALL. Assert the symbol count before and after.
  - `batch_delete` takes `references`/`uuids`. Passing `items` silently deletes nothing.
  - `get_connected_items` takes `schematic`. `get_project_info` takes `path`.
  - `add_schematic_text` double-escapes `\n`.
  - Keep writes to one sheet sequential. Parallel writes lost notes.
  - `download_jlcpcb_database` needs `output_path` and is 344 MB. Ask before downloading.
- Generating a big schematic in Python is fine. Use stable `uuid5` UUIDs so the PCB stays linked across regenerations. Rotated symbol fields want angle 90 with no justify. Set `in_bom no` / `on_board yes` on holes, jumpers and test points, or DRC reports `footprint_symbol_mismatch`.
- Check: `kicad-cli sch erc --severity-error --exit-code-violations`. Netlist for diffs and board generation: `kicad-cli sch export netlist --format kicadxml -o net.xml X.kicad_sch`.

## Board file format (KiCad 10)

- Footprints use `(transform (translate x y) (rotate r) (scale 1 1))` with **local** child coordinates. Local → board: `x = X + lx·cos r + ly·sin r`, `y = Y − lx·sin r + ly·cos r`.
- Pad, property and footprint-text angles are **absolute**: `(at lx ly angle)` has local x,y, but angle 0 means horizontal on the board.
- Nets are named inline (`(net "GND")`) and there is no net table. A `/` inside an auto net name `Net-(…)` is written `{slash}`.
- Back side: local y negated, F/B layers swapped, `(justify mirror)` on text.
- Knockout text: `(layer "B.SilkS" knockout)`. Multiline uses `\n` plus `(line_spacing 1)`.
- GND pour: one `(zone (net "GND") (layers "F.Cu" "B.Cu" "In1.Cu") …)` with one `filled_polygon` per layer after the fill. Small GND zones with `(attr (teardrop …))` and priority 30000+ are teardrops, not pours, so ignore them.
- Via stitching (KiCad 10): `(generated (type via_stitch) (layout 2) (net_name "GND") (pitch 1.5) (templates (template (name "via") (via (size 0.5) (drill 0.25) …))) (outline …) (excluded_positions …) (members <via uuids>))`. Create it in KiCad (Place → Via Stitching), or write the group from a script with an empty `(members)`. A scripted group has **no vias** until KiCad regenerates it (open the board and update the generator). Whether kicad-cli can do that headless is unverified, so before fab, check that the board has stitching vias (`grep -c` the members list) and ask the user to regenerate it if not. The group lists its vias by uuid in `members`. Deleting a via means deleting its uuid from the group too.
- Netclass patterns live in `.kicad_pro` → `net_settings.netclass_patterns`, e.g. `VDD_*`, `*/DECOUPLE`. A pattern on an auto name (`Net-(U1C-RF2G4_IO2)`) breaks if the parts are re-annotated, so name RF nets in the schematic instead.
- Netclass colors are `pcb_color` and `schematic_color` on each entry in `net_settings.classes`, as `"rgb(r, g, b)"`; `rgba(0, 0, 0, 0.000)` means no color. Write `track_width`, `clearance`, `via_diameter` and `via_drill` on every class too. The board shows the colors according to Net Display Options in the Appearance panel (all, ratsnest only, or none), stored per user as `board.net_color_mode` in `.kicad_prl`; set it to 2 (all). Per-net colors are `net_settings.net_colors`, a map from the full net name to `"rgb(r, g, b)"`. Write these files only while KiCad is closed.
- After setting classes, export the netlist (`kicad-cli sch export netlist`) and read each net's `(class ...)` to confirm that the patterns caught the right nets.
- Board Setup minimums are hard floors that `.kicad_dru` rules can't relax. Set board min copper-to-edge to 0, then enforce 0.3 mm in the DRU with an exception for edge connectors. A pad at exactly 0 mm from the edge still counts as a collision.
- Zones: `(connect_pads thru_hole_only …)` gives reliefs on PTH and solid SMD. Library solder jumpers carry footprint-level `zone_connect` overrides, so remove them.
- Check that the text is balanced (`sexpr.balanced`) after every scripted edit, and run DRC.

## Creating the first board

`scripts/netlist2pcb.py` builds a board from the netlist, a placement JSON and a template board (for the header: layers, stackup, setup). It instances library footprints with nets, DNP attributes, MPN fields, outline and pour zones. It has been round-trip-tested: the MG21 netlist plus placement gave 0 parity issues and 0 DRC violations before routing. Start from a sibling board's placement with `dump-placement`.

Use it for creation only. After the user edits the board in KiCad, edit their file and don't regenerate.

Then fill: `kicad-cli pcb drc --refill-zones --save-board X.kicad_pcb`. This also regenerates teardrops and text render caches; `--save-board` without `--refill-zones` didn't save. DRC needs the project files next to the board (`.kicad_pro`, `.kicad_dru`, lib tables, `lib/`), or default rules produce hundreds of bogus errors.

## Routing

The order that works:
1. **Hand pre-routes first, locked**, for everything that matters: the QFN fan-out, the RF feed, crystal lines, supply pins to their first cap, dense header bundles. At 0.4 mm pitch with 0.2 mm tracks, parallel lines can't share a 45° diagonal, so use a staggered fan where each line starts its diagonal 0.4 mm after its neighbour. Bundles to headers work as nested staircases. Keep B.Cu clear under the exposed pad.
2. **Freerouting** for the rest:
   ```
   kicad-cli pcb export specctra -o board.dsn X.kicad_pcb
   java -Djava.awt.headless=true -jar ~/tools/freerouting/freerouting-2.3.0.jar \
        -de board.dsn -do board.ses -mp 200 --gui.enabled=false
   uv run python -I scripts/ses2pcb.py board.ses X.kicad_pcb --skip-net GND --min-width 0.1
   ```
   - Fill zones before exporting. Unfilled zones export nothing, and filled ones become protected copper. Locked tracks export as protected and aren't re-imported.
   - Freerouting routes GND as tracks, which the user rejects. Skip GND on import (`--skip-net GND`) and let the pours connect. If it insists on GND tracks, inject planes into the DSN before the first `    (via `: `(plane GND (polygon In1.Cu 0 x1 y1 …))`.
   - It necks tracks below 0.1 mm (clamped on import), misses clearances by rounding (add margin with `sed 's/(clearance 150)/(clearance 160)/'` in the DSN), starves thermals (DRU `min_resolved_spokes 1`), ignores hand vias and leaves dangling ones. Rerunning from already-imported routes made things worse.
   - Import into a copy of the pre-route board. A re-import duplicates tracks.
   - Freerouting rewrites its user config (`$TMPDIR/freerouting/freerouting.json`) on each run. Tell the user once.
3. **Don't build a router.** One session spent about 4 hours on a custom A* router for a QFN48 fan-out. When Freerouting leaves a dense escape unrouted after two tries, show the user the remaining nets and offer that they hand-route them. They will.

After routing: 45° only (no 90° corners), no GND tracks, no GND vias beside pads. Refill, run DRC, then render the copper layers and look at them before calling the board done.

## kicad-cli output recipes

```
kicad-cli sch export pdf -o docs/X-schematic.pdf X.kicad_sch
kicad-cli pcb export pdf --mode-multipage --layers F.Cu,In1.Cu,In2.Cu,B.Cu \
    --common-layers F.SilkS,Edge.Cuts --include-border-title --scale 0 -o docs/X-layout.pdf X.kicad_pcb
kicad-cli pcb render --side top --quality high -w 1568 --height 1992 -o docs/X-3d-top.png X.kicad_pcb
```
- `-o` must be a file. A directory writes nothing, and `export png -o top.png` creates a directory. Use `--scale 0` (fit), because at scale 1 the board is tiny on the page.
- For quick previews, ImageMagick fails on SVG fonts. Use `pcb export pdf --mode-single` plus `pdftoppm -png -r 300`.

## Parts and libraries

- `scripts/dk.py` handles DigiKey API v4: `pn MPN…`, `search "…"`, and `paste BOM.csv`. Credentials come from the environment or `~/.config/secrets.env` and are never printed. 404 means a bad MPN. Use Mouser's search API (`MOUSER_SEARCH_API_KEY`) as a second source and for parts DigiKey doesn't stock in small quantities.
- Vendor sites (Silicon Labs and others) return 403 to curl. Ask the user for the PDFs right away, with exact titles and document numbers, and check `~/Downloads` first. Don't try curl, then the browser, then asking.
- Footprints: start from the stock library and its HandSolder variant. For a QFN, compare the stock `…_ThermalVias` version to the datasheet land pattern. The MG21 stock footprint was rejected because its vias sat in the paste windows and its pads were short. A custom QFN needs a regular via grid clear of the paste windows. If the footprint is already embedded in a board, edit the board's copy too.
- 3D models: Konnect `create_footprint` leaves `model` empty. Point it at the stock STEP (`${KICAD10_3DMODEL_DIR}/Package_DFN_QFN.3dshapes/…step`). Parts with no model: say so, and suggest a part that has one (the HRO USB-C was swapped for the GCT USB4125).
- Library courtyards are real. Checking courtyards early avoids growing the board late.

## Multi-session coordination

- The user often runs two sessions on one board (one designing, one doing fab or review). Before writing, check whether another session is mid-edit. The user's terminal tool, rex, can show whether another pane is busy (the pane's capture shows `esc to interrupt` while Claude works). Then check `kicad-guard.sh`.
- To hand off, message the other session with the exact edits made and "re-read before writing".
- Concurrent sessions clobbered ASSEMBLY.md and memory files, so re-read before every write to shared docs.
