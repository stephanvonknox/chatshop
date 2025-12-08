# PhonePe Production Deployment - COMPLETED ✅

**Date**: December 8, 2025  
**Status**: Production credentials configured and deployed  
**Environment**: ecomom.in

---

## 🎯 What Was Done

### 1. **Backup Created**
- UAT/Sandbox credentials backed up to:
  - `/root/honey/backend/.env.backup-uat-20251208-173239`
  - `/var/www/html/honey/backend/.env.backup-uat-20251208-173250`

### 2. **Production Credentials Updated**

**FROM (UAT Sandbox):**
```env
PHONEPE_ENV=sandbox
PHONEPE_MERCHANT_ID=***REDACTED***
PHONEPE_SALT_KEY=***REDACTED***
PHONEPE_SALT_INDEX=1
PHONEPE_BASE_URL=https://api-preprod.phonepe.com/apis/pg-sandbox
```

**TO (Production):**
```env
PHONEPE_ENV=production
PHONEPE_MERCHANT_ID=***REDACTED***
PHONEPE_SALT_KEY=***REDACTED***
PHONEPE_SALT_INDEX=1
PHONEPE_BASE_URL=https://api.phonepe.com/apis/pg
```

### 3. **Files Updated**
- ✅ `/root/honey/backend/.env` (development)
- ✅ `/root/honey/backend/.env.example` (template)
- ✅ `/var/www/html/honey/backend/.env` (production)

### 4. **Service Restarted**
- ✅ `alpine-honey-backend.service` restarted successfully
- ✅ All 4 Gunicorn workers running with new configuration
- ✅ Listening on `127.0.0.1:5000`

---

## 🧪 Testing Production Integration

### Step 1: Test Small Payment (Recommended First Test)

**Test with ₹10 (smallest safe amount):**

1. Go to: https://ecomom.in
2. Add any product to cart
3. Proceed to checkout
4. Enter checkout details
5. Click "Pay with PhonePe"
6. Complete payment with ₹10

**Expected Outcomes:**

✅ **If Working:**
- Redirects to PhonePe production payment page (NOT sandbox simulator)
- URL will be: `https://mercury.phonepe.com/transact/...` (production domain)
- Can complete payment with real PhonePe app/UPI
- Money is actually deducted
- Order confirmation received

❌ **If Not Working (Error 404):**
- API returns 404 error
- Payment page doesn't load
- Error message shown
- **Action Required**: Contact PhonePe support for merchant activation

---

## 🔍 Verification Checklist

Run these checks to verify everything is configured correctly:

### Check 1: Environment Variables Loaded
```bash
# SSH into server and run:
sudo systemctl status alpine-honey-backend --no-pager -l | grep -i "active"
```
✅ **Expected**: `Active: active (running)`

### Check 2: Verify API Endpoint
```bash
# Check what API URL is configured:
sudo grep PHONEPE_BASE_URL /var/www/html/honey/backend/.env
```
✅ **Expected**: `PHONEPE_BASE_URL=https://api.phonepe.com/apis/pg`  
❌ **Wrong**: If it still shows `api-preprod` or `pg-sandbox`

### Check 3: Verify Merchant ID
```bash
sudo grep PHONEPE_MERCHANT_ID /var/www/html/honey/backend/.env
```
✅ **Expected**: `PHONEPE_MERCHANT_ID=***REDACTED***
❌ **Wrong**: If it shows `PGTESTPAYUAT86`

### Check 4: Test API Connection
```bash
# Create a test payment API call:
cd /var/www/html/honey/backend
source venv/bin/activate
python3 -c "
import os
from dotenv import load_dotenv
load_dotenv()
print('Merchant ID:', os.getenv('PHONEPE_MERCHANT_ID'))
print('API URL:', os.getenv('PHONEPE_BASE_URL'))
print('Environment:', os.getenv('PHONEPE_ENV'))
"
```

✅ **Expected Output:**
```
Merchant ID: SU2511301350443610843899
API URL: https://api.phonepe.com/apis/pg
Environment: production
```

---

## 📊 What to Expect After First Production Payment

### Scenario A: ✅ Payment Works (API Activated)

**You'll see:**
1. Redirect to `https://mercury.phonepe.com` (production domain)
2. PhonePe app opens or UPI payment page loads
3. Payment completes successfully
4. Money is deducted from your account
5. Order confirmation page loads
6. Transaction appears in PhonePe merchant dashboard

**Action:**
- ✅ You're live! Start accepting customer payments
- Update your website to remove any "test mode" notices
- Monitor transactions in PhonePe dashboard

---

### Scenario B: ❌ Error 404 (API Not Activated)

**You'll see:**
```json
{
  "success": false,
  "code": "404",
  "message": "Not Found"
}
```

