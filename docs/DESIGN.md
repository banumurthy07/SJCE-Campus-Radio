# campusradio — Design

## 1. Goals

- A station that **never goes off air**, runs unattended 24×7 on one lab PC or a
  small VM, and is configured by students who have never written Liquidsoap.
- Live shows from anywhere on the campus network with standard DJ software.
- Listeners on phones/browsers (HLS, Icecast) and classic players (VLC, Winamp-style).
- Records everything (archive + play log), as broadcast regulators and music
  licensing bodies expect.

## 2. Architecture

```mermaid
flowchart LR
  T[station.toml] --> R[campusradio render]
  R --> L[radio.liq]
  R --> X[icecast.xml]
  R --> P[player.html]
  subgraph Liquidsoap process
    M[playlist music/] --> ROT[rotate 1:N]
    J[playlist jingles/] --> ROT
    S1[playlist shows/a] --> SW[switch by time]
    S2[playlist shows/b] --> SW
    ROT --> SW
    Q[request.queue] --> PG[fallback track-sensitive]
    SW --> PG
    PG --> BS[blank.skip] --> XF[crossfade]
    H[input.harbor :8005] --> BL[blank.strip] --> RF[fallback track-insensitive]
    XF --> RF
    SIL[blank] --> RF
    RF --> N[normalize] --> MS[mksafe]
    MS --> O1[output.icecast mp3]
    MS --> O2[output.icecast opus]
    MS --> O3[output.file.hls]
    MS --> O4[output.file archive]
    MS --> MD[on_metadata → nowplaying.json, playlog.jsonl]
    TEL[telnet :1234] -.-> Q
    TEL -.-> PG
  end
  O1 & O2 --> IC[Icecast :8000] --> LIS[listeners]
  O3 --> WEB[campusradio serve :8080] --> LIS
  CLI[campusradio CLI] -.-> TEL
  DJ[BUTT / Mixxx / campusradio dj] --> H
```

## 3. Priorities (who is on air)

| Priority | Source | Switch behaviour |
|----------|--------|------------------|
| 1 | Live DJ (harbor) | Interrupts immediately (`track_sensitive=false`); dropped after `max_silence` s of silence |
| 2 | Listener requests | After the current track ends |
| 3 | Scheduled show for the current time slot | At track boundaries (`switch track_sensitive=true`) |
| 4 | Music rotation (+ jingle every N songs) | default |
| 5 | Emergency file or silence | Only if all above fail; `mksafe` guarantees a stream |

## 4. Key decisions

| Decision | Alternatives | Reason |
|----------|--------------|--------|
| Generate Liquidsoap from TOML | Students write `.liq` directly | Lower entry barrier, validation (ports, overlapping shows) before air; the generated script is readable and is the teaching material |
| Shows as folders + weekly slots | Full traffic/EPG system (e.g. LibreTime/AzuraCast) | Enough for a college; AzuraCast is the "production" comparison in the assignment |
| Harbor (Icecast source protocol) for DJs | SRT/RTMP ingest | Every DJ app speaks it; zero extra software |
| Telnet control + thin Python client | HTTP API (`harbor.http.register`) | Available in all 2.x versions; HTTP API is a stretch goal |
| Icecast + HLS | Icecast only | Icecast = low latency (~2–5 s) and universal; HLS = browser/phone friendly, CDN-able (~15–25 s latency) |
| Opus 96k + MP3 128k | AAC via fdk-aac | Both encoders are in every Liquidsoap build; AAC is used for HLS via the FFmpeg encoder |
| Hourly archive `reopen_when={0m}` | Continuous single file | Easy retention (`find -mtime +90 -delete`), files map to log times |
| JSON-lines play log | CSV | No escaping issues with titles containing commas/quotes |
| Python stdlib only | Jinja2, click | `pip install` always works on lab machines |

## 5. Timing and latency

| Path | Typical latency | Main contributor |
|------|-----------------|------------------|
| DJ mic → harbor → Icecast → VLC | 3–8 s | DJ encoder buffer + Liquidsoap buffer + player buffer |
| → HLS player | 15–30 s | 4 s segments × 3 segments buffered + playlist refresh |
| Request → on air | until current track ends | `track_sensitive` fallback |

## 6. Operations

- **Start on boot:** systemd unit running `campusradio start` in the station folder, or `docker compose up -d`.
- **Monitoring:** `campusradio status` exit code (0 = up) works with cron/Nagios; Icecast `/status-json.xsl` lists mounts and listener counts.
- **Security:** change all `change-me-*` passwords; telnet binds to 127.0.0.1 by default; only the harbor port (DJs) and Icecast port (listeners) need to be reachable.
- **Content:** `playlist(reload_mode="watch")` picks up new files without restart.

## 7. Extension points

Song request web page (HTTP endpoint with `harbor.http.register`), automatic
station IDs on the hour (`add` + time predicate), SRT ingest for remote outside
broadcasts, speech-to-text show transcripts from the archive, listener statistics
dashboard from Icecast logs, AzuraCast comparison.
