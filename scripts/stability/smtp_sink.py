#!/usr/bin/env python3
"""Loopback-only SMTP capture service for isolated staging."""

from __future__ import annotations

import argparse
import asyncore
import email
import json
import smtpd
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


class CaptureServer(smtpd.SMTPServer):
    def __init__(self, address: tuple[str, int], output: Path):
        super().__init__(address, None, decode_data=False)
        self.output = output

    def process_message(self, peer, mailfrom, rcpttos, data, **kwargs):
        message = email.message_from_bytes(data)
        capture_id = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{uuid4().hex}"
        message_path = self.output / f"{capture_id}.eml"
        metadata_path = self.output / f"{capture_id}.json"
        message_path.write_bytes(data)
        metadata_path.write_text(
            json.dumps(
                {
                    "captured_utc": datetime.now(timezone.utc).isoformat(),
                    "mail_from": mailfrom,
                    "recipients": rcpttos,
                    "subject": message.get("Subject", ""),
                    "peer": peer[0] if peer else None,
                },
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        return None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=1025)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    if args.host not in {"127.0.0.1", "::1", "localhost"}:
        raise SystemExit("REFUSED: SMTP sink must bind to loopback")
    args.output.mkdir(parents=True, exist_ok=True)
    CaptureServer((args.host, args.port), args.output)
    print(f"SMTP capture listening on {args.host}:{args.port}", flush=True)
    asyncore.loop()


if __name__ == "__main__":
    main()
