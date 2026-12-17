# U6 Pro (PoE front end)

Two PCB generations with different PD controllers:

- **Later rev: MP8009** PD controller. Flyback transformer OEM-marked "EP13 604 2517L" (not a catalogue part; Bourns SM13117EL chosen as the architectural match, pending pad checks: primary 3-4, aux 1-2, paralleled secondaries). Sense resistor 0.1 Ω 1% 1206. Bulk cap CapXon 18 µF/63 V. Six identical bidirectional TVS marked "105J" around the front end (replace with SMAJ58CA class).
- **Earlier rev (©2022 "U6_PRO" silk): U18 = TI LM5072MH-80.** Pins: 1 RT, 2 SS, 3 VIN, 4 RCLASS, 5 ICL_FAUX, 6 DCCL, 7 VEE, 8 RTN, 9 OUT, 10 VCC, 11 nPGOOD, 12 CS, 13 RAUX, 14 FB, 15 COMP, 16 ARTN, pad = VEE. Pin 1 is by the U18 silk dot. UVLO on 38.5 V; VCC 7.7 V with a 15 mA limit; inrush limit 150 mA; internal ~24.5 kΩ signature resistor across VIN-VEE; 0.7 Ω hot-swap switch that limits at ~440 mA (why U18 runs hot into a downstream short).
  - Q4 primary FET (bottom): CYStek MTE050N15BRV8, marked "E050N 15BR", 150 V DFN5x6. Substitute used: Infineon BSC360N15NS3GATMA1.
  - D12 "RG" SMB input TVS [I]; C322 bulk (top) plus C340/C470 MLCCs; T2 "EP13 115 2239"; D7 10T100 Schottky; C325 560 µF/6.3 V output (so a ~5 V output [I]); clamp D10 "F1M", R214 51 Ω, C329/C330; sense R217/R219; opto U19.

Failures seen: flyback transformer primary burnt open with a carbon path into the aux winding; one of the six TVS shorted; primary FET shorted; an output-side MLCC shorted. Sibling units on the same cable run died in the same surge, so check all of them for the same parts.

Substitute rule learned here: check the pad map against the substitute's pinout and run the full cold-check list (clamp, gate drive, sense path, transformer, output) before first power. Two replacement FETs burned when those were skipped.
