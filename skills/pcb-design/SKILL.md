---
name: pcb-design
description: End-to-end KiCad board design in the user's house style - requirements and datasheets, parts from DigiKey, hierarchical schematic, board setup, placement, routing, RF feed and via fence, silkscreen pass, design review, and bare-PCB + stencil fab outputs with a DigiKey BOM and ASSEMBLY.md. Use whenever the user starts a new board (carrier, breakout, target, adapter), works in a folder with a .kicad_pro, asks for a layout, routing, untangle, silk, or RF pass, a layout grade, "is it fab ready", JLC gerbers or fab outputs, a DigiKey BOM or cart paste, or a sibling of an existing board, even if they don't say "pcb-design". Its rules override generic kicad-* skill defaults. Mechanics are in its own references/kicad-tooling.md; load a kicad-* or konnect skill only for a mechanic that file doesn't cover.
---

# PCB design

The user designs small boards (chip carriers, breakouts, fault-injection targets) in KiCad nightly. They review in KiCad, edit the board by hand between passes, and assemble by hand. You take the board from requirements to a fab-ready zip, and you keep to their style, which came from corrections on earlier boards. The point of this skill is that those corrections don't need repeating.

## Rules that were each corrected at least once

1. **Project decisions win.** Read the project memory and the project's `fab/ASSEMBLY.md` before any workflow, including another skill's. Something already decided (fab model, quantities, accepted warnings, accepted overlaps) isn't asked again or flagged again. Only errors block. New warnings get one line; warnings the project has already accepted aren't mentioned.
2. **Fab model is a per-board decision.** Bare PCB + stencil with hand assembly is the usual one: no fab BOM, no CPL, no LCSC questions, paste on **every** SMD pad (DNP included), parts from DigiKey. Some boards are assembled at JLC (PCBA) instead. Ask once at intake if the project doesn't say, record it, and follow `references/fab.md` for that model.
3. **GND goes through pours and planes.** Use **one** GND zone shared by all GND layers (not one per layer), tied together by KiCad's Poisson Via Stitching (1.5 mm, 0.5/0.25). No GND tracks: a via plus a track to a pad must never stand in for the pour. A GND via beside a decoupling or RF cap's GND pad, *in addition to* the pad's solid pour connection, is fine and shortens the loop. If signals box a pad off from the pour, tell the user.
4. **Thermal reliefs on PTH only.** SMD connects solid (`connect_pads thru_hole_only`), with no per-footprint overrides.
5. **45° only.** No 90° corners. Default track 0.2 mm (0.1 was too thin).
6. **The user's saved board is the baseline.** Never regenerate over it. Run `scripts/kicad-guard.sh` before any direct file write. An open KiCad silently overwrites your edits.
7. **Resolve "the X" to a refdes** before editing ("the antenna" was the U.FL feed J7, not the SMA J3).
8. **Tight, regular RF fence**, and an RF trace width from the fab's impedance calculator.
9. **REV letter bumps only after a fab order.**
10. **Datasheet, not memory**, for pinouts and land patterns, with a citation. Ask for vendor PDFs straight away, because vendor sites block downloads.
11. **Minimal ferrite beads**, only where an app note shows one and it can be validated; otherwise a 0R in that position.
12. **Answer in the shape asked.** Asked for a paste format, give the paste format and no table.

The full style, with numbers, is in `references/house-style.md`. Before a pass, read only its section (§ Schematic, § Placement, § Routing, § RF feed, § Silkscreen); the rules above cover the rest.

Tooling (KiCad open or closed, Konnect vs direct edits, scripts, Freerouting) is in `references/kicad-tooling.md`. Read that before loading any other KiCad skill: the generic kicad-* and konnect skills mostly repeat it and cost context for the rest of the session.

The Konnect MCP server is enabled per project folder, so a new board folder may not have it. If the `mcp__konnect__*` tools are missing and the work needs them, add it for this folder (for Claude Code: `claude mcp add --scope local konnect -- ~/Documents/KiCad/10.0/3rdparty/plugins/com_github_mixelpixx_konnect/bin/konnect`, then restart the session) or use the direct-edit path in `references/kicad-tooling.md`.

## Flow

