"""station.toml: defaults, loading and validation."""
from __future__ import annotations

import copy
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DAYS = {"mon": 1, "tue": 2, "wed": 3, "thu": 4, "fri": 5, "sat": 6, "sun": 7}

DEFAULTS: dict[str, Any] = {
    "station": {"name": "Campus Radio", "description": "The voice of the campus", "genre": "College",
                "url": "http://localhost:8000"},
    "paths": {"music": "music", "jingles": "jingles", "archive": "archive", "hls": "hls",
              "emergency": "", "nowplaying": "nowplaying.json", "playlog": "playlog.jsonl"},
    "rotation": {"jingle_every": 3, "crossfade": True, "crossfade_duration": 3.0, "normalize": True,
                 "skip_blank_after": 10.0},
    "live": {"enabled": True, "port": 8005, "mount": "live", "user": "source", "password": "change-me-dj",
             "max_silence": 15.0},
    "telnet": {"port": 1234, "bind": "127.0.0.1"},
    "icecast": {"enabled": True, "host": "localhost", "port": 8000, "source_password": "change-me-source",
                "admin_password": "change-me-admin", "mp3_bitrate": 128, "opus": True, "opus_bitrate": 96},
    "hls": {"enabled": True, "segment_duration": 4.0, "segments": 6, "bitrate": 128},
    "archive": {"enabled": True, "bitrate": 128},
    "show": [],
}

TIME_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


def _merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in over.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_") or "show"


@dataclass
class Station:
    root: Path
    data: dict[str, Any]

    def __getitem__(self, k: str) -> Any:
        return self.data[k]

    @property
    def shows(self) -> list[dict]:
        return self.data.get("show", [])

    def path(self, key: str) -> Path:
        p = Path(self.data["paths"][key])
        return p if p.is_absolute() else self.root / p


def load(path: str | Path = "station.toml") -> Station:
    path = Path(path)
    with open(path, "rb") as f:
        user = tomllib.load(f)
    st = Station(path.resolve().parent, _merge(DEFAULTS, user))
    errors = validate(st)
    if errors:
        raise ValueError("station.toml is invalid:\n  - " + "\n  - ".join(errors))
    return st


def validate(st: Station) -> list[str]:
    e: list[str] = []
    d = st.data
    if not isinstance(d["rotation"]["jingle_every"], int) or d["rotation"]["jingle_every"] < 0:
        e.append("rotation.jingle_every must be an integer >= 0 (0 = no jingles)")
    ports = {"live.port": d["live"]["port"], "telnet.port": d["telnet"]["port"]}
    if d["icecast"]["enabled"]:
        ports["icecast.port"] = d["icecast"]["port"]
    if len(set(ports.values())) != len(ports):
        e.append(f"ports must differ: {ports}")
    for k in ("live.password", "icecast.source_password"):
        sec, key = k.split(".")
        if '"' in str(d[sec][key]) or "\\" in str(d[sec][key]):
            e.append(f"{k} must not contain quotes or backslashes")
    names = set()
    for i, sh in enumerate(st.shows):
        where = f"show[{i}] ({sh.get('name', '?')})"
        for req in ("name", "folder", "days", "start", "end"):
            if req not in sh:
                e.append(f"{where}: missing '{req}'")
        if any(k not in sh for k in ("name", "folder", "days", "start", "end")):
            continue
        if slug(sh["name"]) in names:
            e.append(f"{where}: duplicate show name")
        names.add(slug(sh["name"]))
        bad = [x for x in sh["days"] if x not in DAYS and x not in ("daily", "weekdays", "weekend")]
        if bad:
            e.append(f"{where}: unknown days {bad}; use mon..sun, daily, weekdays, weekend")
        for k in ("start", "end"):
            if not TIME_RE.match(str(sh[k])):
                e.append(f"{where}: {k} must be HH:MM (24 h)")
        if sh["start"] == sh["end"]:
            e.append(f"{where}: start == end")
    return e


def show_days(sh: dict) -> list[int]:
    out: set[int] = set()
    for x in sh["days"]:
        if x == "daily":
            out |= set(range(1, 8))
        elif x == "weekdays":
            out |= set(range(1, 6))
        elif x == "weekend":
            out |= {6, 7}
        else:
            out.add(DAYS[x])
    return sorted(out)


def overlaps(st: Station) -> list[str]:
    """Human-readable list of overlapping shows (the earlier one in the file wins)."""
    def minutes(sh):
        a = int(sh["start"][:2]) * 60 + int(sh["start"][3:])
        b = int(sh["end"][:2]) * 60 + int(sh["end"][3:])
        return [(a, b)] if b > a else [(a, 1440), (0, b)]  # wraps midnight
    msgs = []
    shows = st.shows
    for i in range(len(shows)):
        for j in range(i + 1, len(shows)):
            common = set(show_days(shows[i])) & set(show_days(shows[j]))
            if not common:
                continue
            if any(a1 < b2 and a2 < b1 for a1, b1 in minutes(shows[i]) for a2, b2 in minutes(shows[j])):
                msgs.append(f"'{shows[i]['name']}' overlaps '{shows[j]['name']}' (first one wins)")
    return msgs


EXAMPLE = '''# Campus radio station definition. Run `campusradio render` after editing.
[station]
name = "Campus Radio"
description = "The voice of the campus"
genre = "College"
url = "http://localhost:8000"

[paths]
music = "music"          # default rotation (mp3/ogg/flac/wav), rescanned on change
jingles = "jingles"      # station IDs / jingles
archive = "archive"      # hourly recordings of everything that went on air
hls = "hls"              # HLS output for the web player
emergency = ""           # file played if everything else fails ("" = silence)

[rotation]
jingle_every = 3         # one jingle after every 3 songs (0 = never)
crossfade = true
crossfade_duration = 3.0
normalize = true         # dynamic loudness normalisation
skip_blank_after = 10.0  # skip a track after 10 s of silence inside it (dead-air protection)

[live]                   # DJs connect here with BUTT, Mixxx or ffmpeg (Icecast source protocol)
enabled = true
port = 8005
mount = "live"
user = "source"
password = "change-me-dj"
max_silence = 15.0       # a connected but silent DJ is dropped after this many seconds

[telnet]                 # control interface used by `campusradio status/request/skip`
port = 1234
bind = "127.0.0.1"

[icecast]                # listeners: http://HOST:8000/radio.mp3 and /radio.opus
enabled = true
host = "localhost"
port = 8000
source_password = "change-me-source"
admin_password = "change-me-admin"
mp3_bitrate = 128
opus = true
opus_bitrate = 96

[hls]                    # web player: hls/live.m3u8 (serve the folder over HTTP)
enabled = true
segment_duration = 4.0
segments = 6
bitrate = 128

[archive]
enabled = true
bitrate = 128

# Scheduled shows replace the music rotation in their time slot.
# days: mon..sun, daily, weekdays, weekend. Times are local, 24 h. Earlier entries win overlaps.
[[show]]
name = "Morning Raga"
folder = "shows/morning-raga"
days = ["weekdays"]
start = "07:00"
end = "09:00"

[[show]]
name = "Night Jazz"
folder = "shows/night-jazz"
days = ["fri", "sat"]
start = "22:00"
end = "02:00"
'''
