import json

import pytest

import config
import pipeline


@pytest.fixture
def project(tmp_path, monkeypatch):
    """Point every file the pipeline uses at a temporary folder with no credentials.json."""
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "RAW_DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "SQLITE_DB_PATH", tmp_path / "focusflow.db")
    monkeypatch.setattr(config, "GOOGLE_TOKEN_FILE", tmp_path / "google_token.json")
    monkeypatch.setattr(config, "GOOGLE_CREDENTIALS_FILE", tmp_path / "credentials.json")
    # Spotify is not what this test is about, so skip its extraction
    monkeypatch.setattr(pipeline.SpotifyExtractor, "extract_and_save", lambda self: [])
    return tmp_path


def test_missing_google_credentials_falls_back_to_saved_data(project, capsys):
    plays = [{"played_at": "2026-04-20T17:30:00Z", "track_id": "t1", "duration_ms": 180000}]
    events = [{
        "summary": "Deep work",
        "start_time": "2026-04-20T10:00:00-07:00",
        "end_time": "2026-04-20T11:00:00-07:00",
    }]
    (project / "spotify_plays.json").write_text(json.dumps(plays))
    (project / "calendar_events.json").write_text(json.dumps(events))

    df = pipeline.run_pipeline()

    assert df["context_type"].tolist() == ["focus"]
    assert (project / "focusflow.db").exists()
    assert "credentials.json not found" in capsys.readouterr().out