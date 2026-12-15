"""campusradio command line."""
from __future__ import annotations

import argparse
import datetime as dt
import functools
import http.server
import json
import os
import platform
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

from . import __version__
from .config import EXAMPLE, load, overlaps, show_days, slug
from .render import write_all, write_docker
from .telnet import TelnetError, command

AUDIO_EXT = {".mp3", ".ogg", ".opus", ".flac", ".wav", ".m4a", ".aac"}
PLAYER_HTML = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{name}</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>body{{font-family:system-ui,sans-serif;max-width:560px;margin:3rem auto;padding:0 1rem}}
#np{{font-size:1.2rem;margin:1rem 0}} small{{color:#666}}</style></head><body>
<h1>{name}</h1><p>{description}</p>
<audio id="a" controls preload="none" style="width:100%"></audio>
<p><label><input type="radio" name="src" value="hls" checked> HLS (hls/live.m3u8)</label>
<label><input type="radio" name="src" value="ice"> Icecast MP3</label></p>
<div id="np">…</div><small>Now-playing refreshes every 5 s from nowplaying.json</small>
<script src="https://cdn.jsdelivr.net/npm/hls.js@1"></script>
<script>
const a=document.getElementById('a'); let hls;
const ICE='http://'+location.hostname+':{ice_port}/radio.mp3';
function load(kind){{ if(hls){{hls.destroy();hls=null}}
  if(kind==='ice'){{a.src=ICE;return}}
  if(a.canPlayType('application/vnd.apple.mpegurl')){{a.src='hls/live.m3u8'}}
  else if(window.Hls&&Hls.isSupported()){{hls=new Hls({{liveSyncDurationCount:3}});hls.loadSource('hls/live.m3u8');hls.attachMedia(a)}} }}
document.querySelectorAll('input[name=src]').forEach(r=>r.onchange=()=>load(r.value)); load('hls');
async function np(){{try{{const m=await (await fetch('nowplaying.json?'+Date.now())).json();
  document.getElementById('np').textContent=(m.artist?m.artist+' — ':'')+(m.title||m.filename||'live')}}catch(e){{}}}}
