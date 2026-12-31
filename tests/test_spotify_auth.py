import json
import time

import pytest

import config
from extractors import spotify_extractor
from extractors.spotify_extractor import SpotifyExtractor


class FakeResponse:
    def __init__(self, status_code, data=None):
        self.status_code = status_code
        self.data = data or {}
        self.text = ""
        self.headers = {}

    def json(self):
        return self.data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


@pytest.fixture
def spotify(tmp_path, monkeypatch):
    """A Spotify client with a saved token that looks valid but that Spotify rejects."""
    token_file = tmp_path / "spotify_token.json"
    token_file.write_text(json.dumps({
        "access_token": "STALE",
        "refresh_token": "refresh-me",
        "expires_at": time.time() + 3600,
    }))
    monkeypatch.setattr(config, "SPOTIFY_TOKEN_FILE", token_file)
    return SpotifyExtractor()


@pytest.fixture
def sent_tokens(monkeypatch):
    """Fake Spotify's API: accept only the FRESH token, and record every token sent."""
    sent = []

    def fake_get(url, headers, **kwargs):
        sent.append(headers["Authorization"])
        if headers["Authorization"] == "Bearer FRESH":
            return FakeResponse(200, {"items": []})
        return FakeResponse(401)

    monkeypatch.setattr(spotify_extractor.requests, "get", fake_get)
    return sent


def test_401_refreshes_token_and_retries(spotify, sent_tokens, monkeypatch):
    new_token = FakeResponse(200, {"access_token": "FRESH", "expires_in": 3600})
    monkeypatch.setattr(spotify_extractor.requests, "post", lambda *args, **kwargs: new_token)

    assert spotify._api_get("/test") == {"items": []}
    assert sent_tokens == ["Bearer STALE", "Bearer FRESH"]


def test_401_stops_with_clear_error_when_refresh_fails(spotify, sent_tokens, monkeypatch):
    monkeypatch.setattr(spotify_extractor.requests, "post", lambda *args, **kwargs: FakeResponse(400))

    with pytest.raises(Exception, match="could not be refreshed"):
        spotify._api_get("/test")
    assert sent_tokens == ["Bearer STALE"]