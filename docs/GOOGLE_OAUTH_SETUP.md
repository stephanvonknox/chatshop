# Google OAuth Credentials Setup (Self-Hosted)

## Step 1: Create Google Account OAuth Credentials

### 1.1 Go to Google Cloud Console
```
URL: https://console.cloud.google.com/
```

### 1.2 Create New Project (FREE - No billing required)
- Click "Select a Project" → "NEW PROJECT"
- **Project Name:** `Alpine-Storefront-OAuth`
- **Location:** No organization
- Click **CREATE**
- ✅ This is FREE - no credit card needed for OAuth only

### 1.3 Enable Google Identity
- Menu → "APIs & Services" → "Library"
- Search: `Google Identity Toolkit API`
- Click **ENABLE** (FREE)

### 1.4 Configure OAuth Consent Screen
- Menu → "APIs & Services" → "OAuth consent screen"
- **User Type:** External (FREE tier)
- Click **CREATE**

**App Information:**
```
App name: Acme Storefront
User support email: [your-email]
App logo: [optional - skip for now]
```

**App domain:**
```
Application home page: https://ecomom.in
Privacy policy: https://ecomom.in/privacy.html (create basic page)
Terms of service: https://ecomom.in/terms.html (create basic page)
```

**Authorized domains:**
```
ecomom.in
```

**Developer contact:**
```
Email addresses: [your-email]
```

Click **SAVE AND CONTINUE**

**Scopes (Step 2):**
- Click "ADD OR REMOVE SCOPES"
- Select:
  - ✅ `../auth/userinfo.email`
  - ✅ `../auth/userinfo.profile`
  - ✅ `openid`
- Click **UPDATE** → **SAVE AND CONTINUE**

**Test users (Step 3):**
- Add your email for testing
- Click **SAVE AND CONTINUE**

**Summary (Step 4):**
- Review → **BACK TO DASHBOARD**

### 1.5 Create OAuth Client ID
- Menu → "APIs & Services" → "Credentials"
- Click **+ CREATE CREDENTIALS**
- Select **OAuth client ID**

**Configuration:**
```
Application type: Web application
Name: Alpine Storefront Web App
```

**Authorized JavaScript origins:**
```
https://ecomom.in
https://www.ecomom.in
http://localhost:5000
```

**Authorized redirect URIs:**
```
https://ecomom.in/login.html
https://ecomom.in/landingPage.html
https://ecomom.in/cart.html
http://localhost:5000/login.html
```

Click **CREATE**

### 1.6 Save Credentials
**YOU'LL SEE A POPUP WITH:**
```
Client ID: 835429461386-xxxxxxxxxxxxxxxxx.apps.googleusercontent.com
Client Secret: GOCSPX-xxxxxxxxxxxxxxxxxxxxxx
```

⚠️ **CRITICAL:** Copy both immediately!

**Save to password manager or secure note**

---

## ✅ That's It for Google Cloud!

You only need:
1. Client ID
2. Client Secret

Everything else runs on your server (ecomom.in)

**Cost:** $0.00 (OAuth is FREE up to millions of users)