np(); setInterval(np,5000);
</script></body></html>
"""


def _station(a, overrides: dict | None = None):
    st = load(a.config)
    if overrides or getattr(a, "no_icecast", False):
        from .config import _merge
        over = dict(overrides or {})
        if getattr(a, "no_icecast", False):
            over = _merge(over, {"icecast": {"enabled": False}})
        st.data = _merge(st.data, over)
    return st


def _tel(a, cmd: str) -> str:
    st = load(a.config)
    return command(cmd, "127.0.0.1" if st["telnet"]["bind"] in ("0.0.0.0", "::") else st["telnet"]["bind"],
                   st["telnet"]["port"])


# ---------------------------------------------------------------- init / demo
def _tone(path: Path, seconds: float, notes: list[float], title: str, artist: str, album: str) -> None:
    """A small synthetic 'song': notes of a chord arpeggio with an envelope (royalty free!)."""
    n = len(notes)
    seg = seconds / n
    expr = "+".join(
        f"between(t,{i*seg:.3f},{(i+1)*seg:.3f})*0.25*sin(2*PI*{fr}*t)*(1-exp(-8*(t-{i*seg:.3f})))"
        for i, fr in enumerate(notes))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    f"aevalsrc='{expr}|{expr}':s=44100:d={seconds}", "-metadata", f"title={title}",
                    "-metadata", f"artist={artist}", "-metadata", f"album={album}",
                    "-c:a", "libmp3lame", "-b:a", "128k", str(path)], check=True)


def make_demo_content(root: Path, seconds: float) -> None:
    scales = [[261.6, 329.6, 392.0, 523.3], [293.7, 370.0, 440.0, 587.3], [329.6, 415.3, 493.9, 659.3],
              [220.0, 277.2, 329.6, 440.0], [246.9, 311.1, 370.0, 493.9], [196.0, 246.9, 293.7, 392.0]]
    (root / "music").mkdir(exist_ok=True)
    for i, sc in enumerate(scales, 1):
        _tone(root / "music" / f"demo_song_{i:02d}.mp3", seconds, sc * 2, f"Demo Song {i}", f"Demo Band {1 + i % 3}", "Demo Album")
    (root / "jingles").mkdir(exist_ok=True)
    _tone(root / "jingles" / "station_id.mp3", 2.0, [880, 1320, 1760], "Station ID", "Campus Radio", "Jingles")
    for show, notes in (("morning-raga", [130.8, 196.0, 261.6, 196.0]), ("night-jazz", [233.1, 293.7, 349.2, 415.3])):
        d = root / "shows" / show
        d.mkdir(parents=True, exist_ok=True)
        for k in (1, 2):
            _tone(d / f"{show}_{k}.mp3", seconds, notes * 2, f"{show.replace('-', ' ').title()} {k}", "Show Host", show)


def cmd_init(a) -> int:
    root = Path(a.dir)
    root.mkdir(parents=True, exist_ok=True)
    cfg = root / "station.toml"
    if cfg.exists() and not a.force:
        print(f"{cfg} exists (use --force)", file=sys.stderr)
        return 1
    cfg.write_text(EXAMPLE)
    for d in ("music", "jingles", "archive", "hls", "shows/morning-raga", "shows/night-jazz"):
        (root / d).mkdir(parents=True, exist_ok=True)
    if a.demo:
        make_demo_content(root, a.demo_seconds)
    (root / ".gitignore").write_text("archive/\nhls/\n.campusradio/\nnowplaying.json\nplaylog.jsonl\n")
    print(json.dumps({"station": str(root.resolve()), "config": str(cfg), "demo_content": a.demo}))
    return 0


# ------------------------------------------------------------------ render / check
def cmd_render(a) -> int:
    st = _station(a)
    files = write_all(st)
    st_name = st["station"]
    (st.root / "player.html").write_text(PLAYER_HTML.format(name=st_name["name"], description=st_name["description"],
                                                            ice_port=st["icecast"]["port"]))
    files["player"] = str(st.root / "player.html")
    for w in overlaps(st):
        print(f"warning: {w}", file=sys.stderr)
    print(json.dumps(files))
    return 0


def _audio_count(p: Path) -> int:
    return sum(1 for x in p.rglob("*") if x.suffix.lower() in AUDIO_EXT) if p.exists() else 0


def cmd_check(a) -> int:
    st = _station(a)
    ok = True
    write_all(st)
    for label, path in [("music", st.path("music")), ("jingles", st.path("jingles"))] + \
            [(f"show '{s['name']}'", st.root / s["folder"]) for s in st.shows]:
        n = _audio_count(path)
        if label == "jingles" and st["rotation"]["jingle_every"] == 0:
            continue
        print(f"[{' OK ' if n else 'WARN'}] {label}: {n} audio files in {path}")
        ok &= label != "music" or n > 0
    for w in overlaps(st):
        print(f"[WARN] {w}")
    if not shutil.which("liquidsoap"):
        print("[FAIL] liquidsoap not installed (see README)")
        return 1
    r = subprocess.run(["liquidsoap", "--check", "radio.liq"], cwd=st.root, capture_output=True, text=True)
    errs = [l for l in (r.stdout + r.stderr).splitlines() if "rror" in l]
    print(f"[{' OK ' if r.returncode == 0 else 'FAIL'}] liquidsoap --check radio.liq" + ("" if r.returncode == 0 else ":\n" + (r.stdout + r.stderr)[-2000:]))
    for e in errs[:5]:
        print("       " + e)
    return 0 if (ok and r.returncode == 0) else 1


# ------------------------------------------------------------------ run
def _port_open(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex((host, port)) == 0


def cmd_start(a) -> int:
    st = _station(a)
    files = write_all(st)
    procs: list[subprocess.Popen] = []
    ice = st["icecast"]
    if ice["enabled"] and not a.external_icecast:
        if _port_open(int(ice["port"])):
            print(f"icecast: something already listens on :{ice['port']}, using it", file=sys.stderr)
        elif shutil.which("icecast2") or shutil.which("icecast"):
            if hasattr(os, "geteuid") and os.geteuid() == 0:
                print("icecast refuses to run as root; start it as a normal user or use --no-icecast / docker", file=sys.stderr)
                return 1
            exe = shutil.which("icecast2") or shutil.which("icecast")
            procs.append(subprocess.Popen([exe, "-c", files["icecast"]]))
            for _ in range(30):
                if _port_open(int(ice["port"])):
                    break
                time.sleep(0.2)
            print(f"icecast: http://localhost:{ice['port']}/  (streams: /radio.mp3 /radio.opus)", file=sys.stderr)
        else:
            print("icecast not installed: install icecast2, use docker (`campusradio compose`), or --no-icecast", file=sys.stderr)
            return 1
    if not shutil.which("liquidsoap"):
        print("liquidsoap not installed (see README)", file=sys.stderr)
        return 1
    liq = subprocess.Popen(["liquidsoap", "radio.liq"], cwd=st.root)
    procs.append(liq)
    # `kill <pid>` (SIGTERM) must also stop the children, not leave liquidsoap running
    def _term(*_):
        raise KeyboardInterrupt
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _term)
    print(f"liquidsoap: pid {liq.pid}; control: campusradio status | DJ: icecast://{st['live']['user']}:***@HOST:"
          f"{st['live']['port']}/{st['live']['mount']}", file=sys.stderr)
    t_end = time.monotonic() + a.duration if a.duration else None
    try:
        while liq.poll() is None:
            if t_end and time.monotonic() > t_end:
                break
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        for p in reversed(procs):
            if p.poll() is None:
                p.send_signal(signal.SIGINT if platform.system() != "Windows" else signal.SIGTERM)
                try:
                    p.wait(10)
                except subprocess.TimeoutExpired:
                    p.kill()
    return 0 if (liq.returncode in (0, None, -2, 130) or t_end) else liq.returncode


# ------------------------------------------------------------------ control
def current_show(st, now: dt.datetime | None = None) -> str | None:
    now = now or dt.datetime.now()
    m = now.hour * 60 + now.minute
    for sh in st.shows:
        a = int(sh["start"][:2]) * 60 + int(sh["start"][3:])
        b = int(sh["end"][:2]) * 60 + int(sh["end"][3:])
        days = show_days(sh)
        wd = now.isoweekday()
        if b > a and wd in days and a <= m < b:
            return sh["name"]
        if b <= a and ((wd in days and m >= a) or (((wd - 2) % 7 + 1) in days and m < b)):
            return sh["name"]
    return None


def cmd_status(a) -> int:
    st = load(a.config)
    out = {"station": st["station"]["name"], "scheduled_show": current_show(st)}
    try:
        out["uptime"] = _tel(a, "uptime")
        np = _tel(a, "station.nowplaying")
        out["now_playing"] = json.loads(np) if np.startswith("{") else np
        out["requests_queued"] = len(_tel(a, "requests.queue").split())
        out["live"] = _tel(a, "live.status") if st["live"]["enabled"] else "disabled"
        out["running"] = True
    except TelnetError as e:
        out["running"], out["error"] = False, str(e)
    print(json.dumps(out, indent=2))
    return 0 if out["running"] else 1


def cmd_now(a) -> int:
    print(_tel(a, "station.nowplaying"))
    return 0


def cmd_request(a) -> int:
    st = load(a.config)
    uri = a.uri
    if "://" not in uri:
        p = Path(uri).resolve()
        if not p.exists():
            print(f"no such file: {p}", file=sys.stderr)
            return 1
        uri = str(p)
    rid = _tel(a, f"requests.push {uri}")
    print(json.dumps({"request_id": rid.strip(), "uri": uri, "queue": _tel(a, "requests.queue").split()}))
    return 0


def cmd_skip(a) -> int:
    print(_tel(a, "station.skip"))
    return 0


def cmd_raw(a) -> int:
    print(_tel(a, " ".join(a.words)))
    return 0


def cmd_dj(a) -> int:
    st = load(a.config)
    lv = st["live"]
    url = f"icecast://{lv['user']}:{lv['password']}@{a.host}:{lv['port']}/{lv['mount']}"
    if a.file:
        src = ["-re", "-i", a.file]
    elif a.input:
        src = shlex.split(a.input)
    else:
        src = {"Linux": ["-f", "pulse", "-i", "default"], "Darwin": ["-f", "avfoundation", "-i", ":0"]}.get(
            platform.system(), ["-f", "dshow", "-i", "audio=Microphone"])
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "warning", *src, "-vn", "-c:a", "libmp3lame", "-b:a", "128k",
           "-ar", "44100", "-content_type", "audio/mpeg", "-ice_name", a.name, "-f", "mp3", url]
    print("going live: " + " ".join(cmd).replace(lv["password"], "***"), file=sys.stderr)
    return subprocess.call(cmd)


def cmd_listen(a) -> int:
    st = load(a.config)
    url = a.url or f"http://{a.host}:{st['icecast']['port']}/radio.mp3"
    return subprocess.call(["ffplay", "-hide_banner", "-loglevel", "warning", "-nodisp", "-autoexit", url])


def cmd_schedule(a) -> int:
    st = load(a.config)
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    rows = []
    for sh in st.shows:
        rows.append({"show": sh["name"], "days": [names[d - 1] for d in show_days(sh)], "start": sh["start"],
                     "end": sh["end"], "folder": sh["folder"], "id": "show_" + slug(sh["name"])})
    print(json.dumps({"now": current_show(st) or "music rotation", "shows": rows,
                      "overlaps": overlaps(st)}, indent=2))
    return 0


def cmd_serve(a) -> int:
    st = load(a.config)
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(st.root))
    print(f"web player: http://localhost:{a.port}/player.html", file=sys.stderr)
    http.server.ThreadingHTTPServer(("0.0.0.0", a.port), handler).serve_forever()
    return 0


def cmd_compose(a) -> int:
    st = load(a.config)
    print(json.dumps(write_docker(st)))
    print("next: docker compose up -d   (from the station folder)", file=sys.stderr)
    return 0


def cmd_doctor(a) -> int:
    def ver(cmd):
        try:
            return subprocess.run(cmd, capture_output=True, text=True).stdout.splitlines()[0]
        except Exception:
            return None
    ok = True
    for name, cmd in (("liquidsoap", ["liquidsoap", "--version"]), ("ffmpeg", ["ffmpeg", "-version"])):
        v = ver(cmd)
        print(f"[{' OK ' if v else 'FAIL'}] {name}: {v or 'not found'}")
        ok &= bool(v)
    ice = shutil.which("icecast2") or shutil.which("icecast")
    print(f"[{' OK ' if ice else 'WARN'}] icecast: {ice or 'not found (use docker or --no-icecast)'}")
    print(f"[{' OK ' if shutil.which('docker') else 'WARN'}] docker: {shutil.which('docker') or 'not found'}")
    return 0 if ok else 1


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="campusradio", description="Campus radio station built on Liquidsoap")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("-c", "--config", default="station.toml", help="station.toml (default: ./station.toml)")
    sub = p.add_subparsers(dest="cmd", required=True)

    i = sub.add_parser("init", help="create a station folder")
    i.add_argument("dir")
    i.add_argument("--demo", action="store_true", help="generate royalty-free demo songs, jingle and shows")
    i.add_argument("--demo-seconds", type=float, default=30.0)
    i.add_argument("--force", action="store_true")
    i.set_defaults(fn=cmd_init)
    for name, fn, hlp in (("render", cmd_render, "write radio.liq, icecast.xml, player.html"),
                          ("check", cmd_check, "validate config, content and the Liquidsoap script"),
                          ("start", cmd_start, "run icecast (if needed) + liquidsoap in the foreground")):
        s = sub.add_parser(name, help=hlp)
        s.add_argument("--no-icecast", action="store_true", help="disable Icecast outputs (HLS/archive only)")
        if name == "start":
            s.add_argument("--external-icecast", action="store_true", help="do not start icecast; it runs elsewhere")
            s.add_argument("--duration", type=float, help="stop after N seconds")
        s.set_defaults(fn=fn)
    sub.add_parser("status", help="now playing, queue, live, schedule (JSON)").set_defaults(fn=cmd_status)
    sub.add_parser("now", help="now playing JSON").set_defaults(fn=cmd_now)
    r = sub.add_parser("request", help="queue a song (file path or URL)")
    r.add_argument("uri")
    r.set_defaults(fn=cmd_request)
    sub.add_parser("skip", help="skip the current track").set_defaults(fn=cmd_skip)
    t = sub.add_parser("telnet", help="send a raw telnet command, e.g. `telnet help`")
    t.add_argument("words", nargs="+")
    t.set_defaults(fn=cmd_raw)
    d = sub.add_parser("dj", help="go live: stream a file or the microphone to the harbor input")
    d.add_argument("--file", help="audio file to play live (real time)")
    d.add_argument("--input", help='raw ffmpeg input args, e.g. "-f alsa -i hw:1"')
    d.add_argument("--host", default="127.0.0.1")
    d.add_argument("--name", default="Live DJ")
    d.set_defaults(fn=cmd_dj)
    l = sub.add_parser("listen", help="play the Icecast stream with ffplay")
    l.add_argument("--host", default="127.0.0.1")
    l.add_argument("--url")
    l.set_defaults(fn=cmd_listen)
    sub.add_parser("schedule", help="show the weekly schedule and what is on now").set_defaults(fn=cmd_schedule)
    sv = sub.add_parser("serve", help="serve player.html + HLS + nowplaying.json over HTTP")
    sv.add_argument("--port", type=int, default=8080)
    sv.set_defaults(fn=cmd_serve)
    sub.add_parser("compose", help="write docker-compose.yml (icecast + liquidsoap 2.4)").set_defaults(fn=cmd_compose)
    sub.add_parser("doctor", help="check installed tools").set_defaults(fn=cmd_doctor)

    a = p.parse_args(argv)
    if a.cmd not in ("init", "doctor") and not Path(a.config).exists():
        print(f"{a.config} not found: run `campusradio init mystation --demo` and cd into it, or pass -c", file=sys.stderr)
        return 1
    try:
        return a.fn(a)
    except (ValueError, TelnetError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
