# UDM Pro (UDM-Pro, board "alpine_v2_ubnt udm-pro")

- SoC Annapurna Alpine AL-324, 4 GB DDR4, eMMC Samsung KLMAG1JETD-B041 (16 GB, BGA-153) behind a USB bridge on an ASM1142 XHCI controller (PCIe 1b21:1142). Switch RTL8370MB. WAN PHY U51 AR8033-AL1A (AR8031/AR8035 share the package; AR8035 has no SGMII). Fan controller ADT7475.
- Flash: MX25U6435F 8 MB **1.8 V** by the CPU (al_boot, U-Boot, DTBs, env); AT24C64 EEPROM at I2C 0x57 (boot stage 3, device ID, keys); MX25L1608E underside (switch firmware); W25X05CL (board management). Good dumps: `~/dead-udm/dump-*.bin`.
- Boot chain: BootROM → SPI stage2 → EEPROM preload → U-Boot 2015.07 → kernel from eMMC.
- I2C bus 0: 0x28 PCA9575 GPIO expander (drives LCM RESET/BOOT), 0x57 EEPROM, 0x71 mux (a PCA9546A marked "PW546A": 4 channels; ADT7475 on channel 3).
- UART 115200. U-Boot prompt `UBNT_UDM_ALL>` or `ALPINE_UBNT_UDM_ALL>` depending on build; Esc Esc at "Autobooting".
- Known-good U-Boot log: `curl -sL https://gist.githubusercontent.com/rickmark/f84cc36a7ddf3dd9d76dd9c231855447/raw` (ends at autoboot; no userspace). Also blog.rickmark.me for the boot chain, ui.com/download for firmware, FCC ID SWX-UDMPRO for internal photos.
- Recovery: TFTP recovery mode at 192.168.1.20; eMMC clone procedure in `unifi-os.md`.
- Web recovery mode (LCM shows "Recovery Mode", LAN 192.168.1.30): to enter it, hold reset while you apply power. The page is IPv4-only, so the bench machine needs an address on 192.168.1.0/24. API: GET `/api/status`, `/api/fsck`, `/api/reboot`, `/api/reset2defaults`; POST multipart field `fwfile` to `/api/fwupdate`. Firmware list: `https://fw-update.ui.com/api/firmware-latest?filter=eq~~platform~~UDMPRO&filter=eq~~channel~~release` (the `unifi-dream` entry, with sha256). Signature: LCM "taking a little longer" or "UniFi OS requires a restart", and 192.168.1.1 answers ping but only 53/tcp is reachable. That was a hung UniFi OS install, and a reflash from recovery fixed it. Clone image: `/Volumes/Main/udm-pro-emmc/udmpro-boot.img`.

Boot-log signatures:

