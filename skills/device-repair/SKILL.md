---
name: device-repair
description: Board-level repair and diagnostics of electronic devices at the bench or over a console - dead or boot-looping units, hot chips, shorted rails, smoked FETs, PoE faults, surge damage, UART / U-Boot / SSH, eMMC or SPI flash, identifying a part from its marking, finding a replacement on DigiKey, annotating a board photo with where to probe, or building a bench test worksheet. Has a section per device family; UniFi (UDM Pro / SE, U6 APs, USW switches) so far. Use whenever the user is fixing or probing hardware, sends a board photo, or works in a repair folder (udm-pro-repairs, u6-repair, usw-*), even if they never say "repair".
---

# Device repair

The user repairs electronics, often bought dead or surge-damaged. They do the hands-on work (meter, hot air, programmer); you plan the measurements, read the results, drive the consoles, find parts, and keep the notes. What this skill adds over general knowledge: the bundled tools, the working rules (from corrections given in earlier repairs), and per-family notes. Read only what the task needs.

## Device families

| Family | Start with |
|---|---|
| UniFi (UDM Pro / SE, U6, USW) | `references/unifi/start.md`, then the one model file it points to |
| Apple HomePod (gen 1) | `references/homepod/start.md` |

A new family gets its own `references/<family>/start.md` (unit folders, console basics, model index) plus one file per model, and a row here.

## Tools in this skill

| Need | Use | Read first |
|---|---|---|
| Show where to probe on the photo | `scripts/annotate.py` (grid crop to find coordinates, then draw) | `references/photo-annotation.md` |
| A guided set of bench measurements with live pass/fail | `assets/bench-worksheet.html`, filled in and opened or published | `references/bench-worksheet.md` |
| Stock, price, specs, DigiKey part numbers, BOM | `scripts/dk.py` (DigiKey API; `mouser` / `mouser-search` for Mouser) | `references/parts-sourcing.md` |
| Choosing replacement ceramic caps (MLCC refurb, DC-blocking, decoupling) | - | `references/mlcc-replacement.md` |
| LCSC CSV exports, eBay / surplus listings | - | `references/parts-sourcing.md` |
| UART / U-Boot / boot-log triage / SPI flash and EEPROM | a serial console tool | `references/console.md` |
| Shorted rails, PoE front ends, FET substitution, first power-up | - | `references/fault-finding.md` |
| What is already known about a model or a specific unit | - | the family's `start.md` |
| What a part marking means | - | `references/markings.md` |

## Start of a session

