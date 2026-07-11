#!/bin/bash
# Full loop, cron-safe: pull Drive -> process new day folders -> push results back.
set -uo pipefail
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:$PATH"
./drive_sync.sh || exit 1
INBOX="$(python3 -c "import tomllib,pathlib;print(pathlib.Path(tomllib.load(open('config.toml','rb'))['folders']['inbox']).expanduser())")"
for day in "$INBOX"/*/; do
  [ -d "$day" ] || continue
  name="$(basename "$day")"
  [ "$name" = "music" ] && continue
  [ -f "$day/.pipeline_done" ] && continue
  # settle check: folder unchanged for 60s (upload finished)
  s1=$(du -s "$day" | cut -f1); sleep 60; s2=$(du -s "$day" | cut -f1)
  [ "$s1" = "$s2" ] || { echo "[process] $name still uploading, next tick"; continue; }
  echo "[process] running pipeline on $name"
  if python3 pipeline.py "$day"; then
    touch "$day/.pipeline_done"
    ./drive_sync.sh   # push finished cuts to Drive immediately
  else
    echo "[process] pipeline FAILED on $name (will retry next tick)"
  fi
done
