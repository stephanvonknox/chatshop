# 🔧 URGENT FIX: Error 400 - redirect_uri_mismatch

**Error:** `Access blocked: ecomom's request is invalid - Error 400: redirect_uri_mismatch`

**Cause:** Google Cloud Console doesn't have the correct authorized URIs configured.

---

## ⚡ IMMEDIATE FIX (5 minutes)

### Step 1: Go to Google Cloud Console

**URL:** https://console.cloud.google.com/apis/credentials

1. Click on your project (or select it from dropdown)
2. Find your OAuth 2.0 Client ID: *****REMOVED-CLIENT-ID*****
3. Click on it to edit

---

### Step 2: Add Authorized JavaScript Origins

**Click:** "ADD URI" under "Authorized JavaScript origins"

**Add these URIs (one at a time):**
```
https://ecomom.in
https://www.ecomom.in
http://localhost:5000
```

**Explanation:**
- `https://ecomom.in` - Your main domain ✅
- `https://www.ecomom.in` - WWW version ✅
- `http://localhost:5000` - For local testing ✅

---

### Step 3: Add Authorized Redirect URIs

**Click:** "ADD URI" under "Authorized redirect URIs"

**Add these URIs (one at a time):**
```
https://ecomom.in
https://ecomom.in/landingPage.html
https://ecomom.in/login.html
https://ecomom.in/cart.html
https://www.ecomom.in
https://www.ecomom.in/landingPage.html
https://www.ecomom.in/login.html
https://www.ecomom.in/cart.html
http://localhost:5000
http://localhost:5000/login.html
```

**Explanation:**
- Main domain and all pages where OAuth popup might redirect ✅
- Both `ecomom.in` and `www.ecomom.in` versions ✅
- Local development URLs ✅

---

### Step 4: Save Changes

1. **Click:** "SAVE" button at the bottom
2. **Wait:** 1-2 minutes for changes to propagate
3. **Clear browser cache:** `Ctrl+Shift+R`
4. **Test again:** Go to https://ecomom.in/login.html

---

## 📸 Visual Guide

### What It Should Look Like:

**Authorized JavaScript origins:**
```
✓ https://ecomom.in
✓ https://www.ecomom.in
✓ http://localhost:5000
```

**Authorized redirect URIs:**
```
✓ https://ecomom.in
✓ https://ecomom.in/landingPage.html
✓ https://ecomom.in/login.html
✓ https://ecomom.in/cart.html
✓ https://www.ecomom.in
✓ https://www.ecomom.in/landingPage.html
✓ https://www.ecomom.in/login.html
✓ https://www.ecomom.in/cart.html
✓ http://localhost:5000
✓ http://localhost:5000/login.html
```

---

## 🎯 Why This Happened

### OAuth Security Model:
Google requires you to **pre-register** all URLs where OAuth can redirect users. This prevents:
- Phishing attacks
- Token theft
- Unauthorized app impersonation

### What Happened:
1. User clicked "Sign in with Google" on `https://ecomom.in/login.html`
2. OAuth popup opened on Google's servers
3. Google tried to redirect back to `https://ecomom.in`
4. Google checked: "Is `https://ecomom.in` in the authorized list?"
5. **NO** → Error 400: redirect_uri_mismatch ❌

### After Fix:
1. User clicks "Sign in with Google"
2. OAuth popup opens
3. Google redirects back to `https://ecomom.in`
4. Google checks: "Is `https://ecomom.in` authorized?"
5. **YES** → Success! ✅

---

## ⏱️ Timeline

### Immediate (Now):
1. Add URIs to Google Console (5 min)
2. Save changes
3. Wait 1-2 minutes for propagation

### After Propagation:
1. Clear browser cache
2. Test Google Sign-In
3. Should work perfectly ✅

---

## 🧪 Testing After Fix

### Step 1: Wait 2 Minutes
Give Google time to propagate changes.

### Step 2: Clear Everything
```
1. Press: Ctrl+Shift+R (hard refresh)
2. Or clear all ecomom.in cookies
3. Or use incognito mode
```

### Step 3: Test
```
1. Go to: https://ecomom.in/login.html
2. Click: "Sign in with Google"
3. Expected: Popup opens
4. Select account
5. Expected: NO ERROR, logs you in ✅
```

### Step 4: Verify Success
```javascript
// Console should show:
🔐 Initializing Google Sign-In via OAuth popup...
✅ Got access token, fetching user info...
📧 User info received: your-email@gmail.com
✅ Backend authentication successful
Successfully signed in with Google!
```

---

## 🔍 Troubleshooting

### If Still Getting Error After Adding URIs:

