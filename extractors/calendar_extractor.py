"""
Google Calendar Extractor for FocusFlow
Handles OAuth 2.0 authorization and pulls calendar events.
"""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
import config


class CalendarExtractor:
    """Extracts events from Google Calendar API."""

    def __init__(self):
        self.creds = None
        self.service = None

    def _authenticate(self):
        """Handle Google OAuth 2.0 authentication."""
        creds = None

        # Load saved token
        if config.GOOGLE_TOKEN_FILE.exists():
            try:
                creds = Credentials.from_authorized_user_file(
                    str(config.GOOGLE_TOKEN_FILE), config.GOOGLE_SCOPES
                )
            except Exception:
                pass

        # Refresh or get new credentials
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                print("  Refreshing Google token...")
                creds.refresh(Request())
            else:
                if not config.GOOGLE_CREDENTIALS_FILE.exists():
                    raise FileNotFoundError(
                    "credentials.json not found in project root. Download it from "
                    "Google Cloud Console → Credentials → OAuth 2.0 Client IDs"
                )
                   
                print("\n📅 Google Calendar authorization required.")
                print("A browser window will open — log in and approve access.\n")
                flow = InstalledAppFlow.from_client_secrets_file(
                    str(config.GOOGLE_CREDENTIALS_FILE), config.GOOGLE_SCOPES
                )
                creds = flow.run_local_server(port=8889)
                print("✅ Google Calendar authorization successful!\n")

            # Save token for future runs
            config.GOOGLE_TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
            config.GOOGLE_TOKEN_FILE.write_text(creds.to_json())

        self.creds = creds
        self.service = build("calendar", "v3", credentials=creds)

    def get_events(self, days_back=7, days_forward=0):
        """
        Fetch calendar events for a time window.

        Args:
            days_back: How many days in the past to fetch
            days_forward: How many days in the future to fetch

        Returns:
            List of parsed calendar events
        """
        if not self.service:
            self._authenticate()

        now = datetime.now(timezone.utc)
        time_min = (now - timedelta(days=days_back)).isoformat()
        time_max = (now + timedelta(days=days_forward)).isoformat()

        print(f"  Fetching events from {days_back} days ago to {days_forward} days ahead...")

        all_events = []
        page_token = None

        while True:
            result = self.service.events().list(
                calendarId="primary",
                timeMin=time_min,
                timeMax=time_max,
                singleEvents=True,        # Expand recurring events
                orderBy="startTime",
                maxResults=250,
                pageToken=page_token,
            ).execute()

            events = result.get("items", [])
            all_events.extend(events)
            page_token = result.get("nextPageToken")
            if not page_token:
                break

        print(f"  Received {len(all_events)} events from Google Calendar")
        return all_events

    def extract_and_save(self, days_back=30):
        """
        Extract calendar events and save to local JSON cache.

        Args:
            days_back: How many days of history to pull (default 30)
        """
        print("📅 Extracting Google Calendar events...")

        raw_events = self.get_events(days_back=days_back)

        # Parse into clean format
        parsed_events = []
        for event in raw_events:
            # Skip all-day events (no specific time)
            start = event.get("start", {})
            end = event.get("end", {})
            if "dateTime" not in start:
                continue

            # Count attendees (excluding self)
            attendees = event.get("attendees", [])
            other_attendees = [a for a in attendees if not a.get("self", False)]

            parsed = {
                "event_id": event.get("id", ""),
                "summary": event.get("summary", "(No title)"),
                "description": event.get("description", ""),
                "start_time": start["dateTime"],
                "end_time": end.get("dateTime", start["dateTime"]),
                "timezone": start.get("timeZone", "UTC"),
                "attendee_count": len(other_attendees),
                "total_attendees": len(attendees),
                "status": event.get("status", "confirmed"),
                "is_recurring": "recurringEventId" in event,
                "location": event.get("location", ""),
                "extracted_at": datetime.now(timezone.utc).isoformat(),
            }
            parsed_events.append(parsed)

        # Save to cache
        cache_file = config.RAW_DATA_DIR / "calendar_events.json"
        cache_file.write_text(json.dumps(parsed_events, indent=2))
        print(f"  ✅ Saved {len(parsed_events)} events (skipped all-day events).\n")

        return parsed_events

    def show_summary(self):
        """Print a summary of cached calendar data."""
        cache_file = config.RAW_DATA_DIR / "calendar_events.json"
        if not cache_file.exists():
            print("No cached data yet. Run extract_and_save() first.")
            return

        events = json.loads(cache_file.read_text())
        if not events:
            print("Cache is empty.")
            return

        print(f"\n📊 Calendar Data Summary")
        print(f"{'─' * 40}")
        print(f"Total events: {len(events)}")

        # Date range
        starts = [e["start_time"] for e in events]
        print(f"Earliest: {min(starts)}")
        print(f"Latest:   {max(starts)}")

        # Meeting vs solo
        meetings = [e for e in events if e["attendee_count"] > 0]
        solo = [e for e in events if e["attendee_count"] == 0]
        print(f"\nWith others: {len(meetings)} events")
        print(f"Solo/blocked: {len(solo)} events")

        # Recurring vs one-off
        recurring = [e for e in events if e["is_recurring"]]
        print(f"Recurring: {len(recurring)} events")

        # Most common event titles
        from collections import Counter
        title_counts = Counter(e["summary"] for e in events)
        print(f"\nTop 5 event types:")
        for title, count in title_counts.most_common(5):
            print(f"  {title}: {count}")
        print()


# ──────────────────────────────────────────────
# Run directly to test extraction
# ──────────────────────────────────────────────
if __name__ == "__main__":
    extractor = CalendarExtractor()
    extractor.extract_and_save(days_back=30)
    extractor.show_summary()
