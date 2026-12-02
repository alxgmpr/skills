# Fab, BOM and docs

## Default model: bare PCB + stencil, hand assembly

Unless the project says otherwise, the fab (JLCPCB) makes the **bare board and the stencil only**. Parts come from a distributor (DigiKey by default), and the user assembles by hand with the stencil plus hot air or reflow. So:

- Make **no** fab BOM, **no** CPL/placement file, and no assembly-service files. Don't ask about LCSC numbers or missing JLC BOM presets. Generic export skills (kicad-export, kicad-manufacture) default to an assembly order, so skip those steps.
- Plot paste as-is. **The stencil puts paste on every SMD pad, DNP pads included, on purpose.** Don't strip DNP pads from paste, and don't flag paste-on-DNP.
- Basic vs extended JLC parts doesn't matter. An LCSC field can stay in the schematic but isn't required.

Confirm the model once at project start and record it in project memory. After that, don't ask again.

## Alternative: JLC PCBA

Use this only when the project records that the board is assembled at JLC. Then the JLC outputs are wanted:
- Every assembled part needs an `LCSC` field. Check stock and Basic vs Extended through the JLC/LCSC parts API, and prefer Basic parts (Extended ones carry a setup fee per unique part). Parts JLC can't place, such as hand-solder connectors, are marked DNP for assembly and listed for the user.
- Generate the JLC BOM (`Comment,Designator,Footprint,LCSC`) and CPL (`Designator,Mid X,Mid Y,Layer,Rotation`) with kicad-cli (`pcb export pos --format csv --units mm --side both`). Check the rotation offsets of polarized parts (diodes, ICs, crystals, connectors) against JLC's preview, because KiCad and JLC disagree on some footprints. Record any corrections in the project.
- DNP parts are excluded from the BOM and CPL. Paste on DNP pads is still fine.
- Hand-solder or DigiKey-only parts still go in a DigiKey CSV.

## Fab outputs

If the project already has a fab script (for example `fab/build-jlc.sh`), use it. For a new project, copy `scripts/build-fab.sh` into the project as `fab/build-fab.sh` and run it after every board change the user asks to export. What it does:

1. Runs ERC and DRC (with schematic parity). Only `--severity-error` gates. The full warning report is written to `fab/reports/` and summarized in one line.
2. Plots gerbers for all copper layers (read from the board), paste, silk, mask and Edge.Cuts, plus Excellon drill files (separate PTH/NPTH) and maps.
3. Zips `fab/gerbers/*` into `fab/<project>-jlc.zip`.

Before running it:
- Make sure the board on disk is the one the user means. If KiCad has it open, the user has to save first. A `.lck` file next to the board means KiCad has it open.
- Zones: `kicad-cli pcb drc --refill-zones --save-board` refills zones and regenerates teardrops into the file. Run it only when KiCad does not have the board open.

JLC order notes, which go in ASSEMBLY.md: layer count, size, thickness, stackup name (it sets the RF trace width), and surface finish. Use ENIG for 0.4 mm QFN, because it is flatter than HASL. Also note the stencil side (usually top only, framework off), the smallest drill, track and clearance, and whether impedance control is needed.

JLC capability check (4-layer): min track/space, min via drill and annular ring, hole-to-hole, mask sliver, silk text height and stroke. Text height below JLC's 1.0 mm recommendation can be accepted if the user agrees; record that.

## DigiKey BOM

Write `fab/<project>-bom-digikey.csv` with these columns:

```
Refs,Value,Qty/board,Qty xN,DNP,Manufacturer,MPN,DigiKey PN,Stock,Unit @1 board,Unit @N boards,Ext @N boards,Note
```

- Look up every line with `scripts/dk.py` (DigiKey API v4). Check per-package stock (`QuantityAvailableforPackageType`), not only the top-level number. Never use the website.
- Order quantities: N boards (ask once, then record it), plus about 5 spares of each 0402.
- If a part is out of stock, find a drop-in replacement (same value, size, voltage, dielectric), update the schematic `MPN`/`Manufacturer` fields and the CSV together, and say which part changed.
- Every part carries `MPN` and `Manufacturer` fields in the schematic. The CSV and the schematic must agree, so diff them after a BOM pass.
- When the user wants to order, give the **DigiKey paste format only** (`dk.py paste fab/<bom>.csv`), with one line per part: `qty, DigiKey PN, refs`. No table.
- Parts the user buys elsewhere (for example the MCU from Mouser) stay out of the DigiKey CSV. Add a Note column entry.

## ASSEMBLY.md

Keep it short. Sections:
1. **Order**: what to upload, stackup/finish, stencil, smallest features, and the BOM file. List accepted DRC warnings in one sentence.
2. **Assembly**: the stencil+reflow parts (one line of refs), then a hand-solder table (ref, part, note), then solder jumpers and their default state.
3. **Bring-up**: checks before power (rail-to-GND resistance), current-limited first power, then the project's own first steps (for a salvaged-chip board: read-only lock-state check, then dump, and **never** erase, unlock or recover).

## Docs

`docs/` holds the schematic PDF, the layout PDF and the 3D renders (top and bottom), regenerated with kicad-cli after significant changes. When the user asks only for fab outputs, don't regenerate docs.

## Git

Each board is its own **private** GitHub repo, named after the full part (for example `efr32mg21-carrier`, not `efr32-carrier`). Gitignore `.history/`, `*.kicad_prl`, `*.lck`, `*-backups/`, `fp-info-cache`, `_autosave-*`, `ref/` (vendor PDFs), `tools/` (generator scripts, kept locally and never committed) and `.DS_Store`. Commit fab outputs and docs with the design change that produced them.