| Phase | Do | Load |
|---|---|---|
| 0. Intake | Restate the purpose and constraints. Confirm once: layer count, fab model (bare + stencil, or JLC PCBA), board quantity, assembly side(s). Put vendor PDFs in `ref/` (gitignored). For a sibling board, read the sibling's schematic, board, `fab/` and BOM CSV first, and reuse parts and placement. Record the decisions in project memory. | |
| 1. Parts | Pinout, package and land pattern from the datasheet, cited. Price and stock with `scripts/dk.py` (per-package stock). Reuse sibling-board part numbers and consolidate values. Get the user's sign-off on the part plan. | |
| 2. Schematic | Hierarchical by concern; power north, GND south, west→east; wires over labels; no-connect flags; `MPN`/`Manufacturer` on every part. ERC clean, plus a netlist diff after restructures. | `references/kicad-tooling.md` § Schematic |
| 3. Board setup | Stackup (the fab's named stackup), netclasses on every board, before placement: track width, clearance, via size and colors for each class (house-style § Board setup), `.kicad_dru` (edge, edge connectors, RF pour gap, spokes), zones (In1 GND solid; In2 GND with power islands cut in, or the whole supply). | `references/kicad-tooling.md` |
| 4. Placement | Fixed parts first (connectors, holes, RF connector). Then the IC, its decoupling, crystals and the RF match. Aligned rows, mirrored pairs, headers in chip-pin order. First board: `scripts/netlist2pcb.py`. | layout-placement |
| 5. Routing | Hand pre-route the critical nets (locked), Freerouting for the rest, `ses2pcb.py --skip-net GND`. If a dense fan-out fails twice, offer the user hand-routing; don't build a router. | `references/kicad-tooling.md` |
| 6. RF | Feed width from the fab calculator, its own netclass, named nets, via fence, pour-gap rule. | house-style § RF |
| 7. Silk | Font, one reading direction, mirrored labels, no text on vias, title block, pin legends. | house-style § Silkscreen |
| 8. Review | Grade placement and loop inductance (pin-to-cap distance per domain, return paths, RF, crystals), DRC at all severities, the fab's capability check, schematic↔BOM↔board MPN agreement. Fix what the user approves. | |
| 9. Fab | the project's fab script, or for a new project `scripts/build-fab.sh` → `fab/<proj>-jlc.zip`; DigiKey CSV; `ASSEMBLY.md` (order, assembly, bring-up); docs PDFs and renders; commit to the board's private repo. | `references/fab.md` |

Phases aren't one-way. The user will say "ok I made some changes" many times. Each time: re-read the board from disk without pulling the whole `.kicad_pcb` into context (`kicad-cli pcb drc`, `git diff --stat`, grep the footprints or nets in question), report only what changed or broke, and export if asked.

## Bundled scripts

All Python is stdlib-only. Run it with `uv run --no-project python -I scripts/<x>.py`.

| Script | Purpose |
|---|---|
| `build-fab.sh [dir] [--override]` | ERC/DRC gate (errors only), gerbers + paste + drill for any layer count, zip. Copy into `fab/` of a new project. A project that already has its own fab script keeps using that one. |
| `dk.py pn / search / paste` | DigiKey v4: stock per package, price breaks, specs; `paste BOM.csv` prints cart lines `qty, DK PN, refs` (duplicates merged). |
| `netlist2pcb.py build / dump-placement` | First board from the netlist, placement JSON and a template board (footprints, nets, DNP, fields, outline, pours). |
| `ses2pcb.py` | Import a Freerouting SES (skip plane nets, clamp necked widths). |
| `sexpr.py` | s-expression parse/dump/balance check for scripted edits. |
| `kicad-guard.sh [dir] [--wait]` | Is KiCad holding this project? Wait until it isn't. |

Board-specific generator and routing scripts are never committed. Keep them in the project's `tools/` folder, gitignored, rather than in the scratchpad, so a later session can edit them instead of rewriting them (two boards in a row lost theirs at cleanup). They aren't deleted at cleanup. Say they're there in the final report.

## Finishing a pass

Report flat: what changed, DRC/ERC counts (errors, and warnings in one line), and anything that needs the user's hands (boxed-in pads, a hand-route, a part to download). Don't dramatize or celebrate. Clean up scratch boards, DSN/SES files and background processes. Leave the project with only the intended change.
