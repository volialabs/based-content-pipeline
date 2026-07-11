#!/bin/bash
# Google Drive <-> pipeline bridge.
#   Drive:BASED-INBOX/<day>/...   -> local inbox  (pipeline picks it up)
#   local outbox/<day>/...        -> Drive:BASED-OUTBOX/<day>/  (finished cuts on your phone)
#
# One-time setup: `rclone config create gdrive drive` (browser OAuth), then
# create BASED-INBOX and BASED-OUTBOX folders in Google Drive.
# Run manually or via launchd every 10 minutes; safe to run concurrently-ish
# (rclone skips unchanged files; pipeline's watch.sh has its own settle check).
set -euo pipefail
REMOTE="${REMOTE:-gdrive}"
CFG="$(dirname "$0")/config.toml"
INBOX="$(python3 -c "import tomllib,pathlib;print(pathlib.Path(tomllib.load(open('$CFG','rb'))['folders']['inbox']).expanduser())")"
OUTBOX="$(python3 -c "import tomllib,pathlib;print(pathlib.Path(tomllib.load(open('$CFG','rb'))['folders']['outbox']).expanduser())")"
mkdir -p "$INBOX" "$OUTBOX"

command -v rclone >/dev/null || { echo "rclone not installed"; exit 1; }
rclone listremotes | grep -q "^${REMOTE}:" || { echo "rclone remote '${REMOTE}' not configured — run: rclone config create ${REMOTE} drive"; exit 1; }

echo "[drive_sync] pulling Drive:BASED-INBOX -> $INBOX"
rclone copy "${REMOTE}:BASED-INBOX" "$INBOX" --exclude ".pipeline_done" --transfers 4 -v 2>&1 | tail -3

echo "[drive_sync] pushing $OUTBOX -> Drive:BASED-OUTBOX"
rclone copy "$OUTBOX" "${REMOTE}:BASED-OUTBOX" --exclude ".work/**" --exclude "transcripts/**" --transfers 4 -v 2>&1 | tail -3

echo "[drive_sync] done $(date '+%H:%M:%S')"
