import json
from pathlib import Path
from unittest.mock import patch, MagicMock

import requests

from superadmin import llm_theme
from superadmin.app_factory import extract_theme_palette, extract_theme_palette_smart

FIXTURE_PATH = Path(__file__).with_name("fixtures") / "ukiyo-e.md"


def _mock_response(payload: dict, status_code: int = 200):
    resp = MagicMock()
    resp.status_code = status_code
    resp.raise_for_status = MagicMock()
    if status_code >= 400:
        resp.raise_for_status.side_effect = requests.exceptions.HTTPError(f"{status_code}")
    resp.json.return_value = payload
    return resp


def _groq_payload(content: str) -> dict:
    return {"choices": [{"message": {"content": content}}]}


def test_is_available_reflects_env(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert llm_theme.is_available() is False
    monkeypatch.setenv("GROQ_API_KEY", "fake-key-for-test")
    assert llm_theme.is_available() is True


def test_extract_theme_palette_llm_returns_valid_hex_colors(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "fake-key-for-test")
    payload = _groq_payload(json.dumps({"colors": ["#a4132f", "#f7f1e1", "not-a-color"]}))
    with patch("superadmin.llm_theme.requests.post", return_value=_mock_response(payload)):
        result = llm_theme.extract_theme_palette_llm("some design brief")
    assert result == ["#a4132f", "#f7f1e1"]


def test_extract_theme_palette_llm_returns_none_without_api_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert llm_theme.extract_theme_palette_llm("some design brief") is None


def test_extract_theme_palette_llm_returns_none_on_http_error(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "fake-key-for-test")
    with patch("superadmin.llm_theme.requests.post", return_value=_mock_response({}, status_code=500)):
        assert llm_theme.extract_theme_palette_llm("some design brief") is None


def test_extract_theme_palette_llm_returns_none_on_timeout(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "fake-key-for-test")
    with patch("superadmin.llm_theme.requests.post", side_effect=requests.exceptions.Timeout()):
        assert llm_theme.extract_theme_palette_llm("some design brief") is None


def test_extract_theme_palette_llm_returns_none_on_malformed_json(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "fake-key-for-test")
    payload = _groq_payload("this is not json")
    with patch("superadmin.llm_theme.requests.post", return_value=_mock_response(payload)):
        assert llm_theme.extract_theme_palette_llm("some design brief") is None


def test_extract_theme_palette_llm_returns_none_when_no_valid_colors(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "fake-key-for-test")
    payload = _groq_payload(json.dumps({"colors": ["not-a-color", 123, None]}))
    with patch("superadmin.llm_theme.requests.post", return_value=_mock_response(payload)):
        assert llm_theme.extract_theme_palette_llm("some design brief") is None


def test_extract_theme_palette_smart_falls_back_to_regex_when_llm_unavailable(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    text = FIXTURE_PATH.read_text(encoding="utf-8")
    assert extract_theme_palette_smart(text) == extract_theme_palette(text)


def test_extract_theme_palette_smart_prefers_llm_result_when_available(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "fake-key-for-test")
    payload = _groq_payload(json.dumps({"colors": ["#123456"]}))
    with patch("superadmin.llm_theme.requests.post", return_value=_mock_response(payload)):
        result = extract_theme_palette_smart("a brief with the color rust in it")
    assert result == ["#123456"]


def test_extract_theme_palette_smart_falls_back_to_regex_on_llm_failure(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "fake-key-for-test")
    with patch("superadmin.llm_theme.requests.post", side_effect=requests.exceptions.Timeout()):
        text = FIXTURE_PATH.read_text(encoding="utf-8")
        result = extract_theme_palette_smart(text)
    assert result == extract_theme_palette(text)
