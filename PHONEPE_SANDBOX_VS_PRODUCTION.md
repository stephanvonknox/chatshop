# PhonePe: Sandbox vs Production - Quick Reference

## 🔍 How to Tell Which Environment You're Using

### Visual Differences

| Feature | Sandbox (UAT) | Production (Live) |
|---------|---------------|-------------------|
| **Payment URL** | `https://mercury-uat.phonepe.com/...` | `https://mercury.phonepe.com/...` |
| **API URL** | `https://api-preprod.phonepe.com/apis/pg-sandbox` | `https://api.phonepe.com/apis/pg` |
| **Merchant ID** | `PGTESTPAYUAT86` | `SU2511301350443610843899` |
| **Payment Page** | Shows "Simulator" interface | Real PhonePe payment page |
| **Money Deducted** | ❌ No (simulated only) | ✅ Yes (real transaction) |
| **PhonePe App** | Won't open | Opens for UPI payments |
| **Dashboard** | UAT dashboard | Production merchant dashboard |

---

## 🚀 Current Configuration (As of Dec 8, 2025)

### ✅ You Are Now on: **PRODUCTION**

```env
Environment: production
Merchant ID: SU2511301350443610843899
API URL: https://api.phonepe.com/apis/pg
Status: Configured and deployed
```

---

## 🧪 Testing Checklist

### When you initiate a payment, check:

1. **URL Check** (most reliable indicator)
   ```
   ✅ Production: https://mercury.phonepe.com/transact/...
   ❌ Sandbox: https://mercury-uat.phonepe.com/transact/simulator...
   ```

2. **Payment Page Appearance**
   - **Sandbox**: Shows "PhonePe Simulator" with test payment options
   - **Production**: Shows standard PhonePe payment interface

3. **PhonePe App Behavior**
   - **Sandbox**: App won't open (browser only)
   - **Production**: App opens for UPI payment

4. **Transaction Impact**
   - **Sandbox**: No money movement (simulation)
   - **Production**: Real money is transferred

---

## 📊 Expected Test Results

### Test Payment: ₹10

#### Scenario A: ✅ API Activated (Success)
```
1. Click "Pay with PhonePe"
2. Redirects to: https://mercury.phonepe.com/... ✅
3. PhonePe app opens ✅
4. Complete UPI payment
5. ₹10 deducted from account ✅
6. Order confirmation received ✅

Result: You're LIVE! Start accepting payments.
```

#### Scenario B: ❌ API Not Activated Yet (404 Error)
```
1. Click "Pay with PhonePe"
2. Error 404 returned ❌
3. Payment page doesn't load ❌

Result: Contact PhonePe support
Email: merchant.support@phonepe.com
Timeline: 24-48 hours for activation
```

---

## 🔄 Quick Comparison Table

| Action | Sandbox (Before) | Production (Now) |
|--------|------------------|------------------|
| **Customer clicks "Pay"** | Redirects to simulator | Redirects to real PhonePe |
| **Payment completion** | Simulated success/failure | Real transaction |
| **Money flow** | No actual transfer | Actual money transferred |
| **Testing** | Unlimited free tests | Real costs apply |
| **Refunds** | Not applicable | Must be processed |
| **Customer experience** | Test interface | Production interface |

---

## 💡 Pro Tips

### For Your First Test:

1. **Use ₹10** (smallest safe amount)
2. **Use your own number** (for UPI verification)
3. **Have PhonePe app** installed on your phone
4. **Screenshot everything** (for support if needed)
5. **Check transaction** in PhonePe merchant dashboard

### If Everything Works:

- ✅ Remove any "test mode" banners
- ✅ Update checkout page messages
- ✅ Monitor first 10 transactions closely
- ✅ Keep merchant dashboard open
- ✅ Test failure scenarios (cancelled payments)

### If You Get 404 Error:

- ✅ Don't panic - this is normal
- ✅ Your configuration is correct
- ✅ PhonePe just needs to activate your API
- ✅ Send activation email (template in main doc)
- ✅ Usually takes 24-48 hours

---

## 📞 Quick Reference

### Current Setup
```
✅ Credentials: Production
✅ Backend: Restarted
✅ Configuration: Verified
✅ Status: Ready for testing
```

### Files Updated
```
/root/honey/backend/.env
/var/www/html/honey/backend/.env
Service: alpine-honey-backend (restarted)
```

### Backup Location
```
/root/honey/backend/.env.backup-uat-20251208-173239
/var/www/html/honey/backend/.env.backup-uat-20251208-173250
```

---

## ✅ Verification Commands

Run these to verify your current setup:

```bash
# Check environment
sudo grep PHONEPE_ENV /var/www/html/honey/backend/.env

# Check merchant ID  
sudo grep PHONEPE_MERCHANT_ID /var/www/html/honey/backend/.env

# Check API URL
sudo grep PHONEPE_BASE_URL /var/www/html/honey/backend/.env

# Run verification script
cd /root/honey/backend
python3 verify_production_config.py
```

---

**Updated**: December 8, 2025  
**Status**: Production configured and ready  
**Next**: Test with ₹10 payment
