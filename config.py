import os
from pathlib import Path
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Project paths
PROJECT_ROOT = Path(__file__).parent
DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)

# Spotify config
SPOTIFY_CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID")
SPOTIFY_CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET")
SPOTIFY_REDIRECT_URI = os.getenv("SPOTIFY_REDIRECT_URI", "http://127.0.0.1:8888/callback")
SPOTIFY_SCOPES = "user-read-recently-played"
SPOTIFY_TOKEN_FILE = DATA_DIR / "spotify_token.json"

# Google Calendar config
GOOGLE_CREDENTIALS_FILE = PROJECT_ROOT / "credentials.json"
GOOGLE_TOKEN_FILE = DATA_DIR / "google_token.json"
GOOGLE_SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]

# Timezone used for hours, days and dates (timestamps are stored in UTC)
LOCAL_TZ = ZoneInfo(os.getenv("LOCAL_TIMEZONE", "America/Los_Angeles"))

# Database config
DB_TYPE = os.getenv("DB_TYPE", "sqlite")
SQLITE_DB_PATH = DATA_DIR / "focusflow.db"

# Data storage (raw JSON cache)
RAW_DATA_DIR = DATA_DIR / "raw"
RAW_DATA_DIR.mkdir(exist_ok=True)