1. Find the unit. Each physical unit has its own folder named by its full serial number (the family's `start.md` says where to read it and how to write it). A unit whose serial isn't known yet goes in `unknown-<date received>/`; rename the folder as soon as the serial turns up (boot log, label, recovery page) and fix any paths that pointed at the old name. Keep a `README.md` at the repair folder's top level mapping each serial to its received date, board revision, and fault.
2. Read what exists before asking or guessing: the folder's `NOTES.md`, any notes or memory your agent keeps for the project, and the family's `start.md` and model file. If a fact might be in an earlier chat (a part number, a pinout, a measurement), search the old sessions before saying it's unknown.
3. Check the serial tool is available. The user's serial MCP server is enabled per project folder, so a new unit folder may not have it. If it's missing, add it for this folder (for Claude Code: `claude mcp add --transport http --scope local serial-mcp http://127.0.0.1:8082/mcp`, then restart the session) or fall back to pyserial / `picocom`.
4. Pin down the symptom and what has been measured so far. Photos and logs the user has saved are in the unit folder; copy photos pasted into chat there too, so the next session has them.

## Working rules

These are the corrections that came up more than once. Each has its reason, so apply the reasoning to cases that aren't listed.

- **Put it on the photo.** Any instruction that involves touching the board comes with a diagram drawn on the photo the user sent, not a text description. The user rotates the board while probing, so "left pad" or "far end" means nothing; name pads by the silkscreen next to them ("the end toward the 'F50' text") and say how to confirm with the meter when the photo can't settle it ("the pad that reads 0-1Ω to C123+ is the rail side").
- **Measurements decide.** When a reading contradicts the current theory, drop the theory. Don't keep building on one suspect (a lost resistor, a hot chip) after the numbers point elsewhere. A hot regulator or PoE controller is usually holding a short downstream: find the load before pulling the chip. A useful format is a table of measurements against hypotheses showing which reading separates them.
- **Mark what is verified.** Tag claims in notes and guides: **[V]** measured or read from a datasheet, **[I]** inferred (from layout, a marking, a typical design), **[?]** unknown. An inference stated as fact ("the P-channel clamp FET", "these caps fail from flex cracking") costs the user time when it's wrong; this includes why a part failed, which stays [?] until the removed part is tested. Empty tinned pads are usually DNP, not missing parts.
- **Use the bench the user has.** Confirm the equipment once and record it in `NOTES.md`. The bench this skill grew up on: a multimeter, hot air and iron, a CH341A with 1.8 V adapter and SOIC clip, an XGecu T76 programmer (in a Windows VM), USB-UART adapters, a managed UniFi PoE switch, and a CC/CV bench supply up to 60 V (enough for 48–54 V PoE rails) with a working current limit; no scope or thermal camera unless stated. Plan unpowered checks first. For first power after a repair, use the supply with a low current limit set, not improvised limiters (resistor patch cables, bulbs).
- **Finish the cold checks before power.** Every check listed as "before fitting" or "before power-up" gets a recorded result first. Before a substitute part goes on, map the footprint pads against the substitute's pinout. Skipping these burned two replacement FETs on one board.
- **Thresholds come from the board.** Take "normal" from a known-good twin (an identical rail, the same part elsewhere on the board, another unit) where one exists, and prefer the diode-mode signature over raw ohms. A generic "above 15Ω is fine" was wrong on a rail whose twin read hundreds.
- **Drive the tools yourself.** With a serial adapter attached, run the U-Boot or shell commands yourself through whatever serial tool you have and report results; don't hand the user commands to paste. Use the DigiKey API for stock and price; the website blocks bots and the credentials already exist. For SSH, generate a fresh key just for this device (never reuse an existing key) and install it yourself over the serial console or the factory-default login. Use only that key, and at the end remove it from the device and delete the local pair.
- **Rule out the bench before the board.** "No link on any port" was the upstream switch's BPDU guard, not dead PHYs. WAN-side SSH is firewalled on consoles. Check the test setup when a symptom appears only at the bench.
- **Cost matters.** Donor boards and eBay pulls are normal. Offer the donor route alongside new parts, and say when a new part plus shipping and tariffs outweighs the unit.
- **Stay on long operations.** During a flash or programmer write, watch it to 100% and through verify. Don't background it or walk away on a timer; a T76 write fails if its VM loses focus.
- **Say when to close up.** State at which step heatsinks, shields, and the case go back on, and what must be tested before that.
- **The user will go off-plan.** They sometimes pull a part you advised leaving. Take the new result as data and re-plan from it.

## Notes

Keep `NOTES.md` in the unit folder current as you go, since the next session starts from it:

- Board identity (model, serial, silkscreen rev, part number sticker, MAC if relevant).
- Parts table: position, marking, identified part, key specs, replacement, each with [V]/[I]/[?].
- Dated entries: symptom, readings, what was removed or fitted, what that ruled in or out, next step.
- Parts currently off the board, and where they are.

If your agent has persistent memory, use it only for things that outlast the unit: a preference, a model-level fact, where a reference lives. Unit status belongs in `NOTES.md`. When a repair teaches something reusable about a model or a method, add it to the family's model file, `references/markings.md`, or the relevant generic reference.

## Cleaning up

Close serial sessions you opened. Leave ports held by other processes alone; check with `lsof /dev/cu.usbserial-*` first. Remove SSH keys you had installed, revert bind-mounts and stopped services on the device, stop any monitor loops you started, and say what was left in place on purpose.
