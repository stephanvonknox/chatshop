#!/bin/bash
# Configure Gmail App Password for email notifications

echo "================================================================"
echo "  Gmail App Password Configuration"
echo "  Email: stephanvonknox@gmail.com"
echo "================================================================"
echo ""
echo "Have you created your Gmail App Password? (y/n)"
read -p "> " has_password

if [[ ! "$has_password" =~ ^[Yy]$ ]]; then
    echo ""
    echo "📋 To create a Gmail App Password:"
    echo "   1. Visit: https://myaccount.google.com/apppasswords"
    echo "   2. Enable 2-Step Verification if needed"
    echo "   3. Select 'Mail' and 'Other (Custom name)'"
    echo "   4. Name it: 'Ecomom Honey Notifications'"
    echo "   5. Click 'Generate'"
    echo "   6. Copy the 16-character password"
    echo ""
    echo "Run this script again when you have the password."
    exit 0
fi

echo ""
echo "Enter your 16-character Gmail App Password:"
echo "(You can paste it with or without spaces)"
read -p "> " app_password

# Remove spaces from password
app_password=$(echo "$app_password" | tr -d ' ')

# Validate password length (should be 16 characters)
if [ ${#app_password} -ne 16 ]; then
    echo ""
    echo "❌ ERROR: Password should be 16 characters long"
    echo "   You entered: ${#app_password} characters"
    echo "   Please check and try again"
    exit 1
fi

echo ""
echo "Configuring backend..."

# Update .env file
ENV_FILE="/var/www/html/honey/backend/.env"

# Check if SMTP_PASSWORD exists
if sudo grep -q "^SMTP_PASSWORD=" "$ENV_FILE" 2>/dev/null; then
    # Update existing
    sudo sed -i "s/^SMTP_PASSWORD=.*/SMTP_PASSWORD=$app_password/" "$ENV_FILE"
    echo "✅ Updated SMTP_PASSWORD in $ENV_FILE"
else
    # Add new
    echo "SMTP_PASSWORD=$app_password" | sudo tee -a "$ENV_FILE" > /dev/null
    echo "✅ Added SMTP_PASSWORD to $ENV_FILE"
fi

echo ""
echo "Restarting backend..."
sudo pkill -HUP gunicorn
sleep 2

echo ""
echo "================================================================"
echo "  ✅ Configuration Complete!"
echo "================================================================"
echo ""
echo "Testing email notification..."
echo ""

# Run test
cd /root/honey
python3 - <<'PYTHON'
import requests
import json
from datetime import datetime

url = "http://localhost:5000/api/transactions/send-unattended-notification"

test_order = {
    "id": "CONFIG-TEST-001",
    "customerName": "Configuration Test",
    "customerEmail": "test@example.com",
    "items": "Test Honey 500g x 1",
    "weightClass": "500G",
    "total": 450.00,
    "date": datetime.now().isoformat(),
    "address": "Test Address, Test City, 123456"
}

print("Sending test email to stephanvonknox@gmail.com...")
print()

try:
    response = requests.post(
        url,
        json={"orders": [test_order]},
        headers={"Content-Type": "application/json"},
        timeout=10
    )
    
    result = response.json()
    
    if response.status_code == 200 and result.get('sent'):
        print("✅ SUCCESS! Test email sent!")
        print()
        print("📬 Check stephanvonknox@gmail.com inbox")
        print("   Subject: 🔔 Ecomom Honey - 1 Unattended Order(s) Alert")
        print()
    elif response.status_code == 500:
        print("❌ FAILED: Email could not be sent")
        print(f"   Error: {result.get('message', 'Unknown error')}")
        print()
        print("Possible issues:")
        print("   • App Password might be incorrect")
        print("   • 2-Step Verification not enabled")
        print("   • SMTP blocked by firewall")
        print()
    else:
        print(f"Response: {json.dumps(result, indent=2)}")
except Exception as e:
    print(f"❌ ERROR: {str(e)}")

PYTHON

echo ""
echo "================================================================"
echo "Next steps:"
echo "  • Check stephanvonknox@gmail.com for test email"
echo "  • Visit https://ecomom.in/transactions.html"
echo "  • Add a test transaction to trigger real notification"
echo "================================================================"
echo ""
