"""Integration test: runs a real Liquidsoap station for ~30 s (skipped if liquidsoap is missing).
Icecast is disabled; HLS, archive, telnet control, requests and a live DJ are exercised."""
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(not (shutil.which("liquidsoap") and shutil.which("ffmpeg")),
                                reason="needs liquidsoap and ffmpeg")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def cr(*args, cwd):
    return subprocess.run([sys.executable, "-m", "campusradio", *args], cwd=cwd, capture_output=True, text=True)


def test_station_end_to_end(tmp_path):
    root = tmp_path / "st"
    assert cr("init", str(root), "--demo", "--demo-seconds", "8", cwd=tmp_path).returncode == 0
    cfg = (root / "station.toml").read_text()
    tport, lport = free_port(), free_port()
    cfg = cfg.replace("port = 1234", f"port = {tport}").replace("port = 8005", f"port = {lport}")
    (root / "station.toml").write_text(cfg)
    r = cr("check", "--no-icecast", cwd=root)
    assert r.returncode == 0, r.stdout + r.stderr

    station = subprocess.Popen([sys.executable, "-m", "campusradio", "start", "--no-icecast", "--duration", "40"],
                               cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        for _ in range(60):
            if cr("status", cwd=root).returncode == 0:
                break
            time.sleep(0.5)
        st = json.loads(cr("status", cwd=root).stdout)
        assert st["running"] and st["now_playing"]["source"] in ("music", "jingles", "show_morning_raga", "show_night_jazz")

        req = json.loads(cr("request", "music/demo_song_04.mp3", cwd=root).stdout)
        assert req["request_id"].isdigit()

        dj = subprocess.Popen(["ffmpeg", "-v", "error", "-re", "-f", "lavfi", "-i", "sine=frequency=1500:duration=6",
                               "-c:a", "libmp3lame", "-b:a", "128k", "-content_type", "audio/mpeg", "-ice_name", "Pytest DJ",
                               "-f", "mp3", f"icecast://source:change-me-dj@127.0.0.1:{lport}/live"])
        time.sleep(3)
        assert "connected" in json.loads(cr("status", cwd=root).stdout)["live"]
        dj.wait(15)
        assert (root / "hls" / "live.m3u8").exists()
        time.sleep(14)  # request plays after the live set
    finally:
        station.terminate()
        station.wait(20)
    log = [json.loads(l) for l in (root / "playlog.jsonl").read_text().splitlines()]
    sources = {e.get("source") for e in log}
    assert "live" in sources and "requests" in sources, sources
    assert any(e.get("artist") == "Pytest DJ" for e in log)
    assert list((root / "archive").rglob("*.mp3")), "archive recording missing"
