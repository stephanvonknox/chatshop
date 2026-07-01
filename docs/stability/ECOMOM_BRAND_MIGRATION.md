# Ecomom Brand Migration Control Record

## Canonical decision

Ecomom is the sole canonical brand. Alpine Gold is a retired legacy brand and
must not appear in customer-visible content, metadata, generated pages, email,
payment descriptions, or operational display names.

Compatibility identifiers may remain temporarily only when removing them would
invalidate a browser session, cart, cached page, external client, database
connection, or rollback path. Every exception is recorded in
`config/brand-legacy-allowlist.txt` with its removal gate.

## Replacement policy

| Category | Initial treatment | Removal gate |
| --- | --- | --- |
| Visible “Alpine Gold” text | Replace with Ecomom before staging | Brand and screenshot regression pass |
| `/static/js/alpine-api.js` | Compatibility loader for versioned `ecomom-api.js` | Legacy requests negligible for 30 days |
| Alpine browser-storage keys | Read legacy, validate, write Ecomom | Legacy migration events negligible for 30 days |
| JavaScript globals/classes | Ecomom canonical plus legacy alias | No legacy consumers observed for 30 days |
| CSS Alpine selectors | Ecomom selector plus legacy alias | No tracked page uses legacy selector |
| Python client class | Ecomom class plus legacy alias | No internal/external legacy imports observed |
| `alpine-honey-backend.service` | Parallel rollback service | Ecomom service stable for 30 days |
| Existing database path | Keep through brand cutover | Separate backup/restore maintenance gate |
| Existing URLs and slugs | Preserve unless they expose the retired brand | Redirect and SEO-equivalence gate |
| Geographic “alpine” copy | Preserve when factually intentional | Editorial review only |

## Current production drift

The live backend matches historical commit `7fd2de7` and contains legacy brand
display text and fallback names. The current Git source is the migration
candidate; production is the rollback reference. No live file may be copied
over Git merely to erase this evidence.

The live API shim has legacy branding/log text and no exact Git-history match.
Its behavior must be captured before it is replaced by a compatibility loader.

## Gate evidence

Milestone 0 is complete when:

- production artifacts and topology are hashed and recorded;
- Ecomom is canonical;
- all legacy references are classified;
- compatibility exceptions have explicit expiry gates; and
- production remains unchanged.

Milestone 1 is complete when the brand audit rejects a deliberately introduced
legacy reference, accepts only documented compatibility/geographic exceptions,
and passes against the candidate source and generated SEO output.

## Execution log

### 2026-07-01 — Milestone 0 canonical decision

- Ecomom was declared canonical.
- Live Alpine Gold artifacts remain unchanged as rollback evidence.
- Runtime identifiers were classified into compatibility, operational,
  customer-visible, and legitimate geographic/product categories.

### 2026-07-01 — Milestone 1 brand guard

- The first audit failed on the customer-visible `@AlpineGoldHoney` handle.
- The candidate source was corrected to `@EcomomHoney`; production was not
  deployed or modified.
- The second audit passed.
- Python compilation and repository whitespace validation passed.
- Remaining exact legacy-brand symbols are explicit compatibility aliases or
  stable product/content slugs in `config/brand-legacy-allowlist.txt`.

Milestone 2 is blocked until an isolated staging runtime and hermetic browser/API
test boundary exist. Introducing storage-key or script-loader compatibility on
the production host without those controls would violate the no-collateral-
damage rule.

### 2026-07-01 — Milestone 2 candidate boundary

- Added a fail-closed guard for testing/staging database, upload, SMTP, and
  PhonePe configuration.
- Bound default tests to disposable SQLite/upload paths before application
  import and blocked all non-loopback socket connections.
- Restricted default discovery to the safe test tree and documented three
  incomplete legacy modules rather than counting them as passing.
- Established `ecomom-api.js` as the candidate implementation and retained
  `alpine-api.js` as a synchronous compatibility loader for cached HTML.
- Added canonical Ecomom browser-storage keys with legacy migration,
  canonical-first reads, temporary dual writes, and dual-generation cleanup.
- Added canonical JavaScript and Python API names with temporary legacy aliases.
- Verified 93 hermetic Python tests, 8 runtime-safety tests, 6 JavaScript
  compatibility tests, five consecutive compatibility runs, syntax checks,
  whitespace checks, and the brand audit.

Milestone 2 is not approved for production. Remaining gates require a separate
staging host, sanitized data, SMTP sink, PhonePe sandbox credentials, Google
OAuth staging credentials, browser journey tests, failure injection, and a
demonstrated rollback. No live file or service was changed.
