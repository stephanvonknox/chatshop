# Alpine API Deployment Fix - October 17, 2025

## Issue
Product Listing Page (https://ecomom.in/Product_Listing_Page.html) was showing products briefly then disappearing with the error:
```
alpine-api.js?v=1.0.2:70 ❌ Ecomom Honey API initialization failed:
TypeError: this.setupProductFilters is not a function
    at AlpineAPI.initProductListingPage
```

## Root Cause
The deployed version of `/var/www/ecomom.in/static/js/alpine-api.js` was outdated and missing the `setupProductFilters()` method that was recently added to the source file.

## Solution Applied

### 1. Deployed Updated JavaScript File
```bash
sudo cp /root/honey/static/js/alpine-api.js /var/www/ecomom.in/static/js/alpine-api.js
```

### 2. Bumped Cache-Busting Version
Updated `Product_Listing_Page.html` line 877:
- Before: `<script src="/static/js/alpine-api.js?v=1.0.2"></script>`
- After: `<script src="/static/js/alpine-api.js?v=1.0.3"></script>`

### 3. Deployed Updated HTML
```bash
sudo cp /root/honey/Product_Listing_Page.html /var/www/ecomom.in/Product_Listing_Page.html
```

### 4. Restarted Nginx
```bash
sudo systemctl restart nginx
```

## Verification
- ✅ Confirmed `setupProductFilters` method exists in deployed file (6 occurrences)
- ✅ Version bumped to 1.0.3 to force browser cache refresh
- ✅ Nginx restarted to clear server-side caches

## Testing Instructions
1. Visit https://ecomom.in/Product_Listing_Page.html
2. Hard refresh your browser (Ctrl+Shift+R or Cmd+Shift+R)
3. Products should now load and stay visible
4. Check browser console - should see no errors
5. Verify filter functionality works (if implemented)

## Files Modified
- `/root/honey/Product_Listing_Page.html` (version bump)
- Deployed: `/var/www/ecomom.in/static/js/alpine-api.js`
- Deployed: `/var/www/ecomom.in/Product_Listing_Page.html`

## Prevention
When making changes to JavaScript files:
1. Always deploy updated JS files to `/var/www/ecomom.in/static/js/`
2. Bump version query parameter in HTML files that reference them
3. Deploy updated HTML files
4. Consider restarting nginx for immediate effect

## Status
🟢 **RESOLVED** - Products should now display correctly on the live site