**What it means:**
- Your production credentials are correct
- But PhonePe hasn't activated API access yet
- This is normal for new merchant accounts

**Action Required:**

#### Contact PhonePe Support

**Email**: merchant.support@phonepe.com  
**Phone**: 080-68727374 (Mon-Fri, 10 AM - 6 PM)

**Email Template:**

```
Subject: API Activation Required - Merchant ID: SU2511301350443610843899

Dear PhonePe Team,

I am writing to request API activation for my merchant account.

Merchant Details:
- Merchant ID: SU2511301350443610843899
- Business Name: Ecomom Original Honey
- Website: https://ecomom.in
- Contact: [Your Phone Number]

Integration Status:
✅ UAT Testing completed successfully with sandbox environment
✅ Integration is working correctly with test credentials
✅ Production credentials configured and deployed
❌ Getting 404 error when calling production API

Request:
Please activate API access for my production merchant account so I can start accepting live payments.

Technical Details (if helpful):
- API Endpoint: https://api.phonepe.com/apis/pg/v1/pay
- Callback URL: https://ecomom.in/api/payment/callback
- Webhook URL: https://ecomom.in/api/payment/webhook

Thank you for your assistance.

Best regards,
[Your Name]
[Your Contact Details]
```

**Timeline:**
- Usually responds within 24-48 hours
- Activation typically takes 1-2 business days
- May ask for additional documentation

---

## 🔄 How to Rollback to Sandbox (If Needed)

If you need to rollback to sandbox for any reason:

```bash
# Restore backup
sudo cp /var/www/html/honey/backend/.env.backup-uat-20251208-173250 /var/www/html/honey/backend/.env

# Restart service
sudo systemctl restart alpine-honey-backend

# Verify
sudo grep PHONEPE_MERCHANT_ID /var/www/html/honey/backend/.env
```

---

## 📝 Important Notes

### Webhook Configuration

Make sure your PhonePe merchant dashboard has these webhook settings:

**Webhook URL**: `https://ecomom.in/api/payment/webhook`  
**Active Events**: `pg.order.completed`  
**Authentication**: 
- Username: `ecomomadmin`
- Password: `Admin2025`

### Testing Recommendations

1. **First Test**: Use ₹10 payment
2. **Second Test**: Try different payment methods (UPI, cards)
3. **Third Test**: Test failure scenario (cancel payment)
4. **Monitor**: Check order status updates in database

### Security Reminders

⚠️ **Never share** these credentials publicly:
- Merchant ID: `SU2511301350443610843899`
- Salt Key: `9657c0a4-af07-446d-a449-232af998fc79`

✅ **Keep secure**:
- `.env` files should never be in git
- Only accessible to authorized users
- Protected with proper file permissions (600)

---

## 🎉 Success Indicators

You'll know production is working when:

1. ✅ Payment redirects to `mercury.phonepe.com` (not `mercury-uat.phonepe.com`)
2. ✅ PhonePe app opens for UPI payment
3. ✅ Real money is deducted
4. ✅ Transaction appears in PhonePe merchant dashboard
5. ✅ Order status updates correctly in your database
6. ✅ Customer receives order confirmation

---

## 📞 Support Contacts

### PhonePe Support
- **Email**: merchant.support@phonepe.com
- **Phone**: 080-68727374
- **Dashboard**: https://business.phonepe.com/

### Technical Issues
- Check backend logs: `sudo journalctl -u alpine-honey-backend -f`
- Check application logs: `sudo tail -f /var/www/html/honey/backend/logs/alpine_gold.log`

---

## ✅ Deployment Summary

| Item | Status | Details |
|------|--------|---------|
| Backup Created | ✅ Done | UAT credentials saved |
| Production Credentials | ✅ Updated | All 4 values changed |
| Development .env | ✅ Updated | `/root/honey/backend/.env` |
| Production .env | ✅ Updated | `/var/www/html/honey/backend/.env` |
| Backend Service | ✅ Restarted | Running with new config |
| Configuration Verified | ✅ Confirmed | Correct values loaded |
| Ready for Testing | ✅ Yes | Test with ₹10 payment |

---

## 🚀 Next Steps

1. **Test Payment**: Try a ₹10 test transaction immediately
2. **Check Result**: 
   - If works → You're live! 🎉
   - If 404 error → Contact PhonePe support
3. **Monitor**: Watch first few transactions closely
4. **Document**: Keep track of transaction IDs for reference
5. **Customer Communication**: Update any "test mode" notices on site

---

**Deployment Completed**: December 8, 2025, 17:32 CET  
**Status**: ✅ Ready for production testing  
**Next Action**: Perform ₹10 test payment
