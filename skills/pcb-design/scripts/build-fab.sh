#!/usr/bin/env bash
# Bare-PCB + stencil fab outputs for a KiCad project (JLCPCB-style upload zip).
# ERC/DRC gate on errors only (warnings go to reports), gerbers incl. paste, drill, zip.
# No BOM, no CPL/placement: assembly is by hand from a distributor BOM.
#
# Copy into the project as fab/build-fab.sh (or run from the skill dir with the project path).
# Usage: build-fab.sh [PROJECT_DIR] [--override]    --override exports despite ERC/DRC errors
set -euo pipefail

DIR=.
OVERRIDE=
for a in "$@"; do
  case "$a" in
    --override) OVERRIDE=1 ;;
    *) DIR=$a ;;
  esac
done
if ! compgen -G "$DIR/*.kicad_pro" >/dev/null && compgen -G "$(dirname "$0")/../*.kicad_pro" >/dev/null; then
  DIR="$(dirname "$0")/.."           # script lives in <project>/fab/
fi
cd "$DIR"
pros=(*.kicad_pro)
[[ ${#pros[@]} -eq 1 && -f "${pros[0]}" ]] || { echo "need exactly one .kicad_pro in $(pwd)" >&2; exit 2; }
P=${pros[0]%.kicad_pro}

# Refuse to plot a board KiCad has open with unsaved state: the file on disk is what gets plotted.
if compgen -G "*.lck" >/dev/null || compgen -G ".~lock*" >/dev/null; then
  echo "WARNING: KiCad lock file present; make sure the board is saved (plotting the file on disk)." >&2
fi

OUT=fab; GERB=$OUT/gerbers; RPT=$OUT/reports
kicad-cli version
mkdir -p "$GERB" "$RPT"

fail=0
kicad-cli sch erc --output "$RPT/$P-erc.rpt" --format report --units mm \
  --severity-error --exit-code-violations "$P.kicad_sch" || fail=1
kicad-cli pcb drc --output "$RPT/$P-drc.rpt" --format report --units mm \
  --severity-error --schematic-parity --exit-code-violations "$P.kicad_pcb" || fail=1
# Full report (warnings too) for the record; never gates.
kicad-cli pcb drc --output "$RPT/$P-drc-all.rpt" --format report --units mm \
  --severity-all --schematic-parity "$P.kicad_pcb" >/dev/null || true
grep -E '^\*\* Found' "$RPT/$P-drc-all.rpt" || true
if [[ $fail -ne 0 && -z "$OVERRIDE" ]]; then
  echo "FAILURE: ERC/DRC errors, see $RPT/. Re-run with --override to export anyway." >&2
  exit 1
fi

# Copper layers from the board's layer table (2, 4, 6 ...).
inner=$(grep -oE '"In[0-9]+\.Cu"' "$P.kicad_pcb" | sort -u | tr -d '"' | sort -V | paste -sd, -)
cu="F.Cu${inner:+,$inner},B.Cu"

rm -f "$GERB"/*
kicad-cli pcb export gerbers --output "$GERB" \
  --layers "$cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts" \
  --subtract-soldermask --check-zones --precision 6 "$P.kicad_pcb"
kicad-cli pcb export drill --output "$GERB/" --format excellon \
  --drill-origin absolute --excellon-units mm --excellon-zeros-format decimal \
  --excellon-separate-th --generate-map --map-format gerberx2 "$P.kicad_pcb"

rm -f "$OUT/$P-jlc.zip"
(cd "$GERB" && zip -q -X "../$P-jlc.zip" ./*)
echo "Done: $OUT/$P-jlc.zip  (copper: $cu)"
