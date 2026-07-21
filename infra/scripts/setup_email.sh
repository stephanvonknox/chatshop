#!/bin/bash
# Quick setup script for Gmail SMTP configuration

echo "============================================================"
echo "  Ecomom Honey - Email Notification Setup"
echo "============================================================"
echo ""
echo "This script will help you configure Gmail SMTP for sending"
echo "unattended order notifications to ecomomhoney@gmail.com"
echo ""
echo "⚠️  IMPORTANT: You need a Gmail App Password"
echo ""
echo "To create one:"
echo "1. Go to: https://myaccount.google.com/apppasswords"
echo "2. Select 'Mail' and your device"
echo "3. Click 'Generate'"
echo "4. Copy the 16-character password"
echo ""
read -p "Press Enter when you have your App Password ready..."

echo ""
echo "Current email configuration status:"
echo "------------------------------------------------------------"

ENV_FILE="/var/www/html/honey/backend/.env"

if grep -q "SMTP_PASSWORD=" "$ENV_FILE" 2>/dev/null; then
    if grep "SMTP_PASSWORD=$" "$ENV_FILE" > /dev/null; then
        echo "❌ SMTP_PASSWORD is set but empty"
    else
        echo "✅ SMTP_PASSWORD is configured"
    fi
else
    echo "❌ SMTP_PASSWORD not found in .env file"
fi

echo ""
echo "To configure the SMTP password:"
echo "1. Edit the .env file: sudo nano $ENV_FILE"
echo "2. Find or add: SMTP_PASSWORD="
echo "3. Paste your 16-character App Password after the ="
echo "4. Save and exit (Ctrl+X, Y, Enter)"
echo "5. Restart backend: sudo pkill -HUP gunicorn"
echo ""
echo "Example:"
echo "  SMTP_PASSWORD=abcdefghijklmnop"
echo ""

read -p "Do you want to open the .env file now? (y/N): " edit_now

if [[ "$edit_now" =~ ^[Yy]$ ]]; then
    echo ""
    echo "Opening .env file..."
    echo "Look for SMTP_PASSWORD= and add your App Password"
    echo ""
    sleep 2
    sudo nano "$ENV_FILE"
    
    echo ""
    echo "Restarting backend..."
    sudo pkill -HUP gunicorn
    sleep 2
    echo "✅ Backend restarted"
    echo ""
    echo "Testing configuration..."
    sleep 1
    cd /root/honey
    python3 test_unattended_email.py
else
    echo ""
    echo "Manual setup:"
    echo "  sudo nano $ENV_FILE"
    echo "  # Add: SMTP_PASSWORD=your-app-password"
    echo "  sudo pkill -HUP gunicorn"
fi

echo ""
echo "============================================================"
echo "After configuration, test with:"
echo "  cd /root/honey"
echo "  python3 test_unattended_email.py"
echo "============================================================"
echo ""