| Log | Meaning |
|---|---|
| `EEPROM Revision ID = 39`, `Device ID = a324`, `DRAM: 4 GiB`, PCIE_0 link to `1b21:1142`, `RTL8370B`, `2 USB Device(s) found` | Healthy board |
| Rev 25 (113-723-25): same, but PCIE_0 links Gen2 x1 to `1b21:3042` (ASM3042 replaces the ASM1142) [V] | Healthy board |
| `I2C Preload Disabled!`, Device ID `0000`, `DRAM: 2 GiB`, `PCIE_n no link`, `No ethernet found`, `Bootstraps / DT / Capabilities Mismatch!` | Straps/preload corrupted by something on a shared net. Was a surge-damaged AR8033 WAN PHY, then a bad joint on its replacement. Not the eMMC or EEPROM. Confirm at the U-Boot prompt: `dev_info` prints the reset straps (`I2C Preload status: I2C preload disabled` = strap fault), and `i2c probe` / `i2c md 57 0.2 100` shows the EEPROM still readable (0x78 holds `24 a3 39`) |
| `Could not attach to PHY`, then `SError ... al_mod_eth ... mdio_read` panic | WAN PHY absent |
| `2 USB Device(s) found` then `Bad device usb 0`; later `XHCI timeout on event type 33 ... BUG! resetting` in a loop | eMMC dead behind the USB bridge |
| `bad CRC, using default environment`, `SATA link 0-3 timeout`, `File not found select-image-1` | Benign |
| Fans 100%, no UART at all | **Check rails first: short on 3.3 V or a lower rail** (lower rails are sequenced off 3.3 V, so a 3.3 V short leaves everything below it off too) [V, D021F98A8684]. Only once every rail is present suspect DDR or SPI. Not eMMC (that prints U-Boot first) |
| Fans 100%, no UART, 12 V and 5 V present, no 3.3 V and nothing lower | 3.3 V load net shorted. D021F98A8684: RTL8370MB shorted after a LAN surge, ~0.2–0.4 Ω, ~0 V diode both ways. Isolate by lifting R440/R441 (two 0 Ω links in parallel between the 3.3 V regulator and the load net; the regulator then comes up alone). Locate with 1 V / 3 A injection: switch chip warmest, SoC and LCM MCU cold, underside cooler than the chip top [V]. **Baseline: with the switch chip off, 3.3 V load net to GND ≈ 23–30 Ω** (diode ~0.03 V, 1 V draws ~0.06 A) and the board boots [V, D021F98A8684] |
| U-Boot `rtk_switch_probe: Unsupported chip` + mdio fails at phy 0x1d, kernel eth3 probe -5, no panic, reaches login | Switch chip absent or dead, rest of the board fine [V, D021F98A8684 with RTL8370 removed]. LAN LEDs random/stuck, since the switch drives the LED serial chain [I] |

LAN LED chain: U-Boot `enable_sled_oe` drives SoC gpio 42 (gpio5 pin 2); toggling it from Linux didn't change stuck LEDs with the switch chip off [V, D021F98A8684]. Don't write the `al-sgpo` gpiochip (gpio 48–111) from sysfs: it oopses in `al_sgpo_user_val_set` and the kernel panics [V]. Previous owner's logs: `init=/bin/sh` via `setenv bootargsextra init=/bin/sh; boot` (not saved), then `mount -o remount,ro /var/log /persistent` before reading [V].

Common eBay failures are eMMC (fixable), WAN surge damage (TVS D1671, magnetics T8, U51), and LAN surge damage reaching the RTL8370MB switch chip (shorts 3.3 V; see the boot-log table; replacement LCSC C2764168, not at DigiKey or Mouser [V, 2026-12-18]). D1671 and the LAN-side D21 are marked "BE0L" = AOS AOZ8328DI (DFN-10 3x2, pass-through, GND on pins 3, 8 and the centre tabs; [V] from the AOS marking key). It is not stocked at distributors; the MCC ESDLC3304P9 is a pin-compatible substitute. T8 = mTek G24103SKG, 24-pin SOP, 1:1 GbE, 1500 Vrms; not stocked. After a clone or a previous owner's config: factory reset.

WAN PHY and WAN analog path (from E43883412E8D, rev 25, and 784558DFEE29, rev 11):

