#!/usr/bin/env bash
# End-to-end self test of a demo station (no Icecast needed): init -> check -> start ->
# status -> listener request -> live DJ -> verify HLS, archive and play log. ~45 s.
set -euo pipefail
TMP=$(mktemp -d)
trap 'kill $(jobs -p) 2>/dev/null || true; sleep 1; rm -rf "$TMP"' EXIT
campusradio doctor || true
campusradio init "$TMP/st" --demo --demo-seconds 8 >/dev/null
cd "$TMP/st"
sed -i.bak 's/port = 1234/port = 21234/; s/port = 8005/port = 28005/' station.toml
campusradio check --no-icecast
campusradio start --no-icecast --duration 45 >station.log 2>&1 &
for i in $(seq 1 40); do campusradio status >/dev/null 2>&1 && break; sleep 0.5; done
campusradio status
campusradio request music/demo_song_04.mp3
ffmpeg -v error -re -f lavfi -i "sine=frequency=1500:duration=6" -c:a libmp3lame -b:a 128k \
  -content_type audio/mpeg -ice_name "Selftest DJ" -f mp3 icecast://source:change-me-dj@127.0.0.1:28005/live &
sleep 3
campusradio status | grep -q '"live": "source client connected' || { echo "FAIL: DJ not on air"; exit 1; }
for i in $(seq 1 30); do test -f hls/live.m3u8 && break; sleep 0.5; done
test -f hls/live.m3u8 || { echo "FAIL: no HLS playlist"; exit 1; }
sleep 18
python3 - <<'PY'
import json, pathlib
log = [json.loads(l) for l in pathlib.Path("playlog.jsonl").read_text().splitlines()]
src = {e.get("source") for e in log}
assert {"live", "requests"} <= src, f"sources seen: {src}"
assert list(pathlib.Path("archive").rglob("*.mp3")), "no archive file"
print(f"PASS: {len(log)} play-log entries, sources {sorted(s for s in src if s)}, HLS + archive written")
PY
