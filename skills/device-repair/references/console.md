# Serial console, U-Boot, boot logs, SPI flash

Generic to any embedded board. Per-family details (ports, logins, known-good logs, dump locations) are in that family's folder, e.g. `unifi/`.

Contents: serial console · U-Boot · boot-log triage · SPI flash and EEPROM

## Serial console

Almost everything is 115200 8N1, 3.3 V logic, header GND/TX/RX/3V3 (never connect the 3V3 pin). Per-device ports and logins are in the family's model files.

Drive the port yourself with whatever serial tool your agent has: a serial MCP server (open / send-and-expect / wait-for / log / close), or `python -m serial.tools.miniterm`, `picocom`, or a short pyserial script. The steps below name the operation, not a specific tool.

- Before opening: `lsof /dev/cu.usbserial-* 2>/dev/null; ps -axo pid,command | grep '[s]creen'`. If the user's `screen` holds the port, ask them to quit it with Ctrl-A k y (typing `exit` logs out the device's root shell instead). Never touch a port held by another project's process.
- The user also logs with `screen -L`, which leaves `screenlog.0` in the unit folder. Read those before asking for a new capture. A log that is all binary noise was captured at the wrong baud.
- Stop autoboot: wait for `Autobooting in|Hit Esc key` and answer with two Esc bytes (`1b 1b`), with a timeout of about 90 s, then power-cycle (ask the user to).
- At a Linux shell, first `export TERM=dumb; stty cols 250` to stop line-wrap garbage. Wrap each command with a sentinel so you know it finished: `cmd; echo E7`, then wait for `E7` on its own line (or `login:`).
- Start logging to a file before the first power-on after a repair; the first boot is the one you can't repeat.
- Close the port when done, every time; a held port blocks the user's own terminal.

Pulling a file off a device with no network, over the UART: start logging, send `stty -echo; echo ==B64BEGIN==; xz -9c FILE | base64; echo ==B64END==; stty echo`, then strip the logger's timestamps and decode (`sed -E 's/\[20[0-9]{2}-..-..T[0-9:.]+\] //g' | tr -d '\r\n' | base64 -d | xz -dc`) and compare md5 on both ends. About 10 KB/s.

## U-Boot

Read-only commands are safe to run without asking: `version`, `bdinfo`, `printenv`, `pci`, `i2c bus`, `i2c dev N; i2c probe`, `i2c md <addr> 0.2 100`, `usb start`, `usb tree`, `usb storage`, `mmc info`, `sf probe`, `printsys`.

Ask before anything that writes: `saveenv`, `sf write/erase`, `mmc write`, `urescue`, `bootm` of a different image to flash.

- I2C mux isolation: probe one channel, then re-probe the parent bus (`i2c dev 2; i2c probe; i2c dev 0; i2c probe`). `Timed out waiting for bus` / `mux disconnect error` means that channel hangs the bus; a power cycle is needed to recover.
- On a board with a dying USB-attached eMMC, `usb reset` can wedge XHCI into a reset loop. Use a single `usb start`.

## Boot-log triage

Compare against a known-good log for the same model before interpreting anything: a unit folder's earlier good boot, or the references listed in the family's model file. Line up the same fields side by side (preload/EEPROM ID, DRAM size, PCIe links, network devices, storage) for the bad boot, the good boot, and after each change. Many alarming lines are present on healthy units; the device sections list the known-benign ones.

General reading:

- No output at all: the first-stage loader never ran (rails, DDR, SPI flash), or wrong baud/pins. DDR is initialised before the UART on Alpine, so dead DDR is silent.
- Loader prints but hardware inventory is wrong (half the RAM, no PCIe, no ethernet, ID 0000): straps or the I2C preload are being corrupted. Look for a damaged peripheral on a shared bus before suspecting the SoC.
- U-Boot fine, storage not found or controller timeouts: the boot storage device or its bridge.
- Kernel panic naming a driver's read function: that peripheral is missing or dead (e.g. an absent PHY).
- Kernel and rootfs fine, services failing: software state (cloned data, a full or corrupt partition). Factory reset before hardware theories.

## SPI flash and EEPROM

CH341A with a SOIC-8 clip, board unpowered. Read twice and compare hashes before trusting a dump; keep dumps in the unit folder.

```
flashrom -p ch341a_spi -c "<chip>" -r dump1.bin && flashrom -p ch341a_spi -c "<chip>" -r dump2.bin && shasum dump1.bin dump2.bin
```

1.8 V parts (MX25U...) need the 1.8 V adapter. I2C EEPROMs (AT24C64) use the CH341A in I2C mode (`ch341eeprom`, built in `~/dead-udm/ch341eeprom/`). Good dumps from one unit are a reference and a recovery source for the next of the same model; the family's model file says where they are.
