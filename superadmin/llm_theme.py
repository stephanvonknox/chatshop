"""Groq-backed palette extraction -- an optional, fallback-safe upgrade over
app_factory.extract_theme_palette's fixed color-name table. Only used when
GROQ_API_KEY is configured; every failure mode (missing key, network error,
timeout, malformed response, no valid colors) returns None so the caller
always has a working local fallback."""

import json
import os
import re

import requests

GROQ_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")
_HEX_PATTERN = re.compile(r"^#[0-9a-fA-F]{6}$")


def is_available() -> bool:
    return bool(os.environ.get("GROQ_API_KEY"))


def extract_theme_palette_llm(text: str) -> "list[str] | None":
    """Ask Groq to read a design-brief spec and return a color palette as
    hex codes. Sends the spec text to Groq's API -- only called when
    GROQ_API_KEY is configured. Returns None on ANY failure so the caller
    can fall back to the fully-local regex path in
    app_factory.extract_theme_palette without ever raising."""
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        return None
    try:
        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": GROQ_MODEL,
                "response_format": {"type": "json_object"},
                "max_tokens": 300,
                "messages": [
                    {"role": "system", "content": (
                        "Extract a color palette from this design brief. Reply with JSON only: "
                        '{"colors": ["#rrggbb", ...]}. 3-6 colors, most dominant first. '
                        'If no colors are described, reply {"colors": []}.'
                    )},
                    {"role": "user", "content": text[:8000]},
                ],
            },
            timeout=8,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        colors = json.loads(content).get("colors", [])
        valid = [c for c in colors if isinstance(c, str) and _HEX_PATTERN.match(c)]
        return valid or None
    except Exception:
        return None
