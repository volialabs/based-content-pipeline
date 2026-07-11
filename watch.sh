#!/bin/bash
# Watch the inbox; when a new day-folder stops changing (copy finished), run the pipeline.
# Usage: ./watch.sh [inbox-folder]   (defaults to folders.inbox from config)
set -euo pipefail
DIR="${1:-$(python3 -c "import tomllib,pathlib;print(pathlib.Path(tomllib.load(open('config.toml','rb'))['folders']['inbox']).expanduser())")}"
command -v fswatch >/dev/null || { echo "brew install fswatch"; exit 1; }
echo "watching $DIR — drop a day folder and walk away."
fswatch -0 --event Created --event Updated -r "$DIR" | while read -d "" path; do
  day="$(echo "$path" | sed "s|$DIR/||" | cut -d/ -f1)"
  folder="$DIR/$day"
  [ -d "$folder" ] || continue
  # settle check: wait until the folder size is stable for 30s (copy done)
  s1=$(du -s "$folder" | cut -f1); sleep 30; s2=$(du -s "$folder" | cut -f1)
  [ "$s1" = "$s2" ] || continue
  marker="$folder/.pipeline_done"
  [ -f "$marker" ] && continue
  echo "processing $folder"
  python3 "$(dirname "$0")/pipeline.py" "$folder" && touch "$marker"
done
