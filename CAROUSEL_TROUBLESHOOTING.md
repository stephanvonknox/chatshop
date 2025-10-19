# 🔍 CAROUSEL NOT REFLECTING - TROUBLESHOOTING GUIDE

## Issue
Images pushed to live carousel don't appear on https://ecomom.in/

## What I Fixed

### 1. Added Cache Busting
- Changed API call from `/api/carousel` to `/api/carousel?t=<timestamp>`
- Forces browser to fetch fresh data instead of using cache

### 2. Added Detailed Console Logging
The carousel now logs:
- 🔄 "Loading carousel images from API..."
- 📡 "API Response status: 200"
- 📦 "API Data: {success: true, images: [...]}"
- ✅ "Hero carousel loaded X images from API"
- 🖼️ "Images: ['/uploads/...', '/uploads/...']"

## How to Test & Verify

### Step 1: Open Browser Console
1. Go to https://ecomom.in/
2. Press `F12` (or Right-click → Inspect)
3. Click on "Console" tab
4. Look for carousel messages (🔄, 📡, 📦, ✅, 🖼️)

### Step 2: Check Console Output

**If Working Correctly:**
```
🔄 Loading carousel images from API...
📡 API Response status: 200
📦 API Data: {success: true, images: [{...}, {...}]}
✅ Hero carousel loaded 5 images from API
🖼️  Images: ['/uploads/carousel_20251016_190343_1st.png', ...]
```

**If Using Fallback:**
```
⚠️ Using fallback hero carousel images
```

**If Error:**
```
❌ Error loading hero carousel from API: [error details]
```

### Step 3: Force Hard Refresh
If you still see old images:
1. **Windows/Linux**: Press `Ctrl + Shift + R`
2. **Mac**: Press `Cmd + Shift + R`
3. **Or**: `Ctrl/Cmd + F5`

This clears the browser cache completely.

### Step 4: Verify Images Load
1. Open Network tab in browser console (F12)
2. Filter by "carousel"
3. Should see requests to `/api/carousel?t=...`
4. Should see requests to `/uploads/carousel_...png`
5. All should return status `200`

## Common Issues & Solutions

### Issue 1: Browser Cache
**Symptom**: Still seeing old default images (IMG-20250929-WA0004.jpg)
**Solution**: Hard refresh (Ctrl+Shift+R)

### Issue 2: API Not Responding
**Symptom**: Console shows "API Response status: 500" or error
**Solution**: Check backend is running
```bash
ps aux | grep gunicorn
# Should show 5 processes

# If not running, restart:
cd /var/www/html/honey/backend
./venv/bin/gunicorn -w 4 -b 127.0.0.1:5000 app:app --daemon
```

### Issue 3: Images Return 403/404
**Symptom**: Carousel loads but images broken
**Solution**: Check file permissions and symlink
```bash
# Check files exist
ls -la /var/www/html/uploads/carousel_*

# Check permissions (should be www-data:www-data)
sudo chown -R www-data:www-data /var/www/html/uploads

# Check symlink exists
ls -la /var/www/ecomom.in/uploads
# Should point to: /var/www/html/uploads
```

### Issue 4: No Images in Database
**Symptom**: Console shows empty array or fallback images
**Solution**: Push images from admin page
1. Go to https://ecomom.in/Carousel-landing_page_admin.html
2. Upload images to pending section
3. Click "🚀 Push to Live Carousel"
4. Refresh homepage

### Issue 5: Mixed HTTP/HTTPS
**Symptom**: Images not loading due to mixed content warning
**Solution**: Check image URLs don't use http://
```bash
# Check database
curl https://ecomom.in/api/carousel | jq '.images[].image_url'
# All should start with /uploads/ (relative path)
```

## Manual Testing Commands

### Test 1: Check API Returns Images
```bash
curl -s https://ecomom.in/api/carousel | jq '.images | length'
# Should return number > 0
```

### Test 2: Verify Specific Image Accessible
```bash
curl -I https://ecomom.in/uploads/carousel_20251016_190343_1st.png
# Should return: HTTP/2 200
```

### Test 3: Check Backend Logs
```bash
tail -50 /var/www/html/honey/backend/logs/app.log | grep carousel
```

### Test 4: Test from Browser
Open browser console and run:
```javascript
fetch('https://ecomom.in/api/carousel')
  .then(r => r.json())
  .then(data => console.log(data))
```

## Quick Fix Checklist

- [ ] Hard refresh browser (Ctrl+Shift+R)
- [ ] Check browser console for errors
- [ ] Verify API returns images: `curl https://ecomom.in/api/carousel`
- [ ] Verify backend is running: `ps aux | grep gunicorn`
- [ ] Check image files exist: `ls /var/www/html/uploads/carousel_*`
- [ ] Verify file permissions: `ls -la /var/www/html/uploads/`
- [ ] Test image URL directly in browser
- [ ] Clear all browser cache (Settings → Clear browsing data)

## Expected Behavior

### Admin Page Flow:
1. Upload image → Goes to "📦 Pending"
2. Click "🚀 Push to Live" → Moved to "✨ Live"
3. API call: POST /api/carousel (adds to database)

### Homepage Flow:
1. Page loads → JavaScript runs
2. Calls: GET /api/carousel?t=<timestamp>
3. Gets array of images from database
4. Maps to image URLs
5. Creates carousel slides
6. Displays images in hero section

### What You Should See:
- Hero carousel at top of page (below header)
- Images auto-rotating every 4 seconds
- Left/right navigation arrows
- Dot indicators at bottom
- Smooth transitions between images

## Files Changed
- `/var/www/ecomom.in/landingPage.html` - Added logging and cache busting
- Backup: `/var/www/ecomom.in/landingPage.html.backup-carousel-fix-YYYYMMDD-HHMMSS`

## Date Fixed
October 16, 2025

## Next Steps

1. **Test in browser** with console open (F12)
2. **Hard refresh** to clear cache (Ctrl+Shift+R)
3. **Check console** for the 🔄 📡 📦 ✅ 🖼️ messages
4. **Verify images** are loading from /uploads/ paths
5. **If still not working**, share the console output for debugging

---

**Quick Test**: Open https://ecomom.in/ and press F12. You should immediately see console logs starting with 🔄. If you don't see ANY logs, JavaScript might be disabled or there's a syntax error. Check the console for red error messages.
