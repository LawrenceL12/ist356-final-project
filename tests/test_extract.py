"""test_extract.py — network failure modes, without touching the network."""

from __future__ import annotations

import json

import pytest
import requests

from aircast import extract
from aircast.errors import ExtractionError


class _FakeResponse:
    def __init__(self, payload=None, error=None):
        self.payload = payload
        self.error = error

    def raise_for_status(self):
        if self.error:
            raise self.error

    def json(self):
        return self.payload


class _FakeSession:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params, timeout))
        return self.response


def test_offline_mode_refuses_a_missing_cache(tmp_path):
    with pytest.raises(ExtractionError, match="Offline mode"):
        extract.fetch_json(
            "https://example.test/api", {}, tmp_path / "missing.json", offline=True
        )


def test_cached_response_is_replayed_without_a_request(tmp_path, monkeypatch):
    cache = tmp_path / "cached.json"
    cache.write_text(json.dumps({"ok": True}), encoding="utf-8")
    fake = _FakeSession(_FakeResponse({"should_not_be_used": True}))
    monkeypatch.setattr(extract, "session", lambda: fake)

    payload, origin = extract.fetch_json("https://example.test/api", {}, cache, offline=True)
    assert payload == {"ok": True}
    assert origin == "cache"
    assert fake.calls == []  # zero network requests


def test_http_error_is_raised_at_the_call_site(tmp_path, monkeypatch):
    fake = _FakeSession(_FakeResponse(error=requests.HTTPError("503 unavailable")))
    monkeypatch.setattr(extract, "session", lambda: fake)
    monkeypatch.setattr(extract, "get_optional_api_key", lambda: "")

    with pytest.raises(ExtractionError, match="failed"):
        extract.fetch_json(
            "https://example.test/api", {"q": "1"}, tmp_path / "new.json", offline=False
        )


def test_error_payload_is_not_mistaken_for_data(tmp_path, monkeypatch):
    fake = _FakeSession(_FakeResponse({"error": True, "reason": "bad coordinates"}))
    monkeypatch.setattr(extract, "session", lambda: fake)
    monkeypatch.setattr(extract, "get_optional_api_key", lambda: "")

    with pytest.raises(ExtractionError, match="bad coordinates"):
        extract.fetch_json(
            "https://example.test/api", {}, tmp_path / "new.json", offline=False
        )


def test_successful_response_is_written_to_cache(tmp_path, monkeypatch):
    fake = _FakeSession(_FakeResponse({"daily": {"time": ["2025-06-01"]}}))
    monkeypatch.setattr(extract, "session", lambda: fake)
    monkeypatch.setattr(extract, "get_optional_api_key", lambda: "")
    cache = tmp_path / "fresh.json"

    payload, origin = extract.fetch_json("https://example.test/api", {}, cache)
    assert origin == "live"
    assert payload["daily"]["time"] == ["2025-06-01"]
    assert json.loads(cache.read_text(encoding="utf-8")) == payload
    assert not cache.with_suffix(cache.suffix + ".tmp").exists()  # atomic write
