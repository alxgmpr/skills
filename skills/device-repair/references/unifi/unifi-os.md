# UniFi OS consoles (UDM Pro / SE): software diagnostics

Contents: SSH · port testing · reading a locked unit's logs · "works, then misbehaves" faults · eMMC cloning · LCM touchscreen · stress and soak tests

## SSH

- LAN side only: `root@192.168.1.1` (default password `ui` before setup; afterwards set under Settings → Control Plane → Console → SSH). The WAN port drops SSH unless a WAN→Gateway TCP/22 rule exists on the unit.
- Make a new key for each device (`ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519_<unit>-<date>`), never an existing one, and install it yourself: append it to `/root/.ssh/authorized_keys` from a root serial shell, or with the factory-default login. Then use `ssh -i <key> -o IdentitiesOnly=yes -o BatchMode=yes`. Password SSH also trips PAM rate limits under repeated logins. Remove the key from `authorized_keys` at the end, confirm login is refused, and delete the local key pair.
- First look:
  ```
  ubnt-device-info summary
  dmesg -T | grep -iE "mmc|error|fail|i/o|ext4|oom|usb|xhci"
  lsblk -b -o NAME,SIZE,TYPE,MODEL,VENDOR,TRAN ; mount | grep -E ' ro,|/boot|/data'
  systemctl --failed ; journalctl -p err -b --no-pager | tail -50
  smartctl -a /dev/sda ; sensors
  cat /sys/fs/pstore/console-ramoops-0 ; cat /var/log/reboot-time.log
  ```
- Boot storage shows up as `/dev/boot`, an eMMC behind a USB bridge, so eMMC wear registers (`life_time`, `pre_eol_info`) are not readable from Linux.
- Run long jobs as transient units so they survive an SSH drop: `systemd-run --unit=readtest --nice=19 -p IOSchedulingClass=idle sh -c "dd if=/dev/boot of=/dev/null bs=1M iflag=direct"`, then `journalctl -u readtest`.

## Port testing

