# Instructions for AI coding agents

Goal: install `campusradio` and prove a demo station works end to end.
Icecast is optional for testing (`--no-icecast`); Liquidsoap and FFmpeg are required.

## Install and verify (copy exactly)

```bash
cd mini_projects/12-campus-radio
liquidsoap --version | head -1     # need >= 2.2; Debian/Ubuntu: sudo apt-get install -y liquidsoap
ffmpeg -version | head -1
make install
make test                          # expect: 7 passed (~40 s; live test is skipped if liquidsoap is missing)
make selftest                      # expect last line: PASS: N play-log entries ...
```

## Rules

- `campusradio start` blocks: run it in the background and pass `--duration N`.
- Use `--no-icecast` unless an Icecast server is running. icecast2 refuses to run as
  root; in root containers either skip it or run it as another user.
- Liquidsoap also refuses to run as root; `render` adds `settings.init.allow_root`
  automatically when *rendering* as root (containers/CI). Do not add it otherwise.
- Ports: telnet 1234, harbor 8005, icecast 8000 by default. In shared machines edit
  `station.toml` to use free ports (the tests do this).
- Never edit `radio.liq` by hand: change `campusradio/render.py` or `station.toml`,
  then `campusradio check` (runs `liquidsoap --check`).
- The generated script must stay compatible with Liquidsoap 2.2 and 2.4: use only the
  operators listed at the top of `render.py`; check function signatures with
  `liquidsoap -h <function>`.
- Status/request/now print JSON on stdout.

## Where to change things

| Task | File |
|------|------|
| signal flow / Liquidsoap code | `campusradio/render.py` (`render_liq`) |
| new station.toml keys | `campusradio/config.py` (`DEFAULTS`, `EXAMPLE`, `validate`) |
| new CLI command | `campusradio/cli.py` |
| telnet commands | `server.register(...)` lines in `render.py` + docs/INTERFACE.md §3 |
