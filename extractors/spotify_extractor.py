"""
Spotify Extractor for FocusFlow
Handles OAuth 2.0 authorization and pulls recently played tracks.

Note: Audio Features endpoint is deprecated for new apps (Nov 2024).
We extract track metadata (name, artist, duration, album) instead.
The pipeline still works great — we analyze listening *patterns* 
(timing, frequency, duration) rather than audio characteristics.
"""

import json
import time
import hashlib
import secrets
import webbrowser
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime, timezone
from pathlib import Path

import requests

# Add parent dir to path so we can import config
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
import config


class SpotifyAuth:
    """Handles Spotify OAuth 2.0 Authorization Code flow."""

    AUTH_URL = "https://accounts.spotify.com/authorize"
    TOKEN_URL = "https://accounts.spotify.com/api/token"

    def __init__(self):
        self.client_id = config.SPOTIFY_CLIENT_ID
        self.client_secret = config.SPOTIFY_CLIENT_SECRET
        self.redirect_uri = config.SPOTIFY_REDIRECT_URI
        self.token_file = config.SPOTIFY_TOKEN_FILE
        self.access_token = None
        self.refresh_token = None
        self.expires_at = 0

    def get_access_token(self):
        """Get a valid access token, refreshing or re-authing as needed."""
        # Try loading saved token
        if self._load_token():
            # Check if token is still valid (with 60s buffer)
            if time.time() < self.expires_at - 60:
                return self.access_token
            # Try refreshing
            if self.refresh_token and self._refresh_access_token():
                return self.access_token

        # Need fresh authorization
        print("\n🎵 Spotify authorization required.")
        print("A browser window will open — log in and approve access.\n")
        self._authorize()
        return self.access_token

    def _authorize(self):
        """Run the full OAuth authorization code flow."""
        # Generate state for CSRF protection
        state = secrets.token_urlsafe(16)

        # Build authorization URL
        params = {
            "client_id": self.client_id,
            "response_type": "code",
            "redirect_uri": self.redirect_uri,
            "scope": config.SPOTIFY_SCOPES,
            "state": state,
            "show_dialog": "true",
        }
        auth_url = f"{self.AUTH_URL}?{urllib.parse.urlencode(params)}"

        # Set up local server to catch the callback
        auth_code = [None]
        received_state = [None]

        class CallbackHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                auth_code[0] = query.get("code", [None])[0]
                received_state[0] = query.get("state", [None])[0]
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(b"""
                    <html><body style="font-family: Arial; text-align: center; padding-top: 100px;">
                    <h1>&#10004; FocusFlow authorized!</h1>
                    <p>You can close this tab and return to the terminal.</p>
                    </body></html>
                """)

            def log_message(self, format, *args):
                pass  # Suppress server logs

        # Parse port from redirect URI
        parsed = urllib.parse.urlparse(self.redirect_uri)
        port = parsed.port or 8888

        server = HTTPServer(("127.0.0.1", port), CallbackHandler)
        webbrowser.open(auth_url)
        print(f"Waiting for authorization callback on port {port}...")
        server.handle_request()  # Handle one request then continue
        server.server_close()

        # Verify state
        if received_state[0] != state:
            raise Exception("State mismatch — possible CSRF attack. Aborting.")

        if not auth_code[0]:
            raise Exception("No authorization code received. Did you approve access?")

        # Exchange code for tokens
        self._exchange_code(auth_code[0])
        print("✅ Spotify authorization successful!\n")

    def _exchange_code(self, code):
        """Exchange authorization code for access + refresh tokens."""
        response = requests.post(
            self.TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": self.redirect_uri,
                "client_id": self.client_id,
                "client_secret": self.client_secret,
            },
        )
        response.raise_for_status()
        data = response.json()

        self.access_token = data["access_token"]
        self.refresh_token = data.get("refresh_token")
        self.expires_at = time.time() + data["expires_in"]
        self._save_token()

    def _refresh_access_token(self):
        """Use refresh token to get a new access token."""
        try:
            response = requests.post(
                self.TOKEN_URL,
                data={
                    "grant_type": "refresh_token",
                    "refresh_token": self.refresh_token,
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                },
            )
            response.raise_for_status()
            data = response.json()

            self.access_token = data["access_token"]
            if "refresh_token" in data:
                self.refresh_token = data["refresh_token"]
            self.expires_at = time.time() + data["expires_in"]
            self._save_token()
            return True
        except Exception as e:
            print(f"Token refresh failed: {e}")
            return False

    def _save_token(self):
        """Save tokens to disk for reuse across runs."""
        data = {
            "access_token": self.access_token,
            "refresh_token": self.refresh_token,
            "expires_at": self.expires_at,
        }
        self.token_file.parent.mkdir(parents=True, exist_ok=True)
        self.token_file.write_text(json.dumps(data, indent=2))

    def _load_token(self):
        """Load saved tokens from disk."""
        if not self.token_file.exists():
            return False
        try:
            data = json.loads(self.token_file.read_text())
            self.access_token = data["access_token"]
            self.refresh_token = data.get("refresh_token")
            self.expires_at = data.get("expires_at", 0)
            return True
        except (json.JSONDecodeError, KeyError):
            return False


