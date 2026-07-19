# ⚡ QUICK FIX: Error 400 redirect_uri_mismatch

## 🎯 The Problem
Google Cloud Console doesn't have your domain authorized.

---

## ✅ THE FIX (Copy & Paste Ready)

### 1. Go Here:
```
https://console.cloud.google.com/apis/credentials
```

### 2. Click Your OAuth Client ID:
```
***REMOVED-CLIENT-ID***
```

### 3. Add These to "Authorized JavaScript origins":
```
https://ecomom.in
https://www.ecomom.in
```

### 4. Add These to "Authorized redirect URIs":
```
https://ecomom.in
https://ecomom.in/landingPage.html
https://ecomom.in/login.html
https://ecomom.in/cart.html
https://www.ecomom.in
https://www.ecomom.in/landingPage.html
https://www.ecomom.in/login.html
https://www.ecomom.in/cart.html
```

### 5. Click "SAVE"

### 6. Wait 2 minutes

### 7. Test Again:
- Clear cache: `Ctrl+Shift+R`
- Go to: https://ecomom.in/login.html
- Click Google button
- Should work! ✅

---

## 📸 What It Looks Like

**In Google Cloud Console, you should see:**

```
Authorized JavaScript origins
┌─────────────────────────────────┐
│ ✓ https://ecomom.in            │
│ ✓ https://www.ecomom.in        │
└─────────────────────────────────┘

Authorized redirect URIs
┌────────────────────────────────────────┐
│ ✓ https://ecomom.in                   │
│ ✓ https://ecomom.in/landingPage.html │
│ ✓ https://ecomom.in/login.html       │
│ ✓ https://ecomom.in/cart.html        │
│ ✓ https://www.ecomom.in              │
│ ✓ https://www.ecomom.in/landingPage.html │
│ ✓ https://www.ecomom.in/login.html       │
│ ✓ https://www.ecomom.in/cart.html        │
└────────────────────────────────────────┘
```

---

## ⏱️ Timeline

- **Add URIs:** 3 minutes
- **Save:** Instant
- **Propagation:** 1-2 minutes
- **Test:** 30 seconds
- **TOTAL:** ~5 minutes

---

## ✅ After Fix

**Error message will disappear and you'll see:**
```
✅ Popup opens
✅ Select account
✅ Logged in successfully
✅ Name appears in header
```

---

## 🆘 Still Not Working?

1. **Wait 5 minutes** (propagation can be slow)
2. **Check spelling** (no typos in URIs)
3. **Clear all cookies** for ecomom.in
4. **Try incognito mode**
5. **Verify you saved changes** in Google Console

---

**This is the ONLY fix needed! Just add those URIs!** 🎯

**After adding URIs, Google Sign-In will work perfectly!** ✅
