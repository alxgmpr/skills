# Replacing MLCCs

For preventive or repair replacement of ceramic caps (DC-blocking, decoupling, filter). Worked out on the HomePod amp's 10 µF DC-blocking caps (`homepod/start.md`).

## What is fixed, what to choose

Fixed by the board: capacitance (it sets a corner frequency or a filter) and package (the pads). Don't upsize the package to get a better part.

Chosen, in order of what matters for life:

1. **Voltage margin.** Rated voltage well above the working voltage; at least 2×. Margin slows dielectric wear-out (strongly voltage-accelerated) and keeps more capacitance under DC bias: a 10 µF 50 V 1206 at 20 V loses a large share of its capacitance, and a higher-rated part of the same size loses less [I, general MLCC behaviour; get the maker's DC-bias curve for a number]. Reject parts rated near the working voltage even when everything else is excellent.
2. **Temperature rating.** X7R/X7T/X7S (125 °C) over X6S (105 °C) over X5R (85 °C). X7T and X7S differ from X7R only in how far capacitance swings across temperature (X7T +22/−33 %, X7S ±22 %, X7R ±15 %), which barely matters for DC blocking or bulk decoupling. Makers life-test at the rated temperature, so a 125 °C part has more headroom at any given board temperature.
3. **Grade.** Automotive (AEC-Q200) adds thermal-shock, board-flex and life tests over commercial.
4. **Soft (flexible) termination.** A conductive-polymer layer in the terminations absorbs board flex and thermal-cycling stress. Helps only against cracking.
5. **Brand.** Murata, TDK, Samsung, KEMET, Kyocera AVX, Taiyo Yuden. Cal-Chip relabels other makers' parts (source not traceable); skip lesser-known brands for anything you want to last.

Tolerance (5 % vs 10 %) doesn't matter for DC blocking or decoupling; the DC-bias loss dwarfs it.

## Why they fail: say which is unknown

Two mechanisms both fit "aged, worse when hot"; don't state either as the cause without evidence:

- **Cracks** (board flex, screw torque near mounting holes, thermal shock from hand soldering, thermal cycling) → leakage. Soft termination and careful soldering address this.
- **Insulation-resistance wear-out** of the dielectric under DC bias plus heat → leakage that rises steeply with temperature. Voltage margin and lower temperature address this. Suspect it when the original was rated near its working voltage.

To settle it on removal: meter each old cap on the highest ohms range (good climbs to OL; leaky settles at a value), retest warmed with hot air, and inspect the terminations under magnification. Leaky without a visible crack points to wear-out.

## Decoding part numbers

| Maker | Code | Meaning |
|---|---|---|
| TDK | `C` prefix / `CGA` prefix | commercial / automotive (AEC-Q200) [V] |
| TDK | `CGA5L1X7R1H106K160AC` vs `…160AE` | standard vs soft termination [V] (DigiKey features) |
| TDK | new ordering codes `…KT0Y0N` / `…KT0Y0S` | same parts under TDK's new scheme; N = standard, S = soft termination [I] (element14 maps 160AE → T0Y0S) |
| TDK | `CNC…` | low-resistance soft-termination series |
| Murata | `GRM` / `GCM` / `GRT` / `GCJ` | commercial / automotive / automotive (infotainment) / automotive soft termination [I] |
| Murata | last letter `L` / `K` | 180 mm / 330 mm reel; same part [I] |
| KEMET | `C1206X…` vs `C1206C…` | flexible termination vs standard; `…AUTO` suffix = automotive [I] |
| Cal-Chip | `GMX` | soft termination (Cu/Ag polymer, datasheet) [V] |
| Dielectric | `X7R`, `X7T`, `X7S`, `X6S`, `X5R` | see temperature rating above |

## Sourcing

- 10 µF/50 V/X7R/1206 and similar high-CV parts are often out of stock at DigiKey and Mouser. Check both (`scripts/dk.py pn`, `dk.py mouser`), then LCSC (the user exports a search CSV; LCSC stocks TDK automotive parts under the new ordering codes).
- When the user asks for "the best", give both in one answer: the ideal part regardless of stock, and the best part buyable in small quantity today, with the criteria above. Then they can decide whether to hunt (eBay surplus) or order.
- eBay: see `parts-sourcing.md` → Surplus and eBay.

## Fitting

- Swap one at a time so each new cap goes on the same pads. Not polarised.
- Preheat with hot air; don't touch the iron to the ceramic body; let it cool naturally (no air blast, no freeze spray). Hand-soldering thermal shock cracks more MLCCs than flex does.
- Modest fillet: covers the pad and climbs a third to half of the termination. Large fillets pass more board-bending stress into the cap.
- Leaded solder is slightly more compliant than lead-free and helps a little; it doesn't remove flex risk.
- Caps near mounting holes: tighten screws snug and evenly on reassembly.
