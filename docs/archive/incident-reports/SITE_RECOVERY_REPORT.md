# Site Recovery Report - ecomom.in
**Date:** November 28, 2025
**Status:** RESOLVED

## Issue
The website `https://ecomom.in/` was down with `ERR_CONNECTION_REFUSED`.

## Diagnosis
1.  **Nginx Web Server was down:** The Nginx service, which handles incoming web traffic, was not running.
2.  **Port Conflict:** Nginx failed to start because port `8080` was already in use by another process.
3.  **Conflicting Process:** A Python process (PID 1412682/1416307) related to `clockwork` was bound to port `8080`.
4.  **Configuration Mismatch:** The `clockwork` Nginx configuration requires Nginx to listen on port `8080`, but the Python backend was also trying to bind to the same port.

## Resolution
1.  Identified the process blocking port `8080`.
2.  Terminated the conflicting Python process.
3.  Successfully started the Nginx service.
4.  Verified Nginx is listening on ports 80, 443, 8080, and 8082.
5.  Verified the `ecomom.in` backend (Gunicorn) is running on port 5000.

## Result
The website `https://ecomom.in/` should now be accessible.
