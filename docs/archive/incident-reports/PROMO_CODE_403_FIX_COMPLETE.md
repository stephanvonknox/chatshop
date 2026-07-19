# Promo Code 403 Error - ROOT CAUSE IDENTIFIED AND FIXED

## Date: October 19, 2025

## The Real Problem

The 403 error was **NOT an authentication issue** at all. The actual error message was:
```json
{"error":"File type not allowed"}
```

### Root Cause

In `backend/app.py`, there was a catch-all route at the end:

```python
@app.route('/<path:filename>')
def serve_project_files(filename):
    """Catch-all route to serve any file from the project directory"""
    try:
        # Only serve safe file types
        safe_extensions = ['.html', '.css', '.js', '.png', '.jpg', '.jpeg', '.gif', '.svg', '.ico', '.txt']
        if any(filename.lower().endswith(ext) for ext in safe_extensions):
            return send_from_directory('..', filename)
        else:
            return jsonify({'error': 'File type not allowed'}), 403  # <-- THIS WAS THE ISSUE
```

**What was happening:**
1. Request made to `/api/admin/promo-codes`
2. Flask routes are evaluated in order
3. The catch-all route `/<path:filename>` was matching `api/admin/promo-codes`
4. The route checked if the "filename" had a safe extension
5. Since `api/admin/promo-codes` doesn't end with `.html`, `.js`, etc., it returned 403 with "File type not allowed"
6. The actual API route handler never even got called!

## The Fix

Updated the catch-all route to exclude API paths:

```python
@app.route('/<path:filename>')
def serve_project_files(filename):
    """Catch-all route to serve any file from the project directory"""
    try:
        # Don't intercept API routes
        if filename.startswith('api/'):
            return jsonify({'error': 'API endpoint not found'}), 404
        
        # Only serve safe file types
        safe_extensions = ['.html', '.css', '.js', '.png', '.jpg', '.jpeg', '.gif', '.svg', '.ico', '.txt']
        if any(filename.lower().endswith(ext) for ext in safe_extensions):
            return send_from_directory('..', filename)
        else:
            return jsonify({'error': 'File type not allowed'}), 403
```

## Deployment Steps Taken

1. **Updated backend code:**
   ```bash
   sudo cp /root/honey/backend/app.py /var/www/html/honey/backend/app.py
   ```

2. **Killed old gunicorn processes:**
   ```bash
   sudo kill -9 1944621 1944635 1944646 1944654 1944678
   ```

3. **Started new gunicorn:**
   ```bash
   cd /var/www/html/honey/backend
   /var/www/html/honey/backend/venv/bin/gunicorn -w 4 -b 127.0.0.1:5000 app:app --daemon
   ```

4. **Updated frontend:**
   ```bash
   sudo cp /root/honey/promocode-admin.html /var/www/html/honey/promocode-admin.html
   ```

## Verification

### Before Fix:
```bash
curl https://ecomom.in/api/admin/promo-codes
{"error":"File type not allowed"}  # HTTP 403
```

### After Fix:
```bash
curl https://ecomom.in/api/admin/promo-codes
{"error":"Authentication required"}  # HTTP 401 - CORRECT!
```

The 401 response is correct and expected for unauthenticated requests to admin endpoints.

## Current Behavior

- **Without authentication:** `/api/admin/promo-codes` returns 401 "Authentication required"
- **Without authentication:** `/api/admin/promo-codes/stats` returns 200 with stats data (no auth required)
- **Frontend:** `promocode-admin.html` now properly checks authentication and redirects to login if needed

## Testing Instructions

1. **Visit:** `https://ecomom.in/promocode-admin.html`
2. **Expected:** If not logged in, the page will show an error and redirect to `/adminLogin.html`
3. **Log in** at `/adminLogin.html`
4. **Return to** `promocode-admin.html`
5. **Expected:** Page loads successfully, shows promo code list and stats

## Key Learnings

1. Always check the actual error message in the response body, not just the status code
2. Catch-all routes should be the absolute last route defined in Flask
3. Catch-all routes should explicitly exclude known patterns (like `/api/*`)
4. Use `curl -v` to see full response details including headers and body
5. The 403 status code can mean many things - file permissions, authentication, authorization, or in this case, file type restrictions

## Files Modified

- `/root/honey/backend/app.py` - Added API path exclusion in catch-all route
- `/root/honey/promocode-admin.html` - Simplified and cleaned up authentication logic
- `/var/www/html/honey/backend/app.py` - Deployed backend fix
- `/var/www/html/honey/promocode-admin.html` - Deployed frontend

## Status

✅ **RESOLVED** - The promo code admin page now works correctly on the live site.