The eth0-eth7 interfaces always report carrier=1 at 1000 and count no traffic, so ignore them. Use the RTL8370 itself: `swconfig dev switch0 port <n> get link` (real speed/duplex) and `get mib` (FCS, symbol, fragment, collision counters); `set reset_mib` clears a port. LAN n = switch port n-1; WAN RJ45 = eth8 (AR8033). The UDM has `iperf3`. A port that links at 100 instead of 1000 has a fault on a pair only gigabit uses, 4-5 or 7-8, because 100BASE-TX runs on 1-2 and 3-6 (magnetics, ESD diode, jack, or the switch's own driver for that pair). On E43883412E8D's WAN the PHY cable test flagged 3-6 and 4-5, and a new T8 fixed it; see `udm-pro.md`.

## Reading a locked unit's logs

To read a locked UDM Pro's logs and config without its password (before a factory reset), at the U-Boot prompt run `setenv bootargsextra init=/bin/sh; boot`, with no `saveenv`, so it applies to one boot only. The initramfs still sets up the overlay root, `/var/log` (persistent, months of history), and `/persistent`, then drops to a root shell. Remount `/`, `/var/log`, `/persistent` and `/mnt/.rwfs` read-only first. Useful files: `/var/log/boot/` (one file per boot, so it shows gaps), the tail of `kern.log`/`messages` (when and how it died), `wan-diag-port.log*` (per-port carrier flaps), `/data/udapi-config/ubios-udapi-server/udhcpc-ip.ethN` (which ports were ever WANs), and `/sys/fs/pstore`. Power-cycle to leave.

## "Works, then misbehaves" faults

For faults like the front panel showing "unable to retrieve status" after hours:

1. Find what produces the message. The LCD daemon is `ulcmd`, log `/var/log/ulcmd.log`. Strings in the binary show its states: `grep -aoE '[[:print:]]{5,}' /usr/bin/ulcmd | grep -i <word>`.
2. Reproduce the state deliberately to learn its trigger (stopping `unifi-core` for 60 s gives `error.os`, the "unable to retrieve status" screen). That turns a vague symptom into "what makes unifi-core unreachable".
3. Check the usual causes in order: memory pressure (`journalctl -u earlyoom | grep "sending SIG"`; earlyoom, not the kernel OOM killer, does the killing, and it can leave `postgresql@14-main` down with dependents crash-looping), storage errors or read-only remounts, thermal, then load-dependent hardware (PoE budget under real load).
4. If it doesn't reproduce in the session, set up a soak with logging and state plainly which hypotheses remain untested.

## eMMC cloning (UDM Pro)

For a unit whose eMMC is dead, clone from a working unit of the same model. Identity (MAC, serial) lives in SPI/EEPROM, not on the eMMC, so the clone boots with the target's own identity; factory-reset it afterwards.

1. On the working unit: `ssh root@ip 'sfdisk -d /dev/boot' > partitions.txt`, then `ssh root@ip 'dd if=/dev/boot bs=4M 2>/dev/null' > udmpro-boot.img`. Ask where to put it; images are 15 GB and the internal disk is tight (earlier ones are on `/Volumes/Main/udm-pro-emmc/`).
2. Verify the read-only region by hash on both ends (boot + recovery + root, the first ~2145 MiB; the rest changes while running).
3. Program the donor chip in Xgpro on the T76: eMMC options dialog (not File→Open), single-file mode, User Area only, BOOT1/BOOT2/RPMB/ECSD unticked, verify on, 50 MHz HS. Check ECSD wear bytes (0x10B pre-EOL, 0x10C/0x10D life) on a used donor first.
4. Compare Xgpro's checksum (a plain 32-bit byte sum) with the image's.
5. Solder, capture the first boot on the UART, factory reset.

T76 in the UTM VM: keep the VM window frontmost for the whole write and verify, or it times out and needs a replug. Files over 4 GB don't cross the WebDAV share; serve them from the Mac (`python3 -m http.server` on 192.168.64.1) and fetch with `curl.exe` in the VM.

A dead eMMC on an SD-reader adapter shows as an MMC card with manufacturer ID 0x00 and 0 bytes (`system_profiler SPCardReaderDataType`): it answered CMD1 and never initialised.

## LCM touchscreen (UDM Pro / SE front panel)

STM32F205, USB-CDC to the main board. USB IDs: `1f9b:157d` running, `0483:df11` in ST ROM DFU. On the Mac: `ioreg -p IOUSB -l -w0 | grep -E '"USB Product Name"|"idVendor"|"idProduct"'`.

| Symptom | Cause |
|---|---|
| Screen shows "touchscreen update failed"; log has `LCM FW hash mismatch` → `Custom DFU entry` ×6 → `Could not update LCM` | ulcmd can't put the MCU into DFU: the RESET/BOOT lines from the main board aren't reaching it |
| Black screen, no backlight, LCM log `tp i2c read error / FTS_REG_CHIP_ID` | Panel flex loose on the LCM board; reseat |

Telling firmware from hardware: temporarily bind-mount a matching hash over `/usr/share/firmware/udm-pro-lcm-fw.hash` so ulcmd skips the update, see whether the screen works, then unmount.

Manual flash from the Mac: bridge the "UB" pads (BOOT0) and plug the LCM's USB in, then
```
dfu-util -a 0 -s 0x08000000:1048576 -U lcm-backup.bin        # back up first
dfu-util -a 0 -s 0x08000000 -D udm-pro-lcm-fw.bin
dfu-util -a 0 -s 0x08000000:1048576 -U readback.bin && cmp   # verify
```
The firmware image is `/usr/share/firmware/udm-pro-lcm-fw.bin` on the device (also inside the UniFi OS squashfs). `udm-gd-lcm-fw.bin` is for different hardware. Protocol and RE notes: `~/unifi-touchscreens/protocol.md`.

## Stress and soak tests

Working scripts from the UDM SE repair are in `~/udm-pro-se-repair/`. Copy and adapt them into the unit folder; they have that unit's host, key path, and device names hardcoded.

| Script | Does | Adapt |
|---|---|---|
| `emmc_stress.sh` | Writes and sha256-verifies random data on `/data` with direct I/O, cleans up | Runs as is on UniFi OS consoles |
| `load_stress.py` | CPU burn, SSD read scan, RAM pattern test, temperature sampling | Sensor labels and `/dev/sda`. It uses `pkill` on the device; never run it on the Mac |
| `oom_test.py` | Applies memory pressure until the LCD state or `unifi-core` changes | Postgres and `unifi-directory` may need a restart afterwards |
| `monitor.sh` | Mac-side loop: SSH every 5 min, log mounts, failed units, earlyoom, LCD state, memory, temps, dmesg errors | Host, key path, the hardcoded `--since` epoch. Run under `caffeinate` or the Mac's sleep leaves gaps. Stop it when the soak ends |

Say what each test covered and what it did not (an eMMC and RAM pass says nothing about a PoE-load fault).