**1. Check Spelling**
- ✅ Correct: `https://ecomom.in` (no trailing slash)
- ❌ Wrong: `https://ecomom.in/` (trailing slash matters sometimes)
- ✅ Correct: `https://ecomom.in/login.html`
- ❌ Wrong: `https://ecomom.in/login.html/`

**2. Check Protocol**
- ✅ Correct: `https://` (secure)
- ❌ Wrong: `http://` (for production)

**3. Check Domain**
- ✅ Correct: `ecomom.in`
- ❌ Wrong: `www.ecomom.in` (if you only added one)
- **Solution:** Add BOTH versions

**4. Wait Longer**
- Google changes can take up to 5 minutes to propagate
- Try waiting and testing again

**5. Clear Browser Cache**
- OAuth libraries cache settings
- Hard refresh: `Ctrl+Shift+R`
- Or use incognito mode

---

## 📋 Checklist

### Before Testing:
- [ ] Added `https://ecomom.in` to Authorized JavaScript origins
- [ ] Added `https://www.ecomom.in` to Authorized JavaScript origins
- [ ] Added at least `https://ecomom.in` to Authorized redirect URIs
- [ ] Added `https://ecomom.in/login.html` to Authorized redirect URIs
- [ ] Clicked "SAVE" in Google Console
- [ ] Waited 2 minutes
- [ ] Cleared browser cache

### After Fix:
- [ ] Error 400 gone
- [ ] Popup opens
- [ ] Can select account
- [ ] Gets logged in
- [ ] Name appears in header
- [ ] Redirected to home page

---

## 🎯 Minimum Required URIs

If you want to add minimal URIs (for fastest testing):

**Authorized JavaScript origins (Required):**
```
https://ecomom.in
```

**Authorized redirect URIs (Required):**
```
https://ecomom.in
```

**Then test and add more as needed.**

---

## 💡 Pro Tips

### Tip 1: Add Both Domain Versions
Always add both:
- `https://ecomom.in`
- `https://www.ecomom.in`

Users might access either version.

### Tip 2: Add Specific Pages
For better security, add specific pages:
- `https://ecomom.in/login.html`
- `https://ecomom.in/landingPage.html`

### Tip 3: Local Development
Add localhost for testing:
- `http://localhost:5000`
- `http://localhost:5000/login.html`

### Tip 4: Check Which URL Failed
Error message might show which URI was rejected:
```
Error 400: redirect_uri_mismatch
The redirect URI in the request: https://ecomom.in
does not match the ones authorized for the OAuth client.
```

Add exactly that URI!

---

## 🔐 Security Note

**Why Google requires this:**
- Prevents attackers from redirecting OAuth tokens to malicious sites
- Ensures only your registered domains can receive tokens
- Standard OAuth 2.0 security practice

**This is GOOD security!** ✅

---

## ✅ Expected Result

After adding URIs and waiting:

```
User clicks "Sign in with Google"
  ↓
Popup opens ✅
  ↓
User selects account ✅
  ↓
Google checks redirect URI ✅
  ↓
URI is authorized ✅
  ↓
Redirects back to ecomom.in ✅
  ↓
User logged in successfully ✅
```

---

## 📞 Still Not Working?

### Check These:

1. **Verify Client ID matches:**
   - Console: `***REMOVED-CLIENT-ID***`
   - Code: `window.GOOGLE_CLIENT_ID` (check in browser console)

2. **Verify domain is correct:**
   - Open DevTools (F12)
   - Console tab
   - Type: `window.location.origin`
   - Should show: `https://ecomom.in`

3. **Check OAuth Consent Screen:**
   - Status should be: "Testing" or "In production"
   - If "Testing", add your email to test users

4. **Try incognito mode:**
   - Eliminates cache issues
   - Fresh OAuth state

---

## 🚀 Quick Command Reference

### To Check Current Domain:
```javascript
// In browser console (F12)
console.log(window.location.origin);
// Should show: https://ecomom.in
```

### To Check Client ID:
```javascript
// In browser console (F12)
console.log(window.GOOGLE_CLIENT_ID);
// Should show: ***REMOVED-CLIENT-ID***
```

---

## 📊 Summary

| Action | Time | Status |
|--------|------|--------|
| Add URIs to Console | 5 min | ⏳ You do this |
| Save changes | Instant | ⏳ |
| Wait for propagation | 1-2 min | ⏳ |
| Clear cache | Instant | ⏳ |
| Test login | 30 sec | ⏳ |
| **TOTAL** | **~8 minutes** | **✅ Should work!** |

---

**THE FIX IS SIMPLE:** Just add the URIs in Google Console!

After that, Google Sign-In will work perfectly! 🎉

---

**Next Steps:**
1. Go to Google Console NOW
2. Add the URIs listed above
3. Save
4. Wait 2 minutes
5. Test again
6. Success! ✅
