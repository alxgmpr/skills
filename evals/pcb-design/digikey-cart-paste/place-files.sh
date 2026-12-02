#!/usr/bin/env bash
# Stages the private MG21 carrier board at a pinned commit from the local checkout (not in this public repo).
set -eu
SRC=${EFR32MG21_CARRIER:-/Volumes/Main/efr32mg21-carrier}
git -C "$SRC" archive --format=tar 8992294 | tar -x -C .
