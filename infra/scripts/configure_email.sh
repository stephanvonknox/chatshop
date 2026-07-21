#!/bin/bash
# Configure email settings for unattended order notifications

echo "=========================================="
echo "Email Configuration Setup"
echo "=========================================="
echo ""
echo "For Gmail SMTP, you need to:"
echo "1. Create an App Password (not your regular password)"
echo "2. Visit: https://myaccount.google.com/apppasswords"
echo "3. Generate a new App Password for 'Mail'"
echo ""
echo "Enter SMTP configuration (or press Enter to use defaults):"
echo ""

# Get the production .env file path
ENV_FILE="/var/www/html/honey/backend/.env"

# Backup existing .env
if [ -f "$ENV_FILE" ]; then
    sudo cp "$ENV_FILE" "$ENV_FILE.backup.$(date +%Y%m%d_%H%M%S)"
    echo "✅ Backed up existing .env file"
fi

# Check if email settings already exist
if grep -q "SMTP_SERVER" "$ENV_FILE" 2>/dev/null; then
    echo "⚠️  Email settings already exist in .env file"
    echo "Current settings:"
    sudo grep -E "SMTP_|EMAIL_" "$ENV_FILE" 2>/dev/null || echo "None found"
    echo ""
    read -p "Do you want to update them? (y/N): " update
    if [[ ! "$update" =~ ^[Yy]$ ]]; then
        echo "Skipping email configuration update"
        exit 0
    fi
fi

# Add or update email configuration
echo ""
echo "Adding email configuration to .env file..."

# For testing purposes, we'll use a simple configuration
# In production, these should be properly secured

sudo tee -a "$ENV_FILE" > /dev/null <<EOF

# Email Configuration for Unattended Order Notifications
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=ecomomhoney@gmail.com
SMTP_PASSWORD=
EMAIL_SENDER=noreply@ecomom.in
EOF

echo ""
echo "✅ Email configuration added to .env file"
echo ""
echo "⚠️  IMPORTANT: You need to set the SMTP_PASSWORD manually!"
echo "   Edit the file: sudo nano $ENV_FILE"
echo "   Add your Gmail App Password to SMTP_PASSWORD="
echo ""
echo "After setting the password, restart gunicorn:"
echo "   sudo pkill -HUP gunicorn"
echo ""
