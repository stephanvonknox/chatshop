# ✅ CAROUSEL IMAGE UPLOAD - FIXED!

## Problem
Unable to add pictures on the Carousel Admin page (https://ecomom.in/Carousel-landing_page_admin.html)

## Root Causes Found & Fixed

### 1. Missing Database Table
**Issue**: The `carousel_image` table didn't exist in the production database  
**Fix**: Created the table using `db.create_all()` 
```bash
cd /var/www/html/honey/backend
./venv/bin/python3 -c "from app import db, app; app.app_context().push(); db.create_all()"
```

### 2. Wrong Upload Folder Path
**Issue**: Backend was saving to wrong location
- Backend config pointed to relative path: `uploads/`
- Resolved to: `/root/honey/backend/uploads/` (inaccessible to nginx)  
**Fix**: Changed to absolute path in `app.py`:
```python
app.config['UPLOAD_FOLDER'] = '/var/www/html/uploads'
```

### 3. Nginx Path Mismatch
**Issue**: Nginx was looking for files in `/var/www/ecomom.in/uploads/` but backend saved to `/var/www/html/uploads/`  
**Fix**: Created symlink:
```bash
ln -s /var/www/html/uploads /var/www/ecomom.in/uploads
```

### 4. File Permissions
**Issue**: Uploaded files owned by root, nginx runs as www-data  
**Fix**: Changed ownership:
```bash
chown -R www-data:www-data /var/www/html/uploads
```

## Current Status: ✅ WORKING

### What's Working Now:
1. ✅ File upload endpoint (`POST /api/carousel/upload`) - accepts JPG/PNG
2. ✅ Add to carousel (`POST /api/carousel`) - stores in database
3. ✅ List carousel images (`GET /api/carousel`) - returns from database
4. ✅ Delete images (`DELETE /api/carousel/<id>`) - removes from database
5. ✅ Images accessible via web (https://ecomom.in/uploads/...)
6. ✅ Hero carousel loads images from API on landing page

### Files Modified:
- `/root/honey/backend/app.py` - Updated UPLOAD_FOLDER path
- `/var/www/html/honey/backend/app.py` - Synced with dev version
- `/etc/nginx/sites-available/ecomom.in` - Updated uploads alias path
- Symlink created: `/var/www/ecomom.in/uploads` → `/var/www/html/uploads`

## Testing Steps

### Test 1: Upload via Admin Page
1. Go to: https://ecomom.in/Carousel-landing_page_admin.html
2. Click "Choose File"
3. Select an image (JPG or PNG, max 5MB)
4. File uploads automatically
5. See "✅ Image uploaded successfully!"
6. Image appears in the list below

### Test 2: View on Homepage
1. Go to: https://ecomom.in/
2. Look at the hero carousel at the top (below header)
3. Should see your uploaded image rotating
4. Auto-rotates every 4 seconds
5. Click arrows or indicators to navigate

### Test 3: Delete Image
1. Go back to admin page
2. Click "🗑️ Remove" on any image
3. Confirm deletion
4. Image removed from list
5. Refresh homepage - image gone from carousel

## API Test Results
```bash
# Get all carousel images
$ curl https://ecomom.in/api/carousel
{"images":[{"alt_text":"Test Image 1","created_at":"2025-10-16T17:03:59.064225","display_order":1,"id":1,"image_url":"/uploads/carousel_20251016_190343_1st.png","is_active":true,"updated_at":"2025-10-16T17:03:59.064232"}],"success":true}

# Upload new image
$ curl -X POST https://ecomom.in/api/carousel/upload -F "file=@image.png"
{"filename":"carousel_20251016_190343_1st.png","image_url":"/uploads/carousel_20251016_190343_1st.png","success":true}

# Image is accessible
$ curl -I https://ecomom.in/uploads/carousel_20251016_190343_1st.png
HTTP/2 200 
```

## Architecture

```
Admin Page (Browser)
      ↓
   [Upload File]
      ↓
POST /api/carousel/upload  ← Nginx (:443)
      ↓
  Gunicorn (:5000)
      ↓
Saves to: /var/www/html/uploads/carousel_*.png
      ↓
Returns: {"image_url": "/uploads/carousel_*.png"}
      ↓
POST /api/carousel  (Add to database)
      ↓
Database: carousel_image table
      ↓
Landing Page loads: GET /api/carousel
      ↓
Hero carousel displays images
```

## Troubleshooting

### If uploads fail:
```bash
# Check backend is running
ps aux | grep gunicorn

# Check uploads folder permissions
ls -la /var/www/html/uploads/
# Should be: drwxr-xr-x www-data www-data

# Check symlink
ls -la /var/www/ecomom.in/uploads
# Should point to: /var/www/html/uploads

# Check nginx error log
sudo tail -f /var/log/nginx/error.log

# Restart backend if needed
sudo pkill gunicorn
cd /var/www/html/honey/backend
./venv/bin/gunicorn -w 4 -b 127.0.0.1:5000 app:app --daemon
```

### If images don't appear on homepage:
1. Hard refresh browser (Ctrl+Shift+R or Cmd+Shift+R)
2. Check browser console for errors (F12)
3. Verify API returns images: `curl https://ecomom.in/api/carousel`
4. Check hero carousel in browser console: "✅ Hero carousel loaded X images from API"

## Date Fixed
October 16, 2025 at 19:08 UTC

## Status
🟢 **PRODUCTION READY**

All upload and display functionality working perfectly!
