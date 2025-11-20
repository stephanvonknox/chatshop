# Transactions Page Cache Fix

## Issue
The user reported that the changes (Address and Weight columns) were not reflecting on the live site `https://ecomom.in/transactions.html`.
This is likely due to browser caching or the server serving a cached version of the static file.

## Fix
1.  **Backend (`backend/app.py`):**
    - Added a specific route for `/transactions.html`.
    - This route serves the file using `send_from_directory` but explicitly sets **No-Cache headers**:
        - `Cache-Control: no-cache, no-store, must-revalidate`
        - `Pragma: no-cache`
        - `Expires: 0`
    - This ensures that the browser always fetches the latest version of the file from the server.

## Deployment
- Updated `backend/app.py` on the server.
- Restarted `alpine-honey-backend.service`.

## Verification
- Refresh `transactions.html`.
- The browser should now load the latest version with the new columns.
