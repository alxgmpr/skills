#!/usr/bin/env bash
# Is it safe to write this KiCad project's files directly?
# An open KiCad rewrites .kicad_pro/.kicad_pcb/.kicad_sch on save and silently undoes direct edits
# (lost silk edits, a netclass width reverted). Run before any direct file edit or Konnect PCB call.
#
#   kicad-guard.sh [PROJECT_DIR]          exit 0 = safe (no lock, no KiCad holding the project)
#   kicad-guard.sh [PROJECT_DIR] --wait   block until safe (poll every 3 s)
#
# Exit 1 prints what holds it. Then ask the user to save and close KiCad (or that project),
# and don't edit until it is safe. After KiCad closes, re-read the files before editing:
# the user's last save is the new baseline.
set -uo pipefail
DIR=.; WAIT=
for a in "$@"; do [[ "$a" == "--wait" ]] && WAIT=1 || DIR=$a; done
[[ -f "$DIR" ]] && DIR=$(dirname "$DIR")   # accept a .kicad_pro/.kicad_pcb path too
cd "$DIR" || { echo "not a directory: $DIR (pass the project folder)" >&2; exit 2; }

check() {
  local held=0
  for f in .~lock.* ~*.lck *.lck; do
    [[ -e "$f" ]] || continue
    echo "lock: $f $(tr -d '\n' <"$f" 2>/dev/null | head -c 120)"; held=1
  done
  # Any KiCad process with a file in this directory open (or this dir as cwd).
  local pids; pids=$(pgrep -f 'KiCad.app/Contents/(MacOS|Applications)/' 2>/dev/null || true)
  for p in $pids; do
    if lsof -p "$p" 2>/dev/null | grep -qF "$(pwd -P)/"; then
      echo "kicad pid $p has files in $(pwd -P) open"; held=1
    fi
  done
  [[ -n "$pids" && $held -eq 0 ]] && echo "note: KiCad is running (pids $(echo $pids | tr '\n' ' ')) but not on this project; Konnect/IPC tools act on ITS live board, not this one."
  return $held
}

if [[ -n "$WAIT" ]]; then
  until check >/dev/null; do sleep 3; done
  echo "safe: no KiCad lock on $(pwd -P)"
else
  check && echo "safe: no KiCad lock on $(pwd -P)"
fi
