# Authentication Issue Analysis

## Findings
1.  **Frontend Auth (`superadmin.html`):**
    - Uses `sessionStorage.setItem('admin_logged_in', 'true')` to track login state.
    - Validates credentials purely on the client side: `username === 'admin' && password === 'admin123'`.
    - **CRITICAL:** It does NOT make a request to the backend to establish a server-side session.

2.  **Backend Auth (`backend/app.py`):**
    - Uses Flask `session` (server-side cookies).
    - Expects `session['user_id']` to be set.
    - The `/api/transactions` endpoint checks for `user_id` in the session and returns 401 if missing.

3.  **The Disconnect:**
    - The frontend "login" is fake/client-side only.
    - The backend requires a real server-side session.
    - When `transactions.html` calls `/api/transactions`, the browser sends cookies, but since no backend login ever happened, the session cookie (if any) is empty or invalid, resulting in 401.

## Solution
I need to bridge the gap between the client-side "admin" login and the server-side session.

### Option 1: Implement Real Login (Best Practice)
- Modify `superadmin.html` to POST to `/api/auth/login`.
- The backend login route needs to support the admin credentials.
- However, the backend `User` model is for customers. Is there an admin user?

### Option 2: Bypass Auth for Admin Endpoints (Quick Fix, Insecure)
- Remove the auth check in `/api/transactions`.
- **NOT RECOMMENDED** for a production-like environment, but might be what the user expects if they are just testing.

### Option 3: Create a "Shadow" Login for Admin
- Since `superadmin.html` uses hardcoded credentials, I should probably update it to actually log in to the backend.
- I need to check if there is an admin user in the database.

Let's check `backend/app.py` login route again.
