# FocusFlow
[![Tests](https://github.com/kelly-su/FocusFlow/actions/workflows/tests.yml/badge.svg)](https://github.com/kelly-su/FocusFlow/actions/workflows/tests.yml)

**A cross-platform data pipeline that unifies Spotify listening data with Google Calendar events to reveal how music consumption patterns shift across daily productivity contexts.**

Built as a personal data engineering project to demonstrate end-to-end pipeline architecture: API integration, schema normalization, timestamp-based data unification, and interactive dashboard visualization.

---

## Why This Project

Most music analytics tools show you *what* you listen to. FocusFlow answers a different question: **how does your music change based on what you're doing?**

By unifying two APIs with fundamentally different data models — Spotify's point-in-time play events and Google Calendar's time-range event blocks — FocusFlow maps every song you listen to against your daily schedule and surfaces patterns like:

- Do you gravitate toward specific genres during focused work vs. free time?
- Does your listening behavior shift on meeting-heavy days vs. unstructured days?
- What does your "productivity soundtrack" actually look like compared to your leisure listening?



---

## Architecture

```
┌─────────────────────┐     ┌─────────────────────────┐
│  Spotify Web API    │     │  Google Calendar API    │
│  (OAuth 2.0)        │     │  (OAuth 2.0)            │
└──────────┬──────────┘     └────────────┬────────────┘
           │                             │
           ▼                             ▼
┌─────────────────────┐     ┌─────────────────────────┐
│  Spotify Extractor  │     │  Calendar Extractor     │
│  • Recently played  │     │  • Event retrieval      │
│  • Artist genres    │     │  • Pagination           │
│  • Deduplication    │     │  • Recurring expansion  │
└──────────┬──────────┘     └────────────┬────────────┘
           │                             │
           ▼                             ▼
┌─────────────────────────────────────────────────────┐
│                   Transform Layer                   │
│  • Context Classifier (regex rules)                 │
│  • Genre Mapper (manual + API fallback)             │
│  • Overlap Engine (timestamp intersection)          │
└──────────────────────────┬──────────────────────────┘
                           │
                           ▼
                  ┌─────────────────┐
                  │  SQLite / CSV   │
                  │  Unified Data   │
                  └────────┬────────┘
                           │
                           ▼
                  ┌─────────────────┐
                  │    Streamlit    │
                  │    Dashboard    │
                  └─────────────────┘
```

---

## Dashboard

The interactive dashboard has four views:

**Daily Timeline** — Visual timeline showing calendar events as color-coded blocks with Spotify plays overlaid as dots. Hover for track details, genre, and timestamp.

**Context & Genre** — Auto-generated key insights, genre distribution charts, and a stacked bar showing how genre preferences shift across contexts (focus, community, transit, class, personal).

**Weekly Patterns** — Listening heatmap (day × hour), plays-by-day bar chart, genre-by-time-of-day breakdown, and a daily trend line.

**Top Stats & Explorer** — Top artists and genres, artist-genre-context mapping table, searchable data explorer with CSV export.

---

## Key Technical Challenges

**Timestamp Intersection Across Data Models:**

Spotify returns discrete point-in-time events ("played at 2:32 PM"). Google Calendar returns time ranges ("meeting from 2:00–3:00 PM"). The overlap engine computes whether each track's play window intersects with any calendar event's time range, handling timezone normalization across both APIs.

**Context Classification from Unstructured Text:**

Calendar event titles are freeform. The pipeline uses a rule-based classifier with regex patterns and heuristics to categorize events into context types (meeting, focus, personal, transit, class, community), with attendee count as a fallback signal.

**Genre Resolution From Limited Data:**

Spotify's genre data is limited, so FocusFlow checks a small hand-written artist-to-genre map first, then genres from Spotify's artist endpoint. Artists found in neither are labeled "Other".

**Incremental Data Collection:**

Spotify only returns the last 50 plays. Each run adds new plays to a local history and skips duplicates.

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Language | Python 3.11+ |
| APIs | Spotify Web API, Google Calendar API (OAuth 2.0) |
| Data Processing | pandas |
| Database | SQLite |
| Dashboard | Streamlit, Plotly |
| Orchestration | CLI pipeline with modular extractors |

---

## Setup & Usage

### Prerequisites
- Python 3.11+
- A Spotify account and [Spotify Developer App](https://developer.spotify.com/dashboard)
- A Google account with [Calendar API enabled](https://console.cloud.google.com)

### 1. Clone and install

```bash
git clone https://github.com/kelly-su/FocusFlow.git
cd FocusFlow
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure credentials

```bash
cp .env.example .env
```

Edit `.env` with your Spotify Client ID and Secret.

**Spotify:** Create an app at developer.spotify.com/dashboard, select "Web API", set redirect URI to `http://127.0.0.1:8888/callback`.

**Google Calendar:** Enable the Calendar API in Google Cloud Console, create OAuth 2.0 credentials (Desktop app type), download `credentials.json` to the project root. Add your Gmail as a test user under OAuth consent screen.

### 3. Run the pipeline

```bash
python pipeline.py
```

First run will open your browser for Spotify and Google authentication. Subsequent runs pull new data and update the database.

### 4. Launch the dashboard

```bash
streamlit run dashboard/app.py
```

### 5. Collect data over time

Run `python pipeline.py` 2–3 times daily to accumulate listening history. The more data you collect, the richer the insights become.

## Known Limitations

- Calendar history covers only the last 30 days by default, so older plays can lose their context on a re-run. Use `--days` to extend it.
- When a song overlaps two events, the earlier event wins, even if the overlap is shorter.
- The event classifier uses keyword rules, and its accuracy has not been measured yet.

---

## Contact

**Kelly Su**<br>
University of Southern California — Viterbi School of Engineering<br>
MS Computer Science, expected December 2028

[GitHub](https://github.com/kelly-su) · [LinkedIn](https://linkedin.com/in/kellylsu) · klsu@usc.edu
