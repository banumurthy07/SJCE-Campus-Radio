# 12 · campusradio — A Campus Radio Station on Liquidsoap

A complete internet radio station for the college, defined in one `station.toml`
and run by [Liquidsoap](https://www.liquidsoap.info/) (the open-source audio
stream generator used by many real stations):

- 24×7 **music rotation** with **jingles** every N songs, crossfades and loudness normalisation;
- weekly **scheduled shows** (each show = a folder, e.g. *Morning Raga*, weekdays 07:00–09:00);
- **listener requests** queued from the command line;
- **live DJs** from anywhere on campus (BUTT, Mixxx, or `campusradio dj`) that take over
  instantly and hand back automatically when they disconnect or go silent;
- outputs: **Icecast** (`/radio.mp3`, `/radio.opus`), **HLS** for the web player,
  an hourly **archive** (compliance recording) and a **play log** (for music-licence reports);
- dead-air protection (skips silent tracks, drops silent DJs, never stops transmitting).

```
 music/ ─► rotation(jingles 1:3) ─┐
 shows/<show>/ ─► switch(by time) ─┤─► requests ─► fallback ─► crossfade ─► normalize ─┬─► Icecast  mp3 / opus
                                   │      queue      ▲  ▲                              ├─► HLS     hls/live.m3u8
 DJ (BUTT/Mixxx/ffmpeg) ─► harbor :8005/live ────────┘  └── silence (never off air)    ├─► archive/YYYY-MM-DD/HH-MM.mp3
 campusradio CLI ◄──── telnet :1234 (status, request, skip) ───────────────────────────┴─► nowplaying.json, playlog.jsonl
```

| Doc | Content |
|-----|---------|
| [docs/ASSIGNMENT.md](docs/ASSIGNMENT.md) | Student brief, milestones, experiments, grading |
| [docs/DESIGN.md](docs/DESIGN.md) | Signal flow, priorities, design decisions, operations |
| [docs/INTERFACE.md](docs/INTERFACE.md) | CLI, station.toml schema, telnet commands, stream endpoints, files |
| [AGENTS.md](AGENTS.md) | Exact steps for AI coding agents |

## Requirements

| Tool | Version | Install (Ubuntu/Debian) |
|------|---------|--------------------------|
| Python | ≥ 3.11 | `sudo apt install python3 python3-venv` |
| Liquidsoap | ≥ 2.2 (2.4.x recommended) | `sudo apt install liquidsoap` (distro, often 2.2) or the official repo: `curl -fsSL https://repo.liquidsoap.info/setup.sh \| sudo sh && sudo apt install liquidsoap` |
| FFmpeg | ≥ 6 | `sudo apt install ffmpeg` |
| Icecast | 2.4 | `sudo apt install icecast2` (or use Docker, below) |

macOS: `brew install liquidsoap ffmpeg icecast` (or `opam install liquidsoap`). Windows: use WSL2 or Docker.

## Install and first run

```bash
cd mini_projects/12-campus-radio
make install && source .venv/bin/activate
campusradio doctor
make test                      # unit tests + a 40 s live station test
make selftest                  # CLI walkthrough → PASS

campusradio init mystation --demo   # station.toml + royalty-free generated songs/jingles/shows
cd mystation
campusradio check              # validates config, content and `liquidsoap --check`
campusradio start              # starts icecast2 (as your user) + liquidsoap; Ctrl+C stops
```

In other terminals (from `mystation/`):

```bash
campusradio listen                              # ffplay http://localhost:8000/radio.mp3
campusradio serve                               # web player: http://localhost:8080/player.html
campusradio status                              # now playing, queue, live, current show
campusradio request ~/Music/song.mp3            # listener request
campusradio skip
campusradio dj --file interview.mp3             # go live with a file (or --input "-f pulse -i default")
campusradio schedule
```

**DJ software:** BUTT → Settings → Server → Type *Icecast*, address = station host,
port `8005`, mount `live`, user `source`, password from `station.toml [live]`.

**No Icecast installed?** `campusradio start --no-icecast` (HLS + archive only) or Docker:

```bash
campusradio compose && docker compose up -d     # icecast + liquidsoap 2.4.6 containers
```

(The Liquidsoap container must be able to write `archive/` and `hls/`:
`chmod -R a+rwX archive hls` once. Check available image tags at
hub.docker.com/r/savonet/liquidsoap.)

## Layout

```
campusradio/config.py   station.toml defaults, validation, overlaps
campusradio/render.py   → radio.liq, icecast.xml, docker-compose.yml
campusradio/telnet.py   Liquidsoap telnet client
campusradio/cli.py      command line (init, render, check, start, status, request, dj, ...)
tests/                  unit tests + live Liquidsoap integration test
```
