#!/usr/bin/env bash
# Fetch SkillCorner Open Data (MIT) at the commit this project was audited on.
set -euo pipefail
COMMIT=4340d274572876239c154c90bc507a9b3250a656
DEST="$(cd "$(dirname "$0")/.." && pwd)/data/raw/opendata"
if [ ! -d "$DEST/.git" ]; then
  GIT_LFS_SKIP_SMUDGE=1 git clone https://github.com/SkillCorner/opendata "$DEST"
fi
cd "$DEST"
GIT_LFS_SKIP_SMUDGE=1 git checkout --quiet "$COMMIT"
git -c lfs.concurrenttransfers=10 lfs pull
git lfs fsck
