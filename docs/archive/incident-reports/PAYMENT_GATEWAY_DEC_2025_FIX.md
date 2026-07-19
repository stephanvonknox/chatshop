# PhonePe Checkout Fix (Dec 2025)

Changes applied to ensure cart checkout redirects correctly to PhonePe instead of showing the old “activation pending” alert.

- backend/app.py: Default `PHONEPE_BASE_URL` set to `https://api.phonepe.com/apis/pg` (production PG API). Older `.../apis/hermes` base causes `Api Mapping Not Found`.
- cart.html: Error handler only shows activation message when server explicitly returns activation-related errors (e.g., “Api Mapping Not Found” or contains “activation”). Generic failures now show a regular payment error.

## What you may need to verify on the server

- Environment variables:
  - `PHONEPE_MERCHANT_ID`
  - `PHONEPE_SALT_KEY`
  - `PHONEPE_SALT_INDEX` (usually `1`)
  - `PHONEPE_BASE_URL` should be `https://api.phonepe.com/apis/pg` (or leave unset to use the new default).
- Networking: `/api/payment/initiate` must reach the Flask backend.
- Logs: Check backend logs for the line `PhonePe Request - URL:` to confirm it calls `https://api.phonepe.com/apis/pg/pg/v1/pay`.

## Quick test

After deploy, from a machine that can reach production backend:

```bash
curl -sS -X POST https://ecomom.in/api/payment/initiate \
  -H 'Content-Type: application/json' \
  -d '{"amount": 10.00, "mobile": "9999999999", "user_id": "debug_user"}' | jq
```

Expected: `{ success: true, redirectUrl: "https://...phonepe...", transactionId: "..." }`

If you still see `{ success: false, error: "Api Mapping Not Found" }`, contact PhonePe to confirm production API activation for your merchant.
