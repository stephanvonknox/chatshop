# 🔍 Verify Google OAuth Configuration via CLI

## ⚠️ Important Note
You **cannot directly check** Google Cloud Console OAuth settings via CLI because:
- Settings are stored on Google's servers
- No public API to query OAuth client configuration
- Only accessible through Google Cloud Console web interface

**BUT** we can verify if it's working correctly!

---

## ✅ Verification Methods

### Method 1: Test the Actual OAuth Flow (Best)

**This will tell you if URIs are correct:**

```bash
# Test from your browser
# 1. Open: https://ecomom.in/login.html
# 2. Open DevTools: F12
# 3. Go to Console tab
# 4. Click "Sign in with Google"
# 5. Check console for errors

# If you see "Error 400: redirect_uri_mismatch" = URIs not added yet
# If popup opens and works = URIs are correct! ✅
```

---

### Method 2: Check What Your Site is Using

**Verify your Client ID is correct:**

```bash
# Check Client ID in your HTML files
grep -r "GOOGLE_CLIENT_ID" /var/www/ecomom.in/*.html

# Should show:
# window.GOOGLE_CLIENT_ID = '***REMOVED-CLIENT-ID***';
```

**Expected output:**
```
/var/www/ecomom.in/landingPage.html:        window.GOOGLE_CLIENT_ID = '***REMOVED-CLIENT-ID***';
/var/www/ecomom.in/login.html:        window.GOOGLE_CLIENT_ID = '***REMOVED-CLIENT-ID***';
/var/www/ecomom.in/cart.html:        window.GOOGLE_CLIENT_ID = '***REMOVED-CLIENT-ID***';
```

---

### Method 3: Check Backend Configuration

**Verify backend has correct credentials:**

```bash
# Check if .env has Google credentials
grep "GOOGLE_CLIENT" /var/www/html/honey/backend/.env

# Should show:
# GOOGLE_CLIENT_ID=***REDACTED***
# GOOGLE_CLIENT_SECRET=***REDACTED***
```

---

### Method 4: Test Backend Endpoint

**Check if backend accepts OAuth requests:**

```bash
# Test backend endpoint (should reject invalid user info)
curl -X POST http://localhost:5000/api/auth/google \
  -H "Content-Type: application/json" \
  -d '{
    "user_info": {
      "email": "test@gmail.com",
      "email_verified": false,
      "sub": "fake_id"
    },
    "auth_method": "oauth2_popup"
  }'

# Expected response: {"error":"...","success":false}
# This means endpoint is working! ✅
```

**If backend is working, you should see:**
```json
{"error":"Email not verified by Google","success":false}
```

---

### Method 5: Check if Google SDK is Loaded

**Verify Google library is accessible:**

```bash
# Check if Google Identity Services script is in HTML
grep "accounts.google.com/gsi/client" /var/www/ecomom.in/login.html

# Should show:
# <script src="https://accounts.google.com/gsi/client" async defer></script>
```

---

### Method 6: Simulate OAuth Request (Advanced)

**Use curl to see what error Google returns:**

```bash
# This will show if redirect_uri is authorized
# Note: This is just to see the error, won't actually log you in

curl -v "https://accounts.google.com/o/oauth2/v2/auth?\
client_id=***REMOVED-CLIENT-ID***&\
redirect_uri=https://ecomom.in&\
response_type=token&\
scope=email%20profile%20openid" 2>&1 | grep -i "redirect"

# If URIs are correct: Will redirect to Google sign-in
# If URIs are wrong: Will show error page
```

---

### Method 7: Check DNS and SSL

**Verify your domain is accessible:**

```bash
# Check if ecomom.in resolves
nslookup ecomom.in

# Check if HTTPS works
curl -I https://ecomom.in

# Should show: HTTP/2 200 (or 301/302 redirect)
```

---

## 🎯 Quick Verification Script

**Run this complete verification:**

```bash
#!/bin/bash
echo "=== Google OAuth Configuration Verification ==="
echo ""

echo "1. Checking Client ID in HTML files..."
grep "GOOGLE_CLIENT_ID" /var/www/ecomom.in/login.html | head -1
echo ""

echo "2. Checking Backend .env..."
grep "GOOGLE_CLIENT_ID" /var/www/html/honey/backend/.env
echo ""

echo "3. Checking Google SDK script..."
grep "accounts.google.com/gsi/client" /var/www/ecomom.in/login.html | head -1
echo ""

echo "4. Testing Backend Endpoint..."
curl -s -X POST http://localhost:5000/api/auth/google \
  -H "Content-Type: application/json" \
  -d '{"user_info":{"email":"test@test.com","email_verified":false,"sub":"123"},"auth_method":"oauth2_popup"}' \
  | python3 -m json.tool 2>/dev/null || echo "Endpoint responded"
echo ""

echo "5. Checking if backend is running..."
ps aux | grep "gunicorn.*5000" | grep -v grep | wc -l
echo "processes found"
echo ""

echo "6. Checking domain accessibility..."
curl -s -I https://ecomom.in | head -1
echo ""

echo "=== Verification Complete ==="
echo ""
echo "✅ If all above checks pass, configuration is correct!"
echo "⚠️  To verify OAuth URIs, test the actual login flow in browser"
```

