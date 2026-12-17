# UniFi switches

## Console

- Realtek-based (USW-48-PoE): login `ubnt`/`ubnt` after reset. `swctrl port show`, `swctrl poe show`, `swctrl env show`, `info`, `cat /proc/mtd`, `dmesg | grep -i poe`, `set-inform http://<controller>:8080/inform`.
- "No link on any port" at the bench: check the upstream switch first (BPDU guard error-disabled the port once). `rtk phymmd` failures in U-Boot are not evidence of dead PHYs.
- PoE `Chip Type 0xff / Error not supported chip type`: the PSE controller is unpowered (54 V absent or the PoE board detached), expected in that state.
- Broadcom-based (USW-Pro-48): `urescue` is TFTP recovery; holding reset over 5 s clears config.
- Booting the alternate firmware bank from RAM tests the other image with no flash write (Realtek switches): `sf probe 0; sf read 0x81000000 <bank_offset> <size>; iminfo 0x81000000; bootm 0x81000000`.

## USW-48-PoE (non-Pro; Realtek RTL8393, MIPS, 16 MB SPI NOR)

The Pro's notes do not apply to this model.

- 54 V PSU → isolated 54 V→12 V active-clamp forward converter: controller U5081 UCC2897A; primary FET Q17 (CYStech MTE65N20H8, marked "E65/N20", 200 V); secondary sync FETs Q13/Q14 (Wayon WMB198N15HG, marked "B198N15H", 150 V); P-channel clamp FET Q8 on the underside (CYStech MTE1K0P25, "E1K0 P25"); sense R6453/R6455 0.15 Ω each.
- Replacements chosen: Q17 ISC300N20NM6ATMA1, Q13/Q14 BSC160N15NS5ATMA1, Q8 FQD7P20TM.
- UART `/dev/cu.usbserial-0001`-style adapter, 115200; login `ubnt`/`ubnt`. U-Boot prompt `uboot>`, Esc at "Hit Esc key".
- Expected with 54 V absent or the PoE board detached: `PoE ... Chip Type 0xff / Error not supported chip type`. Likely benign: `port 48-51 patch ready fail 0`.

## USW-Pro-48-PoE (Broadcom)

Reference set in `~/usw-48-pro-poe-repair/docs/` (hardware overview, power architecture, PoE subsystem, boot and flash, measurements log). Console 115200 8N1 3.3 V; a second header carries the PoE MCU link at 19200. PSE chips BCM59111/59121. `mtdparts=spi1.0:1920k(u-boot),64k(u-boot-env),64k(shmoo),31168k(kernel0),31232k(kernel1),1024k(cfg),64k(EEPROM)`.

## USW-EnterpriseXG-24 (board 11-03112-06)

- Main SoC U14 (Broadcom switch SoC), DDR4 U9/U12 (Samsung K4A8G16WC-BCTD), SPI flash MX66L51235F on the underside.
- Buck U16 (SOT-23-6 "6DW", L17, C123 100 µF polymer) and its twin U21 (L18, C144). The U16 rail feeds U14 through ferrites (F1 top side, F50 underside), not just RAM.
- Unit history: U16 rail shorted at 6 Ω; isolated by lifting down to a branch behind F1 that stays shorted with all its caps off and is linked to the main rail by something other than F1. Most likely inside U14 [I]; decoupling under U14 not ruled out. No UART or software work was possible.
- Twin-rail reference readings: diode mode climbing one way, ~0.476 V the other.
