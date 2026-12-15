# campusradio — Interface Specification

## 1. Command line

`campusradio [-c station.toml] <command> [options]` — commands other than `init`
and `doctor` read `./station.toml` (or `-c`).

| Command | Purpose | Options | Output |
|---------|---------|---------|--------|
| `init DIR` | Create station folder + `station.toml` | `--demo` (generate songs/jingle/shows), `--demo-seconds 30`, `--force` | JSON |
| `render` | Write `radio.liq`, `.campusradio/icecast.xml`, `player.html` | `--no-icecast` | JSON paths; overlap warnings on stderr |
| `check` | Validate config, count audio files, `liquidsoap --check` | `--no-icecast` | report; exit 1 on failure |
| `start` | Render, start icecast2 (unless running/`--external-icecast`) and liquidsoap in foreground | `--no-icecast`, `--external-icecast`, `--duration S` | logs |
| `status` | Uptime, now playing, queue length, live state, scheduled show | – | JSON; exit 1 if station not reachable |
| `now` | Now playing | – | JSON |
| `request URI` | Queue a file (path is made absolute) or URL | – | JSON `{request_id, uri, queue}` |
| `skip` | Skip current programme track | – | `skipped` |
| `telnet WORDS…` | Raw telnet command | – | raw reply |
| `dj` | Stream to the live input with FFmpeg | `--file F` \| `--input "FFMPEG INPUT ARGS"` (default: system microphone), `--host`, `--name` | – |
| `listen` | ffplay the Icecast MP3 stream | `--host`, `--url` | – |
| `schedule` | Weekly show table, current slot, overlaps | – | JSON |
| `serve` | HTTP server for `player.html`, `hls/`, `nowplaying.json` | `--port 8080` | – |
| `compose` | Write `docker-compose.yml` + Docker variants of configs | – | JSON |
| `doctor` | Check liquidsoap, ffmpeg, icecast2, docker | – | report |

## 2. station.toml schema

| Key | Type | Default | Notes |
|-----|------|---------|-------|
| `station.name/description/genre/url` | str | | Icecast metadata, player page |
| `paths.music` | dir | `music` | Rotation; watched for changes |
| `paths.jingles` | dir | `jingles` | |
| `paths.archive` | dir | `archive` | `archive/YYYY-MM-DD/HH-MM.mp3`, new file every hour |
| `paths.hls` | dir | `hls` | `live.m3u8` + `aac.m3u8` + `.ts` |
| `paths.emergency` | file | `""` | Played if nothing else is available; `""` = silence |
| `paths.nowplaying` / `paths.playlog` | file | `nowplaying.json` / `playlog.jsonl` | |
| `rotation.jingle_every` | int ≥ 0 | 3 | 0 disables jingles |
| `rotation.crossfade` / `crossfade_duration` | bool / s | true / 3.0 | |
| `rotation.normalize` | bool | true | Dynamic loudness |
| `rotation.skip_blank_after` | s | 10.0 | 0 disables |
| `live.enabled/port/mount/user/password` | | true/8005/`live`/`source`/… | Icecast source protocol |
| `live.max_silence` | s | 15.0 | Silent DJ is dropped |
| `telnet.port/bind` | | 1234 / `127.0.0.1` | |
| `icecast.enabled/host/port` | | true/`localhost`/8000 | |
| `icecast.source_password/admin_password` | str | | No quotes/backslashes |
| `icecast.mp3_bitrate`, `opus`, `opus_bitrate` | | 128, true, 96 | |
| `hls.enabled/segment_duration/segments/bitrate` | | true/4.0/6/128 | |
| `archive.enabled/bitrate` | | true/128 | |
| `[[show]] name, folder, days, start, end` | | | `days`: `mon`…`sun`, `daily`, `weekdays`, `weekend`; `HH:MM` 24 h local; end < start crosses midnight; earlier shows win overlaps |

Validation errors (exit 1): bad days/times, duplicate show names, equal ports, quotes in passwords.

## 3. Liquidsoap telnet commands (port `telnet.port`)

Protocol: send one line, read until a line `END`. Built-in commands (`help` lists all):

| Command | Reply |
|---------|-------|
| `uptime` | `0d 01h 02m 03s` |
| `requests.push <uri>` | request id |
| `requests.queue` | space-separated request ids |
| `requests.skip` | – |
| `live.status` | `no source client connected` / `source client connected from IP` |
| `live.stop` | Kick the DJ |
| `music.reload`, `jingles.reload`, `show_<slug>.reload` | Rescan folders |
| `station.nowplaying` | Current track JSON (see §5) |
| `station.skip` | `skipped` |
| `station.name` | Station name |

## 4. Network endpoints

| Endpoint | Protocol | Who |
|----------|----------|-----|
| `icecast://source:<live.password>@HOST:8005/live` | Icecast source (HTTP PUT/SOURCE) | DJs |
| `http://HOST:8000/radio.mp3` | HTTP, MP3 128k, ICY metadata | listeners |
| `http://HOST:8000/radio.opus` | HTTP, Ogg/Opus 96k | listeners |
| `http://HOST:8000/status-json.xsl` | Icecast status JSON | monitoring |
| `http://HOST:8080/hls/live.m3u8` | HLS master (AAC 128k in MPEG-TS, 4 s) | web player |
| `http://HOST:8080/player.html`, `/nowplaying.json` | HTTP (`campusradio serve`) | web |
| `127.0.0.1:1234` | telnet | `campusradio` CLI |

## 5. Files

| File | Format |
|------|--------|
| `nowplaying.json` | `{"time":"YYYY-MM-DD HH:MM:SS","title":..,"artist":..,"album":..,"filename":..,"source":"music"\|"jingles"\|"requests"\|"show_<slug>"}` |
| `playlog.jsonl` | One such object per line; live sets add `{"title":"LIVE","artist":"<ice-name>","source":"live"}` |
| `archive/YYYY-MM-DD/HH-MM.mp3` | MP3 128k; a new file at every full hour |
| `radio.liq` | Generated Liquidsoap script (do not edit) |
| `.campusradio/icecast.xml` | Generated Icecast config (logs in `.campusradio/logs`) |
