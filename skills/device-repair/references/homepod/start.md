# HomePod (gen 1): start here

Read this first for a first-generation HomePod (2018, A1639). It holds model-level facts and where each unit's records live. The unit folder's `NOTES.md` is the current truth for a unit.

## Unit folders

Repairs live in `~/homepod-gen1-repairs/`, one folder per unit named by serial number, with `README.md` mapping serial to received date, board rev and fault. Until the serial is read the folder is `unknown-<date received>/`. Where to read the serial on a gen-1 unit is not yet recorded [?]; add it here when found.

| Folder | Fault | Has |
|---|---|---|
| `unknown-2026-12-20/` | No power: shorted Schottky | `NOTES.md`, diode photos, `digikey-bom.csv`, `reference/` (nicsfix location photos) |

## Faults seen

| Symptom | Cause | Fix | Source |
|---|---|---|---|
| Dead, no power | Shorted 60 V 5 A Schottky on the amp board, marked `S560` + Diodes logo + date code (Diodes PDS560, PowerDI-5). Date codes 1746K/1748K are the reported bad batches [I] | PDS560-13 or SDT8A60VP5-7D (8 A, lower Vf, same PowerDI-5 footprint). Removed part read short both ways, empty pads open [V] on unit 2026-12-20 | unit notes; nicsfix "HomePod Won't Turn On" |
| "Death farts": loud pops, lost bass, or a buzz then restart | 4 × 10 µF 1206 DC-blocking MLCCs on the amp board, between the DAC and amp chips, pass DC to the woofer as they age [I] (guide author's view; mechanism unproven, see `../mlcc-replacement.md`) | Replace all four: 10 µF, 1206, ≥35 V (50 V preferred, the guide says they sit at ~20–22 V), X7R/X7T. Check the 10 Ω 1 W 1218 resistor beside the woofer connector (Vishay RCL121810R0FKEK) and the woofer coil | nicsfix "Death Farts" |
| Powers up, pops loudly, restarts | Damaged or missing 0201 resistor near the amp's cooling pad | 10 kΩ 0201 | nicsfix |

Locations on the amp board (from the guide's photos, not yet matched on a unit here): the four caps form a vertical column between two of the gold mounting holes; the 10 Ω resistor sits beside the 2-pin woofer connector.

## Tests

- **DC offset at the woofer:** unit on (not standby), idle, woofer connected; meter on DC volts across the pads where the woofer cable enters the woofer. Watch a few seconds for creep. Pass ≤ 50 mV (guide); ~200 mV can trigger a death fart; the amp IC input is rated ±18 mV DC (guide, citing the IR4302 datasheet).
- The amp powers down after ~10 min idle and wakes on audio or "Hey Siri"; a small pop at that transition is normal.
- Heat-gun the amp area while watching the offset to find a leaking cap (guide's method).

## Parts chosen

For the four DC-blocking caps, ranked (stock as of 2026-12-21, see `../mlcc-replacement.md` for the reasoning):

1. TDK CGA5L1X7R1H106K160AE (new code …KT0Y0S): X7R 50 V, AEC-Q200, soft termination. Out at DigiKey/Mouser; found as US distributor surplus on eBay.
2. TDK C3216X6S2A106K160AC: 100 V X6S, most voltage margin; out everywhere checked.
3. TDK CGA5L1X7R1H106KT0Y0N (= …K160AC [I]): X7R 50 V AEC-Q200, standard termination. LCSC C531431.
4. Murata GRM31CD71H106KE11L: X7T 50 V commercial. DigiKey.
5. Murata GRT31CR61H106KE01K: X5R 50 V AEC-Q200; fine if the board stays well under 85 °C.

Rejected: 25 V parts (too little margin at ~20 V, even KEMET's flex-term automotive C1206X106J3RACAUTO), X5R general parts, Cal-Chip rebrands sold by the reel only, lesser-known Chinese brands.

## References

- nicsfix guides: `https://nicsfix.com/homepod-death-farts.html`, `https://nicsfix.com/homepod-wont-turn-on.html` (not yet read in full).