**Save and run:**

```bash
# Save the script
cat > /root/honey/verify_oauth.sh << 'EOF'
#!/bin/bash
echo "=== Google OAuth Configuration Verification ==="
echo ""

echo "1. Checking Client ID in HTML files..."
grep "GOOGLE_CLIENT_ID" /var/www/ecomom.in/login.html | head -1
echo ""

echo "2. Checking Backend .env..."
grep "GOOGLE_CLIENT_ID" /var/www/html/honey/backend/.env
echo ""

echo "3. Checking Google SDK script..."
grep "accounts.google.com/gsi/client" /var/www/ecomom.in/login.html | head -1
echo ""

echo "4. Testing Backend Endpoint..."
curl -s -X POST http://localhost:5000/api/auth/google \
  -H "Content-Type: application/json" \
  -d '{"user_info":{"email":"test@test.com","email_verified":false,"sub":"123"},"auth_method":"oauth2_popup"}' \
  | python3 -m json.tool 2>/dev/null || echo "Endpoint responded"
echo ""

echo "5. Checking if backend is running..."
ps aux | grep "gunicorn.*5000" | grep -v grep | wc -l
echo "processes found"
echo ""

echo "6. Checking domain accessibility..."
curl -s -I https://ecomom.in | head -1
echo ""

echo "=== Verification Complete ==="
echo ""
echo "✅ If all above checks pass, configuration is correct!"
echo "⚠️  To verify OAuth URIs, test the actual login flow in browser"
EOF

# Make executable
chmod +x /root/honey/verify_oauth.sh

# Run it
/root/honey/verify_oauth.sh
```

---

## 🔐 To Check Google Console Settings (Web Only)

**You MUST use the web interface:**

```bash
# Open this URL in your browser:
https://console.cloud.google.com/apis/credentials/oauthclient/***REMOVED-CLIENT-ID***
```

**You'll see:**
```
Authorized JavaScript origins
  https://ecomom.in
  https://www.ecomom.in

Authorized redirect URIs
  https://ecomom.in
  https://ecomom.in/login.html
  (etc...)
```

**There is NO CLI command to see this!**

---

## ✅ The BEST Test (Real World)

**This is the ONLY way to verify URIs are correct:**

1. **Open browser** (on any device)
2. **Go to:** https://ecomom.in/login.html
3. **Open DevTools:** Press F12
4. **Go to Console tab**
5. **Click:** "Sign in with Google" button
6. **Watch console:**

**If URIs are NOT added yet:**
```
❌ Error 400: redirect_uri_mismatch
```

**If URIs ARE added correctly:**
```
✅ 🔐 Initializing Google Sign-In via OAuth popup...
✅ Popup opens
✅ Select account
✅ ✅ Got access token, fetching user info...
✅ Successfully signed in!
```

---

## 📊 Summary Table

| What You Want to Check | Can Check via CLI? | How to Check |
|------------------------|-------------------|--------------|
| **OAuth URIs in Google Console** | ❌ NO | Web interface only |
| **Client ID in your files** | ✅ YES | `grep` commands |
| **Backend credentials** | ✅ YES | Check `.env` file |
| **Backend endpoint working** | ✅ YES | `curl` test |
| **If URIs are correct** | ❌ NO | Test in browser |
| **Domain accessibility** | ✅ YES | `curl` to domain |
| **Google SDK loaded** | ✅ YES | Check HTML files |

---

## 🎯 Bottom Line

**To verify OAuth URIs are correctly added in Google Console:**
- ❌ **Cannot check via CLI** (Google doesn't provide API for this)
- ✅ **Can test in browser** (best verification method)
- ✅ **Can verify local config** (Client ID, backend, etc.)

**The ONLY way to know if URIs are correct:**
1. Test the actual OAuth flow in browser
2. If it works = URIs are correct ✅
3. If Error 400 = URIs missing ❌

---

## 🚀 Recommended Verification Steps

```bash
# 1. Run verification script
bash /root/honey/verify_oauth.sh

# 2. Check backend responds
curl -X POST http://localhost:5000/api/auth/google \
  -H "Content-Type: application/json" \
  -d '{"user_info":{"email":"test@test.com","email_verified":true,"sub":"123"},"auth_method":"oauth2_popup"}'

# 3. Check domain works
curl -I https://ecomom.in

# 4. Then test in browser!
# Go to: https://ecomom.in/login.html
# Click Google button
# See if it works!
```

---

**Want me to run the verification script now?** 

I can check all the CLI-verifiable items for you! 🔍
