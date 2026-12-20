# UniFi: start here

Read this first for any UniFi device, then only the file for the model in hand. These hold model-level facts and where each unit's records live. Unit status changes; the unit folder's notes are the current truth, so read them and treat the summaries here as orientation. Add to the model file when a repair establishes something reusable about a model.

| Model or topic | File |
|---|---|
| UDM Pro, UDM Pro SE: hardware, boot-log signatures, WAN PHY and surge path | `udm-pro.md` |
| UniFi OS consoles: SSH, port testing, locked-unit logs, "unable to retrieve status", eMMC cloning, LCM touchscreen, soak tests | `unifi-os.md` |
| U6 Pro and similar APs: PoE front end | `u6-pro.md` |
| USW switches (Realtek and Broadcom): console, PoE, isolated DC-DC | `switches.md` |

Generic serial, U-Boot, boot-log and SPI/EEPROM work is in `../console.md`; part markings are in `../markings.md`. Add a model file here when a new UniFi model comes in.

UniFi bench notes:

- Console UART is 115200 8N1, 3.3 V, on every model so far.
- "No link on any port" at the bench was the upstream UniFi switch's BPDU guard, not dead PHYs. WAN-side SSH is firewalled on consoles.
- After a clone or a previous owner's config: factory reset before any hardware theory.

## Unit folders

A UniFi serial number is the base MAC address: 12 hex digits, uppercase, no colons (MAC `d0:21:f9:8a:86:84` → folder `D021F98A8684/`). Read it from the U-Boot log (`ethaddr` / the first MAC printed), the LCM or recovery page (`/api/status` `hwaddr`), or the label on the bottom of the case.

| Folder | Unit(s) | Has |
|---|---|---|
| `~/dead-udm` | UDM Pro #1 (lost to torn eMMC pads) | Known-good dumps of all four flash chips, `ch341eeprom` build |
| `~/udm-pro-repairs` | One folder per UDM Pro, named by serial; `README.md` maps serials to old names (new1029, device1128, ...), dates and faults. `unknown-2026-10-19/` = the first eBay unit (113-723-10), `unknown-2026-11-13/` = no UART, serial not read yet | Boot logs (bad, PHY-removed, good), annotated photos, `lcm-fw/` (LCM firmware v2.5.1 backup and v2.5.7) |
| `~/udm-pro-se-repair` | UDM Pro SE | Stress and monitor scripts, monitor log. Contains a private key (`udm_key`): never read or print it |
| `~/u6-repair` | U6 Pro boards 1-3 | Pinout photo; worksheet pages linked from its notes |
| `~/usw-48-poe-repair` | USW-48-PoE (non-Pro) | `NOTES.md`, photos, `digikey-bom.csv`, boot logs |
| `~/usw-48-pro-poe-repair` (was `~/usw-48-repair`) | USW-Pro-48-PoE units #1 (SN e438834cce82) and #2 | `docs/` reference set with [V]/[I]/[?] tags, `measurements.md`, `dump_test_2.bin` (unit #1) |
| `~/usw-enterprise-24` | USW-EnterpriseXG-24 | Marked-up photos, `guide/` worksheet |
| `~/unifi-touchscreens` | LCM coprocessor RE | `protocol.md`, firmware, probe scripts |

These folders are the original author's layout; on another machine, keep the same one-folder-per-unit convention and treat this table as an example. If your agent keeps per-project memory or searchable chat history, check it for a part number or reading before asking the user to repeat it.