- U51 makes its own 1.1 V core through its internal switcher into L108 [I]. Healthy: L108 at 1.1 V powered [V]. Dead U51 (E43883412E8D): L108 at 0 V powered and about 0.5 kΩ to GND cold, while the 3.3, 1.5 and 1.1 V rails around it were present [V]. U51 wasn't hot. Removing U51 alone cleared the strap fault [V].
- A no-name AliExpress AR8033 works: ID 004D:D074, 1.1 V on L108, 1000/full [V, one unit].
- Previous owner's logs show the moment U51 died. In `/var/log/messages` (has NULs, use `grep -a`) there's an eth8 MDIO timeout and link down while the box keeps running. The first power cycle after that hits the strap fault [V, E43883412E8D]. Mount everything read-only (`init=/bin/sh`) before reading them.
- Line-side termination: each T8 line-side centre tap → 75 Ω (R6394–R6397) → 15 nF (C7681/C7684/C7683/C7685) → common bus → C7680 1 nF 2 kV 1808 → chassis [V, layout].
- **Rev 25 adds D30–D33**, one per pair, from the line-side centre tap to GND: SMB (DO-214AA), marked "E06 / D806L2". Pad A goes to GND; pad B goes to the centre tap and, through the winding, to two jack pins [V, meter]. They're bidirectional TVS (good part reads open both ways) [V]; the exact part isn't confirmed [?]. Closest: 6.5–6.8 V VBR bidirectional; SMBJ6.0CA or SM6T6V8CA fit [I]. Rev 11 has no footprint for them.
- On E43883412E8D the middle two (D31, D32) failed short in the surge. Leaving D30–D32 off works, which is the rev 11 topology [V]. With them shorted, those pairs' centre taps are tied to GND.
- **WAN links only at 100/full after a new PHY** = an open on a gigabit-only pair (4-5 or 7-8), since 100BASE-TX runs on 1-2 and 3-6. On E43883412E8D the cable test flagged the middle pairs (3-6 and 4-5), the same pairs whose clamps failed, and replacing T8 fixed it [V]. 4-5 must have been open; 3-6 still carried 100M [I]. The partner shows the UDM advertising 10/100 only, because gigabit negotiation fails and both ends downshift. Check with the same cable on a LAN port first (that gave 1000/full).
- The AR803x cable test over MDIO localises this. The 4.19 kernel has no `ethtool --cable-test`. Use SIOCGMIIREG/SIOCSMIIREG ioctls on eth8, PHY address 4. Write reg 0x16 = (pair<<8)|1, poll until bit 0 clears, then read reg 0x1C: bits 9:8 give the status (0 normal, 1 short, 2 open, 3 fail), bits 7:0 the distance at about 0.824 m per count [I, register layout from memory; behaviour matched]. On E43883412E8D it gave pairs 1 and 2 open at 0–0.8 m. Pair 1 read open even though 100M (which uses pair 1) worked, so trust the "near the board" location more than which pair it names. With a gigabit link up, all pairs read "fail" because the pairs are busy; that's not a fault. The test drops the link briefly.
- Port map: switch0 port n = LAN n+1 (`swconfig dev switch0 port <n> get link|mib`, `set reset_mib 1`). eth8 = WAN RJ45, eth9/eth10 = SFP+ [V].
- Bench baselines (E43883412E8D): LAN ports 740–790 Mb/s Mac→UDM and 860–905 Mb/s UDM→Mac through a Mac USB adapter (the cap is the CPU and adapter). WAN about 925/905 Mb/s to the homelab iperf server. A pass is 0 FCS, symbol and fragment counts in the switch MIB [V].
- Testing the WAN against the homelab: the switch port profile must give the UDM a routable DHCP lease. Change it temporarily through the controller API (back it up, then restore it and read it back). SSH and iperf from the WAN side are firewalled; run the test from the UDM's serial console, or SSH in from a LAN port.

## UDM Pro SE

- Same family, adds PoE (BCM59121 PSE at I2C 5-0020, sysfs `/sys/bus/i2c/devices/5-0020/poe/`). eMMC is `/dev/boot` behind a Genesys 05e3:0749 bridge; the internal SSD is M.2 SATA.
- LCD "UNABLE TO RETRIEVE STATUS" = ulcmd state `error.os` = `unifi-core` unreachable for 60 s. Log chain: `ConsoleStatus stream failed` → `UCore timeout 60 sec` → `Set state: error.os`.
- Under memory pressure earlyoom kills `unifi`, `beam.smp`, and Postgres backends; `postgresql@14-main` can stay down afterwards.
- `persistent_ram: uncorrectable error in header` is likely benign.
