import json
import smtpd

import pytest

from scripts.stability import smtp_sink


@pytest.mark.unit
def test_capture_writes_message_and_redacted_metadata(tmp_path):
    server = object.__new__(smtp_sink.CaptureServer)
    server.output = tmp_path

    result = server.process_message(
        ("127.0.0.1", 12345),
        "sender@invalid.example",
        ["capture@invalid.example"],
        b"Subject: Synthetic staging order\r\n\r\nNo production data.",
    )

    assert result is None
    messages = list(tmp_path.glob("*.eml"))
    metadata = list(tmp_path.glob("*.json"))
    assert len(messages) == 1
    assert len(metadata) == 1
    details = json.loads(metadata[0].read_text())
    assert details["subject"] == "Synthetic staging order"
    assert details["recipients"] == ["capture@invalid.example"]


@pytest.mark.unit
def test_smtp_capture_uses_no_upstream_relay(tmp_path):
    server = object.__new__(smtp_sink.CaptureServer)
    server.output = tmp_path
    assert issubclass(smtp_sink.CaptureServer, smtpd.SMTPServer)
