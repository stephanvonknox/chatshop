# Transactions API Fix

## Issue
The user reported that `transactions.html` was failing to load transactions (403 Forbidden) and failing to add manual transactions (405 Method Not Allowed).

## Diagnosis
- The `/api/transactions` endpoint was missing from `backend/app.py`.
- Requests to `/api/transactions` were falling through to the catch-all static file handler.
- The static file handler returned 403 because `api/transactions` is not an allowed file type.
- The static file handler returned 405 for POST requests because it only supports GET.

## Fix
- Implemented `/api/transactions` endpoint in `backend/app.py`.
- **GET**: Fetches orders, filters by date range, and formats them as expected by `transactions.html`.
- **POST**: Creates a new `Order` record for manual transactions.
- Deployed the changes to `/var/www/html/honey/backend/app.py`.
- Restarted `alpine-honey-backend.service`.

## Verification
- `curl` to `/api/transactions` now returns 401 (Authentication required) instead of 403 (File type not allowed), confirming the route is active.
- Frontend should now be able to load and create transactions.
