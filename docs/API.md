# Ecomom Honey Backend — API Reference

Full inventory of every live route registered by `backend/app.py`, generated from
`flask routes` cross-referenced against each feature's `adapters/http.py`. This is
the authoritative source — if it drifts from `flask routes`, trust the code and
fix this file.

**Base URL**: whatever host serves `backend/app.py` (default `http://localhost:5000`,
see `backend/run.py`). All API routes are prefixed `/api/`. Everything else
(`/`, `*.html`, `/static/...`) serves the legacy `frontend/` static site — see
[Static/page routes](#staticpage-routes) at the bottom.

**Auth**: two guards, both accepting a session cookie *or* an `Authorization: Bearer
<token>` header (`backend/security/auth_guard.py`):
- `login_required` — any active, logged-in user.
- `admin_required` — active, logged-in, `is_admin=True`.

Routes with neither are public/anonymous.

**Response envelope**: every route returns JSON with (at minimum) an `error` key on
failure and, where applicable, a `success` boolean. See
[Response envelope](#response-envelope) below for the exact contract.

---

## Blog (`backend/features/blog/adapters/http.py`)

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/api/blog/posts` | — | Paginated, published posts only |
| GET | `/api/blog/posts/<slug>` | — | 404 if not found/unpublished |
| POST | `/api/blog/upload` | admin | Image upload for post content |
| GET | `/api/admin/blog/posts` | admin | Includes drafts |
| POST | `/api/admin/blog/posts` | admin | Create |
| PUT | `/api/admin/blog/posts/<slug>` | admin | Update |
| DELETE | `/api/admin/blog/posts/<slug>` | admin | Delete |

## Site content (`backend/features/site_content/adapters/http.py`)

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/api/carousel` | — | Active homepage carousel images |
| POST | `/api/carousel` | admin | Create |
| PUT | `/api/carousel/<id>` | admin | Update |
| DELETE | `/api/carousel/<id>` | admin | Delete |
| POST | `/api/carousel/upload` | admin | Image upload |
| GET | `/api/gst` | — | Current GST rate |
| PUT | `/api/admin/gst` | admin | Update GST rate |
| GET | `/api/shipping-settings` | — | Regions + costs |
| PUT | `/api/admin/shipping-settings` | admin | Update regions/costs |

## Promotions (`backend/features/promotions/adapters/http.py`)

| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/api/promo/validate` | — | `{code, order_amount}` → discount preview |
| GET | `/api/admin/promo-codes` | admin | List all |
| POST | `/api/admin/promo-codes` | admin | Create |
| PUT | `/api/admin/promo-codes/<id>` | admin | Update |
| DELETE | `/api/admin/promo-codes/<id>` | admin | Delete |
| GET | `/api/admin/promo-codes/stats` | admin | Usage stats |

## Certification (`backend/features/certification/adapters/http.py`)

File-based, no DB model.

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/api/certification/latest` | — | 404 if none uploaded yet |
| POST | `/api/certification/upload` | admin | PDF only |

## Catalog (`backend/features/catalog/adapters/http.py`)

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/api/products` | — | Paginated, filterable, active only |
| GET | `/api/products/<slug>` | — | Includes reviews |
| POST | `/api/products/<id>/reviews` | — | **Unauthenticated; hardcodes `user_id=1`** — tracked gap, not fixed here (see Known gaps) |
| GET | `/api/categories` | — | Active only |
| GET | `/api/admin/products` | admin | Includes inactive |
| POST | `/api/admin/products` | admin | Create |
| PUT | `/api/admin/products/<id>` | admin | Update |
| DELETE | `/api/admin/products/<id>` | admin | Soft delete |
| POST | `/api/product/upload` | admin | Image upload — same handler as the row below |
| POST | `/api/admin/upload-image` | admin | Image upload — same handler as the row above (dual-registered intentionally, see [Dual-concern endpoints](#dual-concern-endpoints)) |
| GET | `/api/admin/categories` | admin | List all |
| POST | `/api/admin/categories` | admin | Create |
| PUT | `/api/admin/categories/<id>` | admin | Update |
| DELETE | `/api/admin/categories/<id>` | admin | Delete; blocked if active products reference it |

## Wishlist (`backend/features/wishlist/adapters/http.py`)

All routes `login_required`.

| Method | Path | Notes |
|---|---|---|
| GET | `/api/wishlist` | Current user's wishlist |
| POST | `/api/wishlist/add` | `{product_id}` |
| DELETE | `/api/wishlist/remove/<id>` | |

## Cart (`backend/features/cart/adapters/http.py`)

Session-keyed (cookie `session_id`), not `login_required` by design — carts exist
for anonymous shoppers.

| Method | Path | Notes |
|---|---|---|
| GET | `/api/cart` | Creates a session if none exists |
| POST | `/api/cart/add` | `{product_id, quantity, variant_sku?, variant_name?}` |
| PUT | `/api/cart/update` | `{item_id, quantity}` (`quantity: 0` removes) |
| DELETE | `/api/cart/remove/<item_id>` | |
| DELETE | `/api/cart/clear` | |

## Auth (`backend/features/auth/adapters/http.py`)

| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/api/auth/register` | — | Rate-limited 5/min |
| POST | `/api/auth/login` | — | Rate-limited 10/min |
| POST | `/api/auth/logout` | — | Clears session |
| GET | `/api/auth/verify` | session or Bearer | Also persists a session cookie on successful Bearer verification (deliberate side effect — kept as-is, not routed through `login_required`) |
| GET | `/api/auth/profile` | login | |
| PUT | `/api/auth/profile` | login | Only `first_name`/`last_name`/`phone` are writable; other fields silently ignored |
| POST | `/api/auth/google` | — | Rate-limited 10/min. **Trusts client-submitted profile fields without verifying the Google `id_token`** — tracked, pre-existing gap, deliberately not fixed as part of this migration (see `docs/` for the OAuth follow-up note) |

## Notifications (`backend/features/notifications/adapters/http.py`)

| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/api/contact` | — | Rate-limited 5/min; emails admin inbox |
| GET | `/api/email-history` | admin | Order-linked send log, filtered to non-pending/failed orders |
| GET | `/api/health/email` | — | Outbound-email pipeline health (meant for uptime monitors) |

## Orders (`backend/features/orders/adapters/http.py`)

| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/api/orders` | — | Checkout from the session cart |
| GET | `/api/orders/<order_number>` | — | Full order detail incl. email/address — no auth (see Known gaps) |
| POST | `/api/orders/cod` | — | Cash-on-delivery order, independent of cart. Also reachable via `/api/payment/initiate` with `payment_method: "COD"` (see [Dual-concern endpoints](#dual-concern-endpoints)) |
| GET | `/api/admin/orders` | admin | Paginated, filterable |
| PUT | `/api/admin/orders/<id>/status` | admin | `{status}` — one of `pending/processing/shipped/delivered/cancelled` |

Refund lives under **payments**, not here — see below.

## Reporting (`backend/features/reporting/adapters/http.py`)

All routes `admin_required`. No aggregate of its own — composes reads across
orders/catalog/auth.

| Method | Path | Notes |
|---|---|---|
| GET | `/api/admin/stats` | Dashboard totals, recent orders, low-stock products, monthly revenue |
| GET | `/api/admin/customers` | Orders aggregated by email, paginated |
| GET | `/api/admin/customers/detail` | `?email=` — one customer's full order history |
| GET | `/api/transactions` | List (see [Dual-concern endpoints](#dual-concern-endpoints)) |
| POST | `/api/transactions` | Create a manual/offline transaction — same path as the row above |
| PUT | `/api/transactions/<id>/attend` | Mark attended |
| PUT | `/api/transactions/<id>/status` | `{status}` — `pending` or `attended` |
| DELETE | `/api/transactions/<id>` | |
| GET | `/api/transactions/stats` | Unlike the list above, includes `payment_pending` orders |
| POST | `/api/transactions/send-unattended-notification` | Emails admin a digest of unattended orders |

## Payments (`backend/features/payments/adapters/http.py`)

PhonePe integration. No aggregate of its own — writes `Order.payment_status`/
`payment_reference` via orders' domain.

| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/api/payment/initiate` | — | Rate-limited 20/min. Branches on `payment_method`: `"COD"` delegates to orders' COD flow, anything else tries PhonePe V2 (OAuth) then falls back to V1 (checksum) — see [Dual-concern endpoints](#dual-concern-endpoints) |
| GET/POST | `/api/payment/callback` | — | Browser redirect target after PhonePe checkout; 302s to the storefront |
| POST | `/api/payment/webhook` | Basic Auth + optional checksum | Server-to-server PhonePe callback. Idempotent — replays for an already-paid order don't re-send emails |
| GET | `/api/payment/status/<transaction_id>` | — | Polls PhonePe + reconciles local `Order` state; same idempotency guard as the webhook |
| POST | `/api/admin/orders/<id>/refund` | admin | PhonePe-only, full or partial. Lives here rather than under `/api/orders/` — see [Dual-concern endpoints](#dual-concern-endpoints) |

**Note**: 5 older PhonePe routes still exist as plain (undecorated) functions in
`backend/app.py` — not registered, not reachable, kept only as a rollback
reference for one deploy cycle per the migration's relaxed-cutover policy. They
do not appear above because they are not live routes.

## Misc (`backend/app.py`)

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/api/health` | — | Liveness probe |
| GET | `/api/versionz` | — | Build metadata (`version`, `sha`, `service`) for uptime monitors / `kubectl describe pod` |
| POST | `/api/newsletter/subscribe` | — | **Log-and-return-success stub — no persistence.** Rate-limited 5/min |

---

## Response envelope

Every route returns JSON. The contract, uniformly:

- **On success**: `{"success": true, ...route-specific keys}`.
- **On failure**: `{"success": false, "error": "<human-readable message>", "code": "<machine-readable slug>", ...route-specific keys}`. HTTP status carries the category:
  - `400` — bad request / validation
  - `401` — authentication required
  - `403` — forbidden (authenticated, not authorized)
  - `404` — not found
  - `409` — conflict (duplicate, blocked by a dependency)
  - `422` — domain validation failure
  - `429` — rate limited
  - `500` — unhandled server error
  - `502` — upstream/external service failure (PhonePe)

`code` values map 1:1 to the `DomainError` subclasses in `backend/errors.py`
(`not_found`, `conflict`, `validation`, `unauthorized`, `forbidden`,
`rate_limited`, `external_service`) where the failure came from a domain
invariant; generic server errors use `internal_error`. This applies uniformly
across every route, including auth/rate-limit rejections (`security/auth_guard.py`,
the global 429 handler) — those aren't handler-level code, but the contract
still holds there. The one documented exception is `phonepe_status.code`
inside `GET /api/payment/status/<id>`'s response — see "Known gaps" above.

`error` is always present and is safe to read on its own.

## Dual-concern endpoints

These are intentional, not accidental duplication. Do not extend them further —
new functionality should get its own path.

- **`/api/transactions`** (reporting): `GET` lists transactions for the admin
  dashboard, `POST` creates a manual/offline one. Two unrelated concerns sharing
  a path/handler for historical reasons.
- **`/api/payment/initiate`** (payments): branches on `payment_method` into
  either the PhonePe gateway flow or a direct call into orders' COD flow. The
  same COD flow is *also* reachable directly at `/api/orders/cod` — both exist
  because different frontend call sites were written against different entry
  points; not slated to be unified.
- **`/api/product/upload`** / **`/api/admin/upload-image`** (catalog): identical
  handler registered at two paths.
- **Refund** (`/api/admin/orders/<id>/refund`) lives in the **payments**
  feature, not orders, because it's PhonePe-specific (checks
  `payment_method == 'PhonePe'`, calls the PhonePe refund API). Order status
  read/write for everything else lives in orders.

## Known gaps (disclosed, not fixed here)

- `GET /api/orders/<order_number>` and `GET /api/payment/status/<transaction_id>`
  are unauthenticated by design, not oversight — guest checkout (no account)
  uses both to show the post-purchase confirmation page and poll payment
  status (confirmed via `alpine-api.js`'s `getOrder()`); gating either behind
  `@login_required` would break every guest's confirmation page. `order_number`
  is `AG<date><8 hex uuid4 chars>` — ~4.3B values/day, not sequential — so both
  routes are `@limiter.limit("20 per minute")`-rate-limited instead, making
  bulk enumeration impractical while guest checkout keeps working unchanged.
  `payment/status`'s reconciliation side effect on a match is already
  idempotent (see `test_replayed_webhook_for_already_paid_order_does_not_resend_email`),
  so the residual risk is read-exposure via a correct single guess, not
  duplicate processing.
- `POST /api/auth/google` trusts client-submitted profile fields instead of
  verifying Google's `id_token` server-side — a known, tracked security gap
  from before this migration; `backend/services/google_auth.py` holds the
  reference implementation for the real fix. **Deliberately deferred**, not
  silently skipped: the live Sign-In flow (`alpine-api.js`'s
  `handleGoogleSignIn()` → `handleGoogleUserInfo()`) sends `{user_info: {...}}`,
  not an ID token at all — a second, currently-unused method,
  `verifyGoogleToken()`, does send a real `id_token` and could be verified via
  `GoogleAuthService.verify_token()`, but making that the real flow means
  switching the frontend's OAuth flow (access-token+userinfo → ID-token) and
  testing it against a live Google OAuth client. That requires real Google
  credentials and a live consent-flow test to verify safely — not something
  to push through on code-review confidence alone.
- The `code` field inside `phonepe_status` (nested under `GET
  /api/payment/status/<id>`'s response, and internal to
  `payments/usecases/payment.py::check_status_internal`) carries PhonePe's own
  status vocabulary (`PAYMENT_SUCCESS`, `PAYMENT_PENDING`, ...), not this
  document's error-category `code` slugs. It's nested, never a top-level
  response `code`, so the two don't collide in practice — but don't copy this
  pattern into a new top-level response.

## Deliberately out of scope

- **API versioning** (`/api/v1/...`) — everything is unversioned. Not a
  problem today (no external consumers), worth revisiting if/when one shows
  up. A deliberate choice, not an oversight.

## Static/page routes

Everything not under `/api/` is the legacy static site in `frontend/` (a
separate, non-Next.js frontend from `customer-frontend/`, which is not
currently wired to this backend at all). `/` has no page of its own — it's a
302 redirect to `/landingPage.html`.

`/<path:filename>` (catch-all — serves `.html`/`.css`/`.js`/images/`.txt`/`.pdf`
by filename from `frontend/` (html) or the project root (everything else);
anything else, or any unmatched `/api/...` path, gets a `403` from this same
catch-all, not a `404`), `/landingPage.html`, `/aboutUs.html`,
`/contactUs.html`, `/transactions.html`, `/Product_Listing_Page.html`,
`/Product_Detail_Page.html`, `/cart.html`, `/honeyCart.html`,
`/honeyBlog.html`, `/frontend-integration.js`, `/Logo.png`,
`/static/<path:filename>`. Admin pages (`admin.html`, `adminLogin.html`,
`CustomersAdmin.html`, `blogAdmin.html`, `emailHistory.html`, etc.) are served
by the same catch-all — there's no dedicated `/admin` route, you access them by
filename directly.