class SpotifyExtractor:
    """Extracts recently played tracks from Spotify Web API."""

    BASE_URL = "https://api.spotify.com/v1"

    def __init__(self):
        self.auth = SpotifyAuth()

    def _headers(self):
        token = self.auth.get_access_token()
        return {"Authorization": f"Bearer {token}"}

    def _api_get(self, endpoint, params=None, retries=3):
        """Make a GET request to the Spotify API with retry logic."""
        url = f"{self.BASE_URL}{endpoint}"
        for attempt in range(retries):
            response = requests.get(url, headers=self._headers(), params=params)

            if response.status_code == 200:
                return response.json()
            elif response.status_code == 429:
                # Rate limited — wait and retry
                retry_after = int(response.headers.get("Retry-After", 5))
                print(f"  Rate limited. Waiting {retry_after}s...")
                time.sleep(retry_after)
            elif response.status_code == 401:
                # Token rejected: get a new one, then let the loop retry
                if not self.auth._refresh_access_token():
                    raise Exception(
                        "Spotify rejected the saved token and it could not be refreshed. "
                        "Delete data/spotify_token.json and run again to sign in."
                    )
            else:
                print(f"  API error {response.status_code}: {response.text[:200]}")
                if attempt < retries - 1:
                    time.sleep(2 ** attempt)  # Exponential backoff

        raise Exception(f"Failed after {retries} attempts: {endpoint}")

    def get_recently_played(self, limit=50, after=None, before=None):
        """
        Fetch recently played tracks.

        Args:
            limit: Max tracks to return (max 50 per Spotify API)
            after: Unix timestamp (ms) — return tracks played after this time
            before: Unix timestamp (ms) — return tracks played before this time

        Returns:
            List of play history objects with track metadata
        """
        params = {"limit": min(limit, 50)}
        if after:
            params["after"] = after
        if before:
            params["before"] = before

        data = self._api_get("/me/player/recently-played", params=params)
        return data.get("items", [])

    def extract_and_save(self):
        """
        Extract recently played tracks and save to local JSON cache.
        Uses cursor-based deduplication to avoid storing duplicate plays.
        """
        print("🎵 Extracting Spotify recently played tracks...")

        # Load existing data to find the most recent timestamp
        cache_file = config.RAW_DATA_DIR / "spotify_plays.json"
        existing_plays = []
        latest_timestamp = None

        if cache_file.exists():
            existing_plays = json.loads(cache_file.read_text())
            if existing_plays:
                # Find the most recent play timestamp
                latest_timestamp = max(p["played_at"] for p in existing_plays)
                # Convert to unix ms for the 'after' parameter
                dt = datetime.fromisoformat(latest_timestamp.replace("Z", "+00:00"))
                after_ms = int(dt.timestamp() * 1000)
                print(f"  Found {len(existing_plays)} cached plays. Fetching new ones after {latest_timestamp}...")
            else:
                after_ms = None
        else:
            after_ms = None

        # Fetch from API
        raw_items = self.get_recently_played(limit=50, after=after_ms)
        print(f"  Received {len(raw_items)} tracks from Spotify API")

        # Parse into clean format
        new_plays = []
        for item in raw_items:
            track = item.get("track", {})
            artists = track.get("artists", [])

            play = {
                "played_at": item["played_at"],
                "track_id": track.get("id", ""),
                "track_name": track.get("name", "Unknown"),
                "artist_id": artists[0]["id"] if artists else "",
                "artist_name": artists[0]["name"] if artists else "Unknown",
                "all_artists": ", ".join(a["name"] for a in artists),
                "album_name": track.get("album", {}).get("name", "Unknown"),
                "duration_ms": track.get("duration_ms", 0),
                "track_uri": track.get("uri", ""),
                "extracted_at": datetime.now(timezone.utc).isoformat(),
            }
            new_plays.append(play)

        # Deduplicate: use (played_at, track_id) as unique key
        existing_keys = {(p["played_at"], p["track_id"]) for p in existing_plays}
        unique_new = [p for p in new_plays if (p["played_at"], p["track_id"]) not in existing_keys]

        if unique_new:
            all_plays = existing_plays + unique_new
            # Sort by played_at descending (most recent first)
            all_plays.sort(key=lambda x: x["played_at"], reverse=True)
            cache_file.write_text(json.dumps(all_plays, indent=2))
            print(f"  ✅ Added {len(unique_new)} new plays. Total: {len(all_plays)} plays cached.")

            # Fetch genres for new artists
            self._fetch_artist_genres(all_plays)
            print()
        else:
            print(f"  No new plays found. Total: {len(existing_plays)} plays cached.\n")

        return unique_new

    def _fetch_artist_genres(self, all_plays):
        """Fetch and cache genre info for all artists in the play history."""
        genre_cache_file = config.RAW_DATA_DIR / "artist_genres.json"
        genre_cache = {}
        if genre_cache_file.exists():
            genre_cache = json.loads(genre_cache_file.read_text())

        # Find artist IDs we haven't fetched yet
        all_artist_ids = {p.get("artist_id", "") for p in all_plays if p.get("artist_id")}
        new_ids = [aid for aid in all_artist_ids if aid and aid not in genre_cache]

        if not new_ids:
            return

        print(f"  Fetching genres for {len(new_ids)} new artists...")

        # Spotify allows up to 50 artist IDs per request
        for i in range(0, len(new_ids), 50):
            batch = new_ids[i:i+50]
            ids_param = ",".join(batch)
            try:
                data = self._api_get(f"/artists", params={"ids": ids_param})
                for artist in data.get("artists", []):
                    if artist:
                        genre_cache[artist["id"]] = {
                            "name": artist.get("name", "Unknown"),
                            "genres": artist.get("genres", []),
                            "popularity": artist.get("popularity", 0),
                        }
            except Exception as e:
                print(f"  ⚠️  Genre fetch failed for batch: {e}")
                continue

        genre_cache_file.write_text(json.dumps(genre_cache, indent=2))
        print(f"  ✅ Genre data cached for {len(genre_cache)} artists.")

    def show_summary(self):
        """Print a summary of cached data."""
        cache_file = config.RAW_DATA_DIR / "spotify_plays.json"
        if not cache_file.exists():
            print("No cached data yet. Run extract_and_save() first.")
            return

        plays = json.loads(cache_file.read_text())
        if not plays:
            print("Cache is empty.")
            return

        print(f"\n📊 Spotify Data Summary")
        print(f"{'─' * 40}")
        print(f"Total plays cached: {len(plays)}")

        # Date range
        dates = [p["played_at"] for p in plays]
        print(f"Earliest: {min(dates)}")
        print(f"Latest:   {max(dates)}")

        # Top artists
        from collections import Counter
        artist_counts = Counter(p["artist_name"] for p in plays)
        print(f"\nTop 5 artists:")
        for artist, count in artist_counts.most_common(5):
            print(f"  {artist}: {count} plays")

        # Top tracks
        track_counts = Counter(p["track_name"] for p in plays)
        print(f"\nTop 5 tracks:")
        for track, count in track_counts.most_common(5):
            print(f"  {track}: {count} plays")
        print()


# ──────────────────────────────────────────────
# Run directly to test extraction
# ──────────────────────────────────────────────
if __name__ == "__main__":
    # Quick validation
    if not config.SPOTIFY_CLIENT_ID or config.SPOTIFY_CLIENT_ID == "your_client_id_here":
        print("❌ Error: Set your SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET in .env")
        print("   Copy .env.example to .env and fill in your Spotify app credentials.")
        sys.exit(1)

    extractor = SpotifyExtractor()
    extractor.extract_and_save()
    extractor.show_summary()
