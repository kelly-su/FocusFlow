import json
from zoneinfo import ZoneInfo

import pytest

import config
from transformers.overlap_engine import build_unified_timeline


@pytest.fixture
def build(tmp_path, monkeypatch):
    """Build a timeline from test data in a temporary folder, never the real data."""
    monkeypatch.setattr(config, "RAW_DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "LOCAL_TZ", ZoneInfo("America/Los_Angeles"))

    def _build(plays, events=()):
        (tmp_path / "spotify_plays.json").write_text(json.dumps(plays))
        (tmp_path / "calendar_events.json").write_text(json.dumps(list(events)))
        return build_unified_timeline()

    return _build


def play(played_at, seconds=180):
    return {"played_at": played_at, "track_id": "t1", "duration_ms": seconds * 1000}


def event(title, start, end):
    return {"summary": title, "start_time": start, "end_time": end}


# 10:00-11:00 AM in Los Angeles is 17:00-18:00 UTC
DEEP_WORK = event("Deep work", "2026-04-20T10:00:00-07:00", "2026-04-20T11:00:00-07:00")


@pytest.mark.parametrize(
    "played_at, expected",
    [
        ("2026-04-20T16:30:00Z", "unscheduled"),  # ends well before the event
        ("2026-04-20T16:57:00Z", "unscheduled"),  # ends exactly as the event starts
        ("2026-04-20T16:59:00Z", "focus"),        # starts before, runs into the event
        ("2026-04-20T17:30:00Z", "focus"),        # fully inside
        ("2026-04-20T17:59:00Z", "focus"),        # starts inside, runs past the end
        ("2026-04-20T18:00:00Z", "unscheduled"),  # starts exactly as the event ends
    ],
)
def test_play_matches_event_only_when_they_overlap(build, played_at, expected):
    df = build([play(played_at)], [DEEP_WORK])
    assert df.loc[0, "context_type"] == expected


def test_no_calendar_events_means_unscheduled(build):
    df = build([play("2026-04-20T17:30:00Z")])
    assert df.loc[0, "context_type"] == "unscheduled"


@pytest.mark.parametrize(
    "played_at, day, hour, date",
    [
        ("2026-04-25T01:30:00Z", "Friday", 18, "2026-04-24"),  # evening, already Saturday in UTC
        ("2026-04-21T06:59:00Z", "Monday", 23, "2026-04-20"),  # one minute before local midnight
        ("2026-04-21T07:00:00Z", "Tuesday", 0, "2026-04-21"),  # exactly local midnight
        ("2026-03-08T09:59:00Z", "Sunday", 1, "2026-03-08"),   # just before clocks go forward
        ("2026-03-08T10:00:00Z", "Sunday", 3, "2026-03-08"),   # just after: 2 AM never happens
    ],
)
def test_day_hour_and_date_are_local(build, played_at, day, hour, date):
    row = build([play(played_at)]).loc[0]
    assert (row["day_name"], row["hour_of_day"], str(row["date"])) == (day, hour, date)


@pytest.mark.xfail(strict=True, reason="Known bug: the first match wins, not the longest overlap")
def test_event_with_most_overlap_wins(build):
    drive = event("Drive", "2026-04-20T09:00:00-07:00", "2026-04-20T10:00:00-07:00")
    df = build([play("2026-04-20T16:59:59Z")], [drive, DEEP_WORK])  # 1s of Drive, 179s of Deep work
    assert df.loc[0, "context_type"] == "focus"