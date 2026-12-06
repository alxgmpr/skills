---
name: unifi-protect-ssh
description: Turn SSH on (and back off) for UniFi Protect devices - cameras (G3/G4/G5/G6, doorbells, Instants, turrets), the USL / LoRa gateway bridge, lights, sensors, chimes, viewers - through the console's Protect API, then get a shell on them. Use whenever the user wants to SSH into a Protect camera or other Protect device, read its logs, debug why a camera keeps going offline or disconnecting, run ubnt_ipc_cli or other on-device commands, or asks about isSshEnabled, the Protect "Recovery Code", or "ssh ubnt@" on a camera, even if they never say "enable".
---

# SSH into UniFi Protect devices

Protect devices ship with SSH off, and the Protect UI has no switch for it on most models. The switch lives in the Protect API as `isSshEnabled`, once on the device and once on the NVR. `scripts/protect_ssh.py` finds the device, records the flags as they were, flips them, and puts them back afterwards.

## Procedure

1. **Connection.** The script needs `UNIFI_HOST` (the console: UDM, UCG, Cloud Key, UNVR) and a **local** console admin in `UNIFI_USER` / `UNIFI_PASS`, from the environment or `~/.config/secrets.env`. If the project already has a logged-in session cache in `{"csrf": ..., "cookies": {...}}` form, pass it with `--session-file` so you don't log in again.
2. **Find the device:** `uv run --no-project python scripts/protect_ssh.py list`. It shows every device with its collection, model, IP, MAC, state and flag, plus the NVR flag.
3. **Enable:** `protect_ssh.py enable "<name|ip|mac|id>"`. Prior values are saved to `~/.cache/unifi-protect-ssh/state.json` before anything changes. The NVR flag is turned on first if it is off, then the device flag. No reboot is needed: dropbear comes up within a few seconds.
4. **Check that sshd is really there.** Probe port 22 and read the banner (`SSH-2.0-dropbear`) from a host that can reach the device (step 5). Don't take the API flag as proof. See "The flag can be out of sync" below.
5. **Log in** as `ubnt`. See "Password" and "Reaching the device" below.
6. **Restore when done:** `protect_ssh.py restore "<target>"` (or `restore all`). It writes back the recorded values, reads each one back, and deletes the record once they match. Do this before you call the task finished. If the user wants SSH left on, say so explicitly and leave the record in place.

## Password

- **Cameras and most devices:** `ubnt` / the **Recovery Code** under Protect > Settings > Other Configurations (wording drifts by version; search the settings for "Recovery"). One code per console.
- It is **not** in the Protect API, the bootstrap, or the Protect Postgres database. Searching for it is wasted effort. Ask the user for it, and offer a secrets-file variable (for example `PROTECT_RECOVERY_CODE` in `~/.config/secrets.env`) so it never has to go in chat.
- Some non-camera devices (the USL gateway bridge, for example) show a device-specific password on their own page in Protect. If the Recovery Code is rejected, look there before assuming SSH is broken.
- Pass the password through the environment, never on a command line: `SSHPASS=... sshpass -e ssh -o PubkeyAuthentication=no ubnt@<ip>`. Load it from the secrets file inside the same command so it never echoes.

## Reaching the device

Protect devices usually sit on their own camera VLAN, and a zone firewall commonly blocks other VLANs from them, including the admin's own. A timeout from the workstation usually means the firewall is blocking it, not that sshd is down. Probe from the console, which routes every VLAN:

```bash
ssh <console> 'nc -z -w 4 <device-ip> 22 && echo open'
```

If the console reaches it and the workstation doesn't, jump through the console rather than opening a firewall hole: `sshpass -e ssh -o ProxyJump=<console> -o PubkeyAuthentication=no ubnt@<device-ip>`. The UCG Fiber this was worked out on had `sshpass` installed; check with `which sshpass` on yours. Adding an allow rule is a firewall change: ask first.

## Things that went wrong before

- **The flag can be out of sync with the device.** One camera with `isSshEnabled: false` still had dropbear listening. Two others on the same console were in the same state, and an enable→restore toggle re-synced the first one (it then refused connections). So: check the port before *and* after. Report any mismatch you find on devices you didn't touch, and leave them alone. A toggle changes what is actually running, so it is not a "no-op restore".
- **Both flags are required.** Device flag on but NVR flag off: the setting doesn't reach the device.
- **Only a logged-in session can change it.** The internal `/proxy/protect/api/...` path wants a session cookie plus `x-csrf-token`. These don't work:
  - A Protect **Integration API key** (`X-API-KEY`, `/proxy/protect/integration/v1/...`) can read devices, but its PATCH schema rejects `isSshEnabled` ("must NOT have additional properties").
  - Root on the console gets no Protect session either. The internal API returns 401 for API keys, bearer tokens and the console's internal client cert.
  - If you can't get a session (SSO-only account with 2FA), the user's logged-in browser tab on the console works: run `fetch(..., {method: 'PATCH', credentials: 'include', headers: {'x-csrf-token': ...}})` from the page. Read the token from the `x-csrf-token` header of any `/proxy/protect/api/...` GET.
- **Login rate limit.** UniFi OS answers repeated logins with 429, and the lockout grows with every retry. Log in once, cache the session (the script does), and never retry a failed login in a loop.
- **Re-adoption, factory reset and some firmware updates clear the device flag.** If SSH stops working after one of those, run `enable` again.
- **Older fallback, avoid it:** setting `enableSsh: true` in Protect's config on the console (`/usr/share/unifi-protect/app/config/config.json`, or the overrides file that `grep overrides /usr/share/unifi-protect/app/config/default.json` names), then `service unifi-protect restart`. This edits files on the console and restarts Protect, so recording can drop out while it restarts. Use it only if the API path is impossible, and get the user's go-ahead first.

## Once you're in

Firmware layouts differ by model and version, so look before assuming paths: `uname -a; uptime; free; df -h; ls /var/log /tmp; dmesg | tail -100; logread 2>/dev/null | tail -200`. Look for WiFi drop reasons on wireless models, power or brownout messages, and streamer or process restarts. Cameras usually run a BusyBox userland: no `journalctl`, and a limited `ps`. The rootfs is mostly read-only, and anything you write to `/tmp` is gone at the next reboot. Delete anything you copied there anyway.

To see whether a camera that "goes offline" is rebooting or only dropping its link, compare its `uptime` (also `upSince` and `lastDisconnect` in the API) against Protect's disconnect events. They need different fixes: power or firmware for reboots, RF or the network for link drops.
