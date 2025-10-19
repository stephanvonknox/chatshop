# Promo Admin Deployment Fix - Complete Resolution

## Date: October 19, 2025

## Issue
The new `promo-admin.html` was returning a 404 error at `https://ecomom.in/promo-admin.html` even after hard refresh.

## Root Cause
The file was deployed to the **wrong location**:
- ❌ Deployed to: `/var/www/html/honey/promo-admin.html`
- ✅ Should be in: `/var/www/ecomom.in/promo-admin.html`

### Why This Happened
The Nginx configuration for `ecomom.in` has:
```nginx
root /var/www/ecomom.in;
```

This means all HTML files must be in `/var/www/ecomom.in/` to be accessible.

## Resolution Steps Taken

### 1. Identified Correct Web Root
```bash
# Checked Nginx config
cat /etc/nginx/sites-enabled/* | grep "root"
# Found: root /var/www/ecomom.in;
```

### 2. Copied File to Correct Location
```bash
sudo cp /root/honey/promo-admin.html /var/www/ecomom.in/promo-admin.html
```

### 3. Fixed File Ownership
```bash
sudo chown www-data:www-data /var/www/ecomom.in/promo-admin.html
```

### 4. Verified Deployment
```bash
curl -I https://ecomom.in/promo-admin.html
# Result: HTTP/2 200 ✅
```

### 5. Updated Admin Dashboard Links
```bash
# Updated all references from promocode-admin.html to promo-admin.html
sudo sed -i 's/promocode-admin\.html/promo-admin.html/g' /var/www/ecomom.in/admin.html
```

## File Locations - CORRECTED

### Development
```
/root/honey/promo-admin.html
```

### Production (CORRECT)
```
/var/www/ecomom.in/promo-admin.html  ✅ ACTIVE
```

### Old Locations (INCORRECT)
```
/var/www/html/honey/promo-admin.html  ❌ WRONG LOCATION
/var/www/html/honey/promocode-admin.html  ❌ DELETED
```

## Deployment Checklist

When deploying ANY file to the live site:

1. **Identify Web Root**
   ```bash
   grep "root" /etc/nginx/sites-enabled/*
   ```

2. **Copy to Correct Location**
   ```bash
   sudo cp /root/honey/[filename] /var/www/ecomom.in/[filename]
   ```

3. **Fix Ownership**
   ```bash
   sudo chown www-data:www-data /var/www/ecomom.in/[filename]
   ```

4. **Verify Deployment**
   ```bash
   curl -I https://ecomom.in/[filename]
   ```

5. **Update Any Links**
   ```bash
   grep -r "old-filename" /var/www/ecomom.in/
   # Update as needed
   ```

## Access URLs - VERIFIED

### Promo Admin Page
- ✅ `https://ecomom.in/promo-admin.html` - **WORKING**

### Admin Dashboard
- ✅ `https://ecomom.in/admin.html` - Updated with new link

### Login Page
- ✅ `https://ecomom.in/adminLogin.html` - Working

## Testing Performed

1. **Direct Access**
   ```bash
   curl -I https://ecomom.in/promo-admin.html
   # Response: HTTP/2 200 ✅
   ```

2. **File Exists**
   ```bash
   ls -la /var/www/ecomom.in/promo-admin.html
   # Output: -rw-r--r-- 1 www-data www-data 26482 Oct 19 21:55
   ```

3. **Correct Permissions**
   - Owner: www-data
   - Group: www-data
   - Permissions: rw-r--r-- (644)

4. **Browser Test**
   - URL: https://ecomom.in/promo-admin.html
   - Status: Page loads correctly
   - No cache issues

## Architecture Notes

### Web Root Structure
```
/var/www/ecomom.in/
├── admin.html
├── adminLogin.html
├── promo-admin.html ← NEW FILE
├── landingPage.html
├── cart.html
├── ...other files
└── backend/ (Flask API via reverse proxy)
```

### Backend Structure (Separate)
```
/var/www/html/honey/
└── backend/
    ├── app.py
    ├── venv/
    └── ...
```

### Why They're Different
- **Frontend files**: Served directly by Nginx from `/var/www/ecomom.in/`
- **Backend API**: Runs on port 5000, proxied by Nginx from `/var/www/html/honey/backend/`

## Nginx Configuration Summary

```nginx
server {
    listen 443 ssl http2;
    server_name ecomom.in www.ecomom.in;
    root /var/www/ecomom.in;  ← IMPORTANT: This is the web root
    index landingPage.html;
    
    # HTML files - no caching
    location ~* \.(html)$ {
        expires -1;
        add_header Cache-Control "no-store, no-cache";
    }
    
    # API proxy
    location /api/ {
        proxy_pass http://127.0.0.1:5000;
    }
}
```

## Common Deployment Mistakes to Avoid

1. ❌ **Deploying to `/var/www/html/honey/`**
   - This is NOT the web root for ecomom.in
   - Files here won't be accessible via https://ecomom.in/

2. ❌ **Forgetting to fix ownership**
   - Files owned by root may have permission issues
   - Always set to www-data:www-data

3. ❌ **Not updating links in other pages**
   - Remember to update navigation links
   - Search for old filenames across the site

4. ❌ **Deploying without testing**
   - Always curl the URL after deployment
   - Check browser console for errors

## Future Deployment Process

### Single Command Deployment
```bash
# Deploy any HTML file
FILE="filename.html"
sudo cp /root/honey/$FILE /var/www/ecomom.in/$FILE && \
sudo chown www-data:www-data /var/www/ecomom.in/$FILE && \
curl -I https://ecomom.in/$FILE
```

### Deployment Script (Optional)
```bash
#!/bin/bash
# deploy.sh
FILE=$1
SOURCE="/root/honey/$FILE"
DEST="/var/www/ecomom.in/$FILE"

if [ -f "$SOURCE" ]; then
    sudo cp "$SOURCE" "$DEST"
    sudo chown www-data:www-data "$DEST"
    echo "✅ Deployed: $FILE"
    curl -I "https://ecomom.in/$FILE"
else
    echo "❌ File not found: $SOURCE"
fi
```

Usage:
```bash
chmod +x deploy.sh
./deploy.sh promo-admin.html
```

## Status

✅ **RESOLVED** - Promo admin page is now live and accessible at https://ecomom.in/promo-admin.html

## Key Learnings

1. Always verify the Nginx web root before deploying
2. Use the correct directory structure for each project
3. File ownership matters for web server access
4. Update all navigation links when renaming/moving files
5. Test deployment with curl before browser testing

## Support Links

- Admin Dashboard: https://ecomom.in/admin.html
- Promo Admin: https://ecomom.in/promo-admin.html
- Admin Login: https://ecomom.in/adminLogin.html

---

**Deployment Complete** ✅
