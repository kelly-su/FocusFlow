"""
FocusFlow Pipeline Orchestrator
Runs the full ETL pipeline: Extract → Transform → Load

Usage:
    python pipeline.py              # Run full pipeline
    python pipeline.py --spotify    # Extract Spotify only
    python pipeline.py --calendar   # Extract Calendar only
    python pipeline.py --transform  # Transform only (skip extraction)
"""

import sys
import argparse
from datetime import datetime, timezone

from extractors.spotify_extractor import SpotifyExtractor
from extractors.calendar_extractor import CalendarExtractor
from transformers.overlap_engine import build_unified_timeline, save_unified_data


def run_pipeline(skip_spotify=False, skip_calendar=False, skip_extract=False, calendar_days=30):
    """Run the full FocusFlow pipeline."""
    start_time = datetime.now()
    print("=" * 50)
    print("  FocusFlow Pipeline")
    print(f"  Started: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 50)

    # ── EXTRACT ──
    if not skip_extract:
        print("\n📥 PHASE 1: EXTRACTION")
        print("─" * 40)

        if not skip_spotify:
            try:
                spotify = SpotifyExtractor()
                spotify.extract_and_save()
            except Exception as e:
                print(f"  ⚠️  Spotify extraction failed: {e}")
                print("  Continuing with cached data if available...\n")

        if not skip_calendar:
            try:
                calendar = CalendarExtractor()
                calendar.extract_and_save(days_back=calendar_days)
            except Exception as e:
                print(f"  ⚠️  Calendar extraction failed: {e}")
                print("  Continuing with cached data if available...\n")

    # ── TRANSFORM ──
    print("\n🔄 PHASE 2: TRANSFORM & UNIFY")
    print("─" * 40)

    try:
        df = build_unified_timeline()
    except FileNotFoundError as e:
        print(f"\n❌ {e}")
        print("Run the extractors first to collect data.")
        sys.exit(1)

    # ── LOAD ──
    if not df.empty:
        print("\n💾 PHASE 3: LOAD")
        print("─" * 40)
        save_unified_data(df)

    # ── DONE ──
    elapsed = (datetime.now() - start_time).total_seconds()
    print(f"\n{'=' * 50}")
    print(f"  ✅ Pipeline complete in {elapsed:.1f}s")
    print(f"  {len(df)} unified records")
    print(f"{'=' * 50}\n")

    return df


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="FocusFlow ETL Pipeline")
    parser.add_argument("--spotify", action="store_true", help="Extract Spotify only")
    parser.add_argument("--calendar", action="store_true", help="Extract Calendar only")
    parser.add_argument("--transform", action="store_true", help="Skip extraction, transform only")
    parser.add_argument("--days", type=int, default=30, help="Days of calendar history (default: 30)")
    args = parser.parse_args()

    if args.spotify:
        spotify = SpotifyExtractor()
        spotify.extract_and_save()
        spotify.show_summary()
    elif args.calendar:
        calendar = CalendarExtractor()
        calendar.extract_and_save(days_back=args.days)
        calendar.show_summary()
    elif args.transform:
        run_pipeline(skip_extract=True)
    else:
        run_pipeline(calendar_days=args.days)
