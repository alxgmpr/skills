# House style

These are the user's standing preferences. Each one came from a correction on a real board. A project's own recorded decisions override this file. This file overrides the generic defaults in the kicad-* skills.

## Schematic

- Power symbols point north, ground symbols point south, and signals flow west to east.
- Use few net labels. Split the design by concern: hierarchical sheets (for example power / supplies / debug / clocks+RF / GPIO), or separate segments on one sheet. Inside a concern, connect with wires and buses. Labels are for naming key nets and for a connector that can't be wired without crossings.
- Draw decoupling as a column above each power pin, with each cap's GND below it.
- Custom multi-unit symbols whose pin rows line up with the headers they feed give straight wires.
- If header pin order is free, follow the chip's pin order. That keeps the layout untangled later.
- Put a no-connect flag on every unused pin. ERC must show zero errors.
- After every restructure, compare the netlist before and after (`kicad-cli sch export netlist` both times, then diff the nets). A schematic tidy must not change connectivity unless that was the point.

## Parts

- Pin numbers, pitch, exposed-pad size, supply pins and land patterns come from the datasheet, with the table or page cited. Never work from memory. If the vendor site blocks downloads, ask the user for the PDF. PDFs go in `ref/`, which is gitignored.
- Prefer KiCad's built-in footprints, and their hand-solder variants. Make a custom footprint only when no stock one matches the datasheet land pattern.
- Every part needs a 3D model. If none exists (some USB-C receptacles), tell the user which file to download. Don't skip it.
- Minimal ferrite beads, only where an app note shows them and we can validate. Otherwise put a 0R series part (same size as the other isolation parts) in that position, and note the deviation once.
- Cost: reuse part numbers from the user's sibling boards' BOM CSVs, and consolidate values (one resistor value where it works, one header strip cut to length).
- The USB-C receptacle shell goes straight to GND, with no RC network.

## Board setup (defaults that worked; adjust per board)

Always set up the net classes before placement, on every board: track width, clearance, via size, a board and schematic color for each class, and a per-net board color by function. Repeat this whenever nets are added. If a board in progress is missing any of them, add them first. Every net except GND, unconnected pins and one-off local nets (CC resistors, LED links) belongs to a class other than Default.

| Netclass | Nets | Track | Clearance | Via | Board color | Schematic color |
|---|---|---|---|---|---|---|
| Default | GND, leftovers | 0.2 | 0.15 | 0.5 / 0.25 | none | none |
| Power | rails, VBUS | 0.4 | 0.15 | 0.6 / 0.3 | `rgb(255, 140, 0)` | `rgb(200, 90, 0)` |
| Supply | per-domain VDD_*, regulator switch node | 0.3 | 0.15 | 0.5 / 0.25 | `rgb(200, 120, 255)` | `rgb(120, 50, 180)` |
| Glitch | DECOUPLE, GLITCH (fault-injection boards) | 0.8 | 0.15 | 0.6 / 0.3 | `rgb(255, 70, 200)` | `rgb(200, 0, 140)` |
| RF | RF pin to antenna connector | fab impedance-calculator width | 0.15 | 0.45 / 0.2 | `rgb(190, 255, 60)` | `rgb(85, 130, 0)` |
| Clock | crystal nets | 0.2 | 0.15 | 0.5 / 0.25 | `rgb(255, 191, 0)` | `rgb(150, 105, 0)` |
| Debug | SWD, SWO, reset, VCOM, trace | 0.2 | 0.15 | 0.5 / 0.25 | `rgb(80, 140, 255)` | `rgb(30, 80, 200)` |
| GPIO | header and trigger nets | 0.2 | 0.15 | 0.5 / 0.25 | `rgb(190, 205, 220)` | `rgb(80, 100, 120)` |

- Track and via sizes are starting values: a board's own recorded sizes win. Colors stay the same on every board. They are chosen for KiCad's default themes (dark board, light schematic).
- Per-net colors go in `net_settings.net_colors` and override the class color on the board. Color by function:

| Nets | Color |
|---|---|
| GND | grey `rgb(130, 130, 130)`; an isolated or second ground gets a distinct grey-teal |
| 5V, VBUS | red `rgb(255, 60, 60)` |
| 3V3 and its inputs | orange `rgb(255, 140, 0)` |
| 1V8 | yellow |
| Other or isolated rails | magenta/purple, one shade per rail: IOVDD `rgb(200, 120, 255)`, AVDD `rgb(150, 100, 255)`, DVDD `rgb(255, 130, 255)`, PAVDD `rgb(215, 60, 160)`, RFVDD `rgb(255, 165, 220)`, VREGVDD `rgb(170, 70, 215)`, DECOUPLE and GLITCH `rgb(255, 70, 200)` |
| Switch nodes | pink-red `rgb(255, 80, 120)` |
| USB D+/D- | green |
| USB CC | light green `rgb(150, 240, 150)` |
| Buses, one hue each | SWD/JTAG and reset blue `rgb(80, 140, 255)`, UART cyan `rgb(0, 225, 255)`, EEPROM/SPI khaki, PTI trace teal `rgb(0, 190, 160)` |
| Crystals | amber `rgb(255, 191, 0)` |
| RF | lime `rgb(190, 255, 60)` |
| GPIO, LED, misc | light grey `rgb(190, 205, 220)` |

- 0.1 mm traces were rejected as too thin. Below 0.2 mm, use 0.15 only to escape fine-pitch pads.
- On 4 layers: In1 is solid GND. In2 is often GND too, with power cut into it as islands: higher-priority zones for each rail (for example +3V3 under the regulator and the IC's supply pins), with the GND pour filling around them. Some boards make all of In2 the main supply. Choose per board and record it. Signals go on the outer layers. Don't route signals across a split in In2 when In1 isn't directly under them.
- Board-edge connectors (USB-C, edge SMA) get a `.kicad_dru` rule that lets their pads sit at the edge. Don't move them inward to silence DRC.

## Placement

- Lay parts out in clean aligned rows and columns, horizontal and vertical, with mirrored pairs about the board centreline (left/right headers, mounting holes, jumper/LED rows).
- Untangle by rotating or flipping parts (headers, jumpers, LED rows) before adding vias. Run signals as parallel buses with staggered 45° fans.
- Decoupling goes as close to its pin as the GND connection allows. Report pin-to-cap distance per domain when grading.

## Routing

- **One GND fill for all GND layers.** Use a single zone on net GND with every GND layer in it (`(layers "F.Cu" "In1.Cu" "B.Cu")`, plus In2 when In2 is GND). Don't make a separate GND zone per layer. Settings that worked: `connect_pads thru_hole_only` (clearance 0.2), min width 0.2, thermal gap and bridge 0.3, hatch edge 0.5. Power islands on In2 are their own higher-priority zones, and the shared GND zone fills around them.
- **Tie the layers with KiCad's Via Stitching generator, not hand-placed vias.** Use one `via_stitch` group on GND over the board outline inset 0.3 mm, Poisson layout, 1.5 mm pitch, 0.5/0.25 vias. It skips pads, tracks and keepouts by itself. The outline is **a simple rectangle over the board** (4 corners, inset 0.3 mm): no slots or cut-outs (corrected 2026-12-08, after a hand-drawn slotted outline dropped a corner and left a third of the board unstitched). Read the outline back and check it has all 4 corners. The fence keeps its own regular rows.
- Connect GND through pours and planes. Don't route GND tracks, and never let a via with a track to a pad replace the pad's pour connection. ("99% of the time it's better to just connect to a pour.") If signals box a pad off from the pour, tell the user; they fix it by hand.
- A GND via right beside a decoupling or RF cap's GND pad (≤0.5 mm, never in the pad), with the pad still solid in the pour, is good: it shortens the cap's loop to the plane. The user, 2026-12-07: "what i wanted to avoid was explicit via-to-gnd that absolved the need for a gnd pour. having both is totally okay and good."
- Use thermal reliefs on PTH pads only. SMD pads, including solder jumpers, connect solid. Add no footprint-level thermal overrides.
- No 90° corners. Use 45° jogs only.
- On 4 layers, THT pins on the GND or supply plane need no tracks.
- QFN exposed pad: a regular via grid (for example 3×3 at 1.0 mm pitch, 0.2 mm drill), not a scattered pattern. Use a windowed paste aperture (for example 2×2) rather than one full-pad opening.

## RF feed

- "The antenna" means the RF output feed (chip RF pin → match → U.FL/antenna). It does not mean a probe or monitor SMA. Name the refdes back to the user before editing.
- Trace width: the fab's impedance calculator for the actual stackup (for example JLC's), single-ended, over the adjacent GND plane. Don't use a field-solver or CPWG number unless the user asks. Put the width in its own netclass.
- The GND via fence is tight, regular and hugging: small vias (0.45/0.2), 0.5 mm pitch, straight rows close to the trace on both sides, with walls hugging the connector's ground pads. A loose 0.75 mm-pitch fence was rejected. Remove random or Poisson stitching vias from that area.
- Add a `.kicad_dru` clearance rule that keeps pours off the RF copper. Neck down only at the chip pad, with a teardrop.

## Silkscreen

- Font on **every** board: Obel Mono Black, bold, for all silk text (refdes, labels, title block). Thin-stroke `line_width` DRC warnings from TrueType text are accepted, so don't raise them.
- All text reads in one direction (horizontal). The exception is a mirrored pair that has no horizontal room.
- Mirror labels about the board centreline wherever the parts are mirrored.
- Keep normal character aspect. Squashed text (for example 1.0 × 0.7) was rejected. If text doesn't fit, it gets smaller, not narrower.
- No text on vias unless we know that we will use filled + capped vias. Nudge the via or the text. Once the user has accepted a specific overlap, leave it and don't flag it again.
- Front title block: part/board name, function, `REV <letter>`, author.
- Debug connectors get a pin legend. A knockout legend whose line pitch matches the connector row pitch works well (`gr_text` with knockout, multiline).

## Revisions

The revision letter bumps only after that revision has actually been fabricated. Every edit before the first order stays REV A.

## Communication

- Report results flat. Give one line for warnings, and only stop for errors.
- When the user asks for a paste format (for example a DigiKey cart paste), give exactly that, not a table.
- After the user edits in KiCad ("ok I made some changes"), their saved board is the new baseline. Re-read it, then check or export. Don't redo your own earlier version.
