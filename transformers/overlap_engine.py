"""
Overlap Engine for FocusFlow
Maps Spotify listening events to calendar contexts by computing
timestamp intersections between point-in-time plays and time-range events.

This is the core data unification logic — resolving the schema mismatch
between Spotify's point-in-time model and Calendar's time-range model.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
import config
from transformers.context_classifier import classify_events


def parse_iso_to_utc(iso_string):
    """Parse an ISO 8601 string to a timezone-aware UTC datetime."""
    dt = datetime.fromisoformat(iso_string.replace("Z", "+00:00"))
    return dt.astimezone(timezone.utc)


def _simplify_genre(raw_genres):
    """
    Map Spotify's detailed genre tags to simplified categories.
    Spotify genres are very specific (e.g., 'modern worship', 'ccm',
    'australian pop'). This maps them to broader categories for analysis.
    """
    if not raw_genres:
        return "Other"

    joined = " ".join(raw_genres).lower()

    # Order matters — check more specific patterns first
    genre_map = [
        ("Classical", ["classical", "piano", "orchestra", "romantic era", "baroque", "chamber", "symphony", "concerto"]),
        ("Worship", ["worship", "ccm", "christian", "gospel", "hymn", "hillsong", "praise"]),
        ("R&B/Soul", ["r&b", "soul", "neo soul", "urban contemporary"]),
        ("Hip-Hop", ["hip hop", "hip-hop", "rap", "trap"]),
        ("K-Pop", ["k-pop", "korean"]),
        ("Indie", ["indie", "alternative", "alt"]),
        ("Rock", ["rock", "metal", "punk", "grunge"]),
        ("Electronic", ["electronic", "edm", "house", "techno", "dance", "synth"]),
        ("Jazz", ["jazz", "bossa", "swing"]),
        ("Folk", ["folk", "acoustic", "singer-songwriter", "americana"]),
        ("Pop", ["pop"]),
    ]

    for category, keywords in genre_map:
        if any(kw in joined for kw in keywords):
            return category

    return "Other"


# Manual artist → genre mapping for known artists.
# This serves as the primary genre source and is more accurate than
# API-sourced tags. For unknown artists, the pipeline falls back to
# MusicBrainz API or Spotify artist genres if available.
ARTIST_GENRE_MAP = {
    # Worship / Christian
    "CityAlight": "Worship",
    "Hillsong UNITED": "Worship",
    "Hillsong Young & Free": "Worship",
    "Hymns of Grace": "Worship",
    "Matt Boswell": "Worship",
    "North Point Worship": "Worship",
    "Norton Hall Band": "Worship",
    "Phil Wickham": "Worship",
    "Shane & Shane": "Worship",
    "Sovereign Grace Music": "Worship",
    "The Worship Initiative": "Worship",
    "Citizens": "Worship",
    # R&B / Soul
    "Christian Kuria": "R&B/Soul",
    "Khamari": "R&B/Soul",
    "Mac Ayres": "R&B/Soul",
    "Sarah Kang": "R&B/Soul",
    "Luke Chiang": "R&B/Soul",
    "keshi": "R&B/Soul",
    # K-Pop / Asian Pop
    "JHIN": "K-Pop",
    "KAIRO": "K-Pop",
    "Will Pan": "Mandopop",
    "hongjoin": "K-Pop",
    "cykim": "K-Pop",
    "Emi Choi": "K-Pop",
    "HYBS": "Indie",
    # Indie / Pop
    "Laufey": "Jazz",
    "girl in red": "Indie",
    "Rocco": "Indie",
    "Nathan Drake": "R&B/Soul",
}


def _get_genre_for_artist(artist_name, artist_id, genre_cache):
    """
    Get genre for an artist using this priority:
    1. Manual mapping (most accurate)
    2. Cached API data (Spotify or MusicBrainz)
    3. Fallback to 'Other'
    """
    # 1. Check manual map
    if artist_name in ARTIST_GENRE_MAP:
        return ARTIST_GENRE_MAP[artist_name]

    # 2. Check API cache
    if artist_id and artist_id in genre_cache:
        raw_genres = genre_cache[artist_id].get("genres", [])
        if raw_genres:
            return _simplify_genre(raw_genres)

    return "Other"


def build_unified_timeline():
    """
    Load cached Spotify and Calendar data, classify events,
    compute overlaps, and return a unified pandas DataFrame.

    Returns:
        pd.DataFrame with columns:
            - played_at (UTC datetime)
            - track_id, track_name, artist_name, all_artists
            - album_name, duration_ms
            - context_type (meeting, focus, personal, transit, class, unscheduled)
            - event_summary (calendar event title, or None)
            - event_start, event_end (UTC datetimes, or None)
            - day_of_week (0=Monday, 6=Sunday)
            - hour_of_day (0-23)
            - date (date only)
    """
    # ── Load raw data ──
    spotify_file = config.RAW_DATA_DIR / "spotify_plays.json"
    calendar_file = config.RAW_DATA_DIR / "calendar_events.json"

    if not spotify_file.exists():
        raise FileNotFoundError(
            "No Spotify data found. Run: python extractors/spotify_extractor.py"
        )

    spotify_plays = json.loads(spotify_file.read_text())
    print(f"  Loaded {len(spotify_plays)} Spotify plays")

    # Load genre cache
    genre_file = config.RAW_DATA_DIR / "artist_genres.json"
    genre_cache = {}
    if genre_file.exists():
        genre_cache = json.loads(genre_file.read_text())
        print(f"  Loaded genres for {len(genre_cache)} artists")

    # Calendar data is optional (pipeline still works without it)
    calendar_events = []
    if calendar_file.exists():
        calendar_events = json.loads(calendar_file.read_text())
        print(f"  Loaded {len(calendar_events)} calendar events")
    else:
        print("  ⚠️  No calendar data found — all plays will be marked 'unscheduled'")

    # ── Classify calendar events ──
    if calendar_events:
        calendar_events = classify_events(calendar_events)

    # ── Parse calendar events into lookup-friendly format ──
    cal_ranges = []
    for event in calendar_events:
        try:
            cal_ranges.append({
                "start": parse_iso_to_utc(event["start_time"]),
                "end": parse_iso_to_utc(event["end_time"]),
                "summary": event.get("summary", ""),
                "context_type": event.get("context_type", "unclassified"),
                "attendee_count": event.get("attendee_count", 0),
            })
        except (ValueError, KeyError) as e:
            continue  # Skip malformed events

    # Sort by start time for efficient lookup
    cal_ranges.sort(key=lambda x: x["start"])

    # ── Map each Spotify play to a calendar context ──
    unified_rows = []

    for play in spotify_plays:
        played_at = parse_iso_to_utc(play["played_at"])
        played_at_local = played_at.astimezone(config.LOCAL_TZ)

        # Compute the play window: played_at → played_at + track duration
        duration_ms = play.get("duration_ms", 0)
        play_end = played_at + pd.Timedelta(milliseconds=duration_ms)

        # Find overlapping calendar events
        # A play overlaps an event if: play_start < event_end AND play_end > event_start
        matching_event = None
        for cal in cal_ranges:
            if played_at < cal["end"] and play_end > cal["start"]:
                matching_event = cal
                break  # Take the first (earliest) match

        # Build unified row
        artist_id = play.get("artist_id", "")
        artist_name = play.get("artist_name", "Unknown")
        primary_genre = _get_genre_for_artist(artist_name, artist_id, genre_cache)

        row = {
            "played_at": played_at,
            "track_id": play.get("track_id", ""),
            "track_name": play.get("track_name", "Unknown"),
            "artist_id": artist_id,
            "artist_name": artist_name,
            "all_artists": play.get("all_artists", ""),
            "album_name": play.get("album_name", "Unknown"),
            "duration_ms": duration_ms,
            "duration_min": round(duration_ms / 60000, 2),
            "genre": primary_genre,
            "raw_genres": ", ".join(genre_cache.get(artist_id, {}).get("genres", [])),
            # Calendar context
            "context_type": matching_event["context_type"] if matching_event else "unscheduled",
            "event_summary": matching_event["summary"] if matching_event else None,
            "event_start": matching_event["start"] if matching_event else None,
            "event_end": matching_event["end"] if matching_event else None,
            # Derived time features
            "day_of_week": played_at_local.weekday(),
            "day_name": played_at_local.strftime("%A"),
            "hour_of_day": played_at_local.hour,
            "date": played_at_local.date(),
        }
        unified_rows.append(row)

    df = pd.DataFrame(unified_rows)

    if not df.empty:
        df = df.sort_values("played_at").reset_index(drop=True)

    print(f"  ✅ Built unified timeline: {len(df)} rows")

    # Print context distribution
    if not df.empty:
        print(f"\n  Context distribution:")
        for ctx, count in df["context_type"].value_counts().items():
            pct = count / len(df) * 100
            print(f"    {ctx:15s} {count:4d} plays ({pct:.1f}%)")

    return df


def save_unified_data(df):
    """Save the unified DataFrame to CSV and SQLite."""
    # CSV export
    csv_path = config.DATA_DIR / "unified_timeline.csv"
    df.to_csv(csv_path, index=False)
    print(f"\n  💾 Saved to {csv_path}")

    # SQLite export
    import sqlite3
    conn = sqlite3.connect(str(config.SQLITE_DB_PATH))
    df.to_sql("unified_timeline", conn, if_exists="replace", index=False)

    # Also create a daily summary table
    if not df.empty:
        daily = df.groupby("date").agg(
            total_tracks=("track_id", "count"),
            unique_tracks=("track_id", "nunique"),
            unique_artists=("artist_name", "nunique"),
            total_listening_min=("duration_min", "sum"),
            most_common_context=("context_type", lambda x: x.mode().iloc[0] if not x.empty else "unknown"),
        ).reset_index()
        daily.to_sql("daily_summary", conn, if_exists="replace", index=False)
        print(f"  💾 Saved daily_summary table ({len(daily)} days)")

    conn.close()
    print(f"  💾 Saved to {config.SQLITE_DB_PATH}")


# ──────────────────────────────────────────────
# Run directly to test
# ──────────────────────────────────────────────
if __name__ == "__main__":
    print("🔗 Building unified timeline...\n")
    df = build_unified_timeline()
    if not df.empty:
        save_unified_data(df)
        print(f"\n📊 Preview (first 5 rows):")
        print(df[["played_at", "track_name", "artist_name", "context_type"]].head().to_string())
    else:
        print("\n  No data to unify. Run the extractors first.")