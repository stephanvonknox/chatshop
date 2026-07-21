#!/bin/bash
# PhonePe Production Quick Commands
# Run this anytime to check your PhonePe configuration status

echo "╔════════════════════════════════════════════════════════════╗"
echo "║        PhonePe Configuration Status - Quick Check          ║"
echo "╚════════════════════════════════════════════════════════════╝"
echo ""

# Check if running from correct directory
if [ ! -f "/var/www/html/honey/backend/.env" ]; then
    echo "⚠️  Production .env file not found!"
    echo "   Expected: /var/www/html/honey/backend/.env"
    exit 1
fi

echo "📊 Current Configuration:"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# Read values from production .env
ENV_VALUE=$(grep PHONEPE_ENV /var/www/html/honey/backend/.env | cut -d '=' -f2)
MERCHANT_VALUE=$(grep PHONEPE_MERCHANT_ID /var/www/html/honey/backend/.env | cut -d '=' -f2)
URL_VALUE=$(grep PHONEPE_BASE_URL /var/www/html/honey/backend/.env | cut -d '=' -f2)
INDEX_VALUE=$(grep PHONEPE_SALT_INDEX /var/www/html/honey/backend/.env | cut -d '=' -f2)

# Check each value
if [ "$ENV_VALUE" = "production" ]; then
    echo "✅ Environment: production"
else
    echo "❌ Environment: $ENV_VALUE (Expected: production)"
fi

if [ "$MERCHANT_VALUE" = "SU2511301350443610843899" ]; then
    echo "✅ Merchant ID: SU2511301350443610843899 (Production)"
else
    echo "❌ Merchant ID: $MERCHANT_VALUE"
    if [ "$MERCHANT_VALUE" = "PGTESTPAYUAT86" ]; then
        echo "   ⚠️  Still using SANDBOX credentials!"
    fi
fi

if [ "$URL_VALUE" = "https://api.phonepe.com/apis/pg" ]; then
    echo "✅ API URL: https://api.phonepe.com/apis/pg (Production)"
else
    echo "❌ API URL: $URL_VALUE"
    if [[ "$URL_VALUE" == *"preprod"* ]] || [[ "$URL_VALUE" == *"sandbox"* ]]; then
        echo "   ⚠️  Still using SANDBOX API URL!"
    fi
fi

if [ "$INDEX_VALUE" = "1" ]; then
    echo "✅ Salt Index: 1"
else
    echo "⚠️  Salt Index: $INDEX_VALUE (Expected: 1)"
fi

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "🔧 Service Status:"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# Check service status
if systemctl is-active --quiet alpine-honey-backend; then
    echo "✅ Backend Service: Running"
    WORKERS=$(ps aux | grep "gunicorn.*honey" | grep -v grep | wc -l)
    echo "✅ Gunicorn Workers: $WORKERS active"
else
    echo "❌ Backend Service: Not running"
    echo "   Run: sudo systemctl start alpine-honey-backend"
fi

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# Overall status
if [ "$ENV_VALUE" = "production" ] && \
   [ "$MERCHANT_VALUE" = "SU2511301350443610843899" ] && \
   [ "$URL_VALUE" = "https://api.phonepe.com/apis/pg" ] && \
   systemctl is-active --quiet alpine-honey-backend; then
    echo ""
    echo "🎉 STATUS: All systems GO! Production ready!"
    echo ""
    echo "Next step: Test with ₹10 payment at https://ecomom.in"
    echo ""
else
    echo ""
    echo "⚠️  STATUS: Configuration issues detected!"
    echo ""
    echo "Review the errors above and fix before testing."
    echo ""
fi

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "📚 Quick Commands:"
echo "  View logs:        sudo journalctl -u alpine-honey-backend -f"
echo "  Restart service:  sudo systemctl restart alpine-honey-backend"
echo "  Edit config:      sudo nano /var/www/html/honey/backend/.env"
echo "  Full docs:        cat ~/honey/PHONEPE_PRODUCTION_DEPLOYMENT.md"
echo ""
