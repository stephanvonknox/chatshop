# Test Quarantine

The default test command is deliberately hermetic and excludes only modules
that cannot currently be collected. Quarantine is not a passing result and
does not count toward critical-journey coverage.

| Module | Reason | Required release gate |
| --- | --- | --- |
| `tests/test_complete_product_edit.py` | References missing `selenium_driver` and `api_client` fixtures | Replace with staging Playwright/API fixtures before Milestone 3 |
| `tests/test_dynamic_content_rendering.py` | References missing Flask `app` fixture | Bind to disposable application fixture before Milestone 3 |
| `tests/test_product_sync.py` | Standalone diagnostic collected as pytest tests with missing `result` fixture | Convert to deterministic contract tests before Milestone 3 |

All three files remain in source control. They must not be silently counted as
passing or removed merely to improve test totals.

Default tests run with:

- a disposable SQLite database selected before application import;
- disposable upload storage;
- sandbox payment configuration;
- a non-delivering local SMTP target;
- production credentials removed; and
- non-loopback socket connections blocked.
