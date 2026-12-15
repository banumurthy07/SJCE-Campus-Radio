"""Pure-Python tests: config validation, schedule predicates, rendering."""
import datetime as dt
from pathlib import Path

import pytest

from campusradio.cli import current_show
from campusradio.config import EXAMPLE, Station, _merge, DEFAULTS, load, overlaps, validate
from campusradio.render import predicate, render_liq


@pytest.fixture()
def station(tmp_path):
    (tmp_path / "station.toml").write_text(EXAMPLE)
    return load(tmp_path / "station.toml")


def test_example_is_valid(station):
    assert validate(station) == []
    assert [s["name"] for s in station.shows] == ["Morning Raga", "Night Jazz"]


def test_predicates():
    assert predicate({"days": ["weekdays"], "start": "07:00", "end": "09:30"}) == \
        "{ (1w or 2w or 3w or 4w or 5w) and 7h-9h30m }"
    # crossing midnight: Friday 22:00 -> Saturday 02:00
    assert predicate({"days": ["fri"], "start": "22:00", "end": "02:00"}) == \
        "{ ((5w) and 22h-23h59m59s) or ((6w) and 0h-2h) }"
    # Sunday night wraps to Monday
    assert "(1w) and 0h-1h" in predicate({"days": ["sun"], "start": "23:00", "end": "01:00"})


def test_validation_errors(tmp_path):
    bad = _merge(DEFAULTS, {"show": [{"name": "X", "folder": "x", "days": ["funday"], "start": "25:00", "end": "26:00"}],
                            "live": {"port": 1234}})
    errs = validate(Station(tmp_path, bad))
    assert any("unknown days" in e for e in errs)
    assert any("HH:MM" in e for e in errs)
    assert any("ports must differ" in e for e in errs)


def test_overlaps(tmp_path):
    d = _merge(DEFAULTS, {"show": [
        {"name": "A", "folder": "a", "days": ["mon"], "start": "08:00", "end": "10:00"},
        {"name": "B", "folder": "b", "days": ["daily"], "start": "09:00", "end": "11:00"},
        {"name": "C", "folder": "c", "days": ["tue"], "start": "08:00", "end": "10:00"}]})
    msgs = overlaps(Station(tmp_path, d))
    assert len(msgs) == 2  # A-B on Monday, B-C on Tuesday


def test_current_show(station):
    fri_2300 = dt.datetime(2026, 11, 20, 23, 0)   # a Friday
    sat_0100 = dt.datetime(2026, 11, 21, 1, 0)
    mon_0800 = dt.datetime(2026, 11, 23, 8, 0)
    sun_0100 = dt.datetime(2026, 11, 22, 1, 0)    # Sat-night show runs into Sunday
    tue_1200 = dt.datetime(2026, 11, 24, 12, 0)
    assert current_show(station, fri_2300) == "Night Jazz"
    assert current_show(station, sat_0100) == "Night Jazz"
    assert current_show(station, sun_0100) == "Night Jazz"
    assert current_show(station, mon_0800) == "Morning Raga"
    assert current_show(station, tue_1200) is None


def test_render_contains_everything(station):
    liq = render_liq(station, allow_root=False)
    for needle in ('input.harbor(id="live", "live", port=8005', 'request.queue(id="requests")',
                   "rotate(id=\"rotation\", weights=[1, 3]", 'mount="radio.mp3"', 'mount="radio.opus"',
                   "output.file.hls(", 'time.string("archive/%Y-%m-%d/%H-%M.mp3")', "show_night_jazz",
                   'namespace="station"', "crossfade(", "normalize(", "blank.skip("):
        assert needle in liq, needle
    assert "allow_root" not in liq
    off = Station(station.root, _merge(station.data, {"icecast": {"enabled": False}, "rotation": {"jingle_every": 0}}))
    liq2 = render_liq(off, allow_root=False)
    assert "output.icecast" not in liq2 and "rotation = music" in liq2
