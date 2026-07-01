# Critical Journey Matrix

No write journey may target production. Run write journeys only with isolated
staging data, an SMTP sink, and PhonePe sandbox credentials.

| Priority | Journey | Environment | Required evidence |
| --- | --- | --- | --- |
| Critical | Landing page loads without console errors | Production read-only | Status, screenshot, console log |
| Critical | Products and categories load with correct prices | Production read-only | API contract and screenshot |
| Critical | Product detail and variant selection work | Staging | Browser trace and assertions |
| Critical | Cart add, update, remove, clear, refresh persistence | Staging | Browser trace and API contracts |
| Critical | GST, shipping, promo, and total calculations agree | Staging | Fixed calculation fixtures |
| Critical | Guest and authenticated checkout create one order | Staging | Database and response assertions |
| Critical | COD confirmation is idempotent | Staging | Duplicate-submit test |
| Critical | PhonePe success, pending, failure, and cancellation | PhonePe sandbox | Provider/local reconciliation |
| Critical | Duplicate and invalid payment callbacks are safe | Staging mocked provider | State-transition assertions |
| Critical | Login, logout, session expiry, and Google OAuth | Staging | Browser and API assertions |
| Critical | Unauthorized admin writes are rejected | Staging | Authorization matrix |
| Critical | Product, category, promo, GST, and shipping admin | Staging | CRUD round-trip assertions |
| Critical | Order and transaction administration | Staging | State and audit assertions |
| High | Carousel and blog administration | Staging | CRUD and public-page assertions |
| High | Valid image upload and malicious upload rejection | Staging | Storage and validation assertions |
| High | Email failure does not fail an order | Staging SMTP sink | Order and retry assertions |
| High | SEO API, sitemap, robots, and generated blog pages | Production read-only | Contract and markup checks |
| High | SEO publishing is atomic and scheduled | Staging | Timer and artifact assertions |
| Critical | Backup restores application data and uploads | Isolated restore host | Restore report and checksums |
| Critical | Release rollback completes within five minutes | Staging | Timestamped rollback drill |

## Advancement rule

A journey is complete only when its evidence is reproducible and stored with
the release record. Any critical failure blocks the current milestone.
