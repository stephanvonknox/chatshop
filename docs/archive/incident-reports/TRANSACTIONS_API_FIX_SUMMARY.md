# Transactions API Fix Summary

## Issue
The user reported 404 Not Found errors when accessing the Transactions API (`/api/transactions`) from the admin dashboard (`transactions.html`).
The error logs indicated that the request was reaching the server but returning `{"detail": "Not Found"}`.

## Diagnosis
1.  **Nginx Configuration**: The Nginx configuration (`deploy/nginx-ecomom.conf`) was proxying `/api/` requests to `http://127.0.0.1:8000/api/`.
2.  **Port Mismatch**: The actual Flask backend application was running on port **5000**, not 8000.
3.  **Rogue Server**: There was a Uvicorn server running on port 8000 (likely a leftover process or a different service) which was returning 404s with the JSON body `{"detail": "Not Found"}`. This explains why the error was not a standard Nginx 404 or Flask 404.
4.  **Verification**:
    *   `curl http://127.0.0.1:8000/api/transactions` returned 404 (from Uvicorn).
    *   `curl http://127.0.0.1:5000/api/transactions` returned 200 OK (from Flask/Gunicorn).

## Fix
1.  **Updated Nginx Configuration**:
    *   Modified `deploy/nginx-ecomom.conf` to proxy `/api/` to `http://127.0.0.1:5000/api/`.
    *   Modified `deploy/nginx-honey.conf` to proxy `/honey/api/` to `http://127.0.0.1:5000/api/`.
2.  **Reloaded Nginx**: Executed `nginx -s reload` to apply the changes.
3.  **Updated Service Definition**: Updated `deploy/alpine-honey.service` to bind Gunicorn to port 5000 instead of 8000, ensuring consistency for future service restarts.

## Verification
*   Verified that the Flask app on port 5000 accepts both GET and POST requests for `/api/transactions`.
*   The Nginx proxy should now correctly route requests to the working backend.

## Next Steps
*   The user should refresh `transactions.html` and verify that transactions are loading and can be added.
*   If the "rogue" process on port 8000 is not needed, it should be identified and stopped (though this is not strictly necessary for the fix as Nginx now bypasses it).
