# FocusFlow

Cross-platform data pipeline integrating Spotify listening data with Google Calendar events to analyze music consumption patterns across productivity contexts.

## Setup

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure environment variables
Copy `.env.example` to `.env` and fill in your credentials:
```bash
cp .env.example .env
```

### 3. Spotify Setup
- Go to https://developer.spotify.com/dashboard
- Create an app, select "Web API"
- Set redirect URI to `http://127.0.0.1:8888/callback`
- Copy Client ID and Client Secret to `.env`

### 4. Google Calendar Setup
- Go to https://console.cloud.google.com
- Enable Google Calendar API
- Create OAuth 2.0 credentials (Desktop app)
- Download `credentials.json` to project root
- Add your Gmail as a test user in OAuth consent screen

### 5. Run the extractors
```bash
# First run: will open browser for Spotify auth
python extractors/spotify_extractor.py

# First run: will open browser for Google auth
python extractors/calendar_extractor.py
```

### 6. Run the full pipeline
```bash
python pipeline.py
```

### 7. Launch the dashboard
```bash
streamlit run dashboard/app.py
```
