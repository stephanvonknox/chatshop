#!/bin/bash

# Ecomom.in Deployment Script
# ===========================
# This script deploys the landingPage.html to ecomom.in

set -e  # Exit on any error

echo "🍯 Ecomom.in - Deployment Script"
echo "================================"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${GREEN}✓${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}⚠${NC} $1"
}

print_error() {
    echo -e "${RED}✗${NC} $1"
}

print_info() {
    echo -e "${BLUE}ℹ${NC} $1"
}

# Check if running as root
if [[ $EUID -ne 0 ]]; then
   print_error "This script must be run as root (use sudo)"
   exit 1
fi

print_info "Starting deployment for ecomom.in..."

# Create web directory
WEB_DIR="/var/www/ecomom.in"
if [ ! -d "$WEB_DIR" ]; then
    print_info "Creating web directory: $WEB_DIR"
    mkdir -p "$WEB_DIR"
    mkdir -p "$WEB_DIR/static"
    mkdir -p "$WEB_DIR/uploads"
fi

print_status "Web directory created/verified"

# Copy all HTML files
print_info "Copying HTML files to web directory..."
find /root/honey -maxdepth 1 -name "*.html" -exec cp {} "$WEB_DIR/" \;
print_status "HTML files copied"

# Copy generated SEO Toolkit site output if present
if [ -d "/root/honey/SEO Toolkit/site-root" ]; then
    print_info "Syncing generated SEO Toolkit site output..."
    for item in about assets blog editorial-policy generated locations privacy services sitemaps; do
        if [ -e "/root/honey/SEO Toolkit/site-root/$item" ]; then
            rm -rf "$WEB_DIR/$item"
            cp -r "/root/honey/SEO Toolkit/site-root/$item" "$WEB_DIR/$item"
        fi
    done

    for file in robots.txt sitemap.xml sitemap.xml.gz llms.txt llms-full.txt 404.html 50x.html; do
        if [ -f "/root/honey/SEO Toolkit/site-root/$file" ]; then
            cp "/root/honey/SEO Toolkit/site-root/$file" "$WEB_DIR/$file"
        fi
    done
    print_status "SEO Toolkit output synced"
fi

# Copy admin-frontend directory if it exists
if [ -d "/root/honey/admin-frontend" ]; then
    print_info "Copying admin-frontend..."
    cp -r /root/honey/admin-frontend "$WEB_DIR/"
    print_status "Admin frontend copied"
fi

# Copy customer-frontend directory if it exists
if [ -d "/root/honey/customer-frontend" ]; then
    print_info "Copying customer-frontend..."
    cp -r /root/honey/customer-frontend "$WEB_DIR/"
    print_status "Customer frontend copied"
fi

# Copy static assets if they exist
if [ -d "/root/honey/static" ]; then
    print_info "Copying static assets..."
    cp -r /root/honey/static/* "$WEB_DIR/static/" 2>/dev/null || true
    print_status "Static assets copied"
fi

# Copy uploads if they exist
if [ -d "/root/honey/uploads" ]; then
    print_info "Copying uploads..."
    cp -r /root/honey/uploads/* "$WEB_DIR/uploads/" 2>/dev/null || true
    print_status "Uploads copied"
fi

# Set proper permissions
print_info "Setting file permissions..."
chown -R www-data:www-data "$WEB_DIR"
chmod -R 755 "$WEB_DIR"
print_status "Permissions set"

# Install nginx if not installed
if ! command -v nginx &> /dev/null; then
    print_info "Installing nginx..."
    apt update
    apt install -y nginx
    print_status "Nginx installed"
else
    print_status "Nginx is already installed"
fi

# Copy nginx configuration
print_info "Setting up nginx configuration..."
cp "/root/honey/deploy/nginx-ecomom.conf" "/etc/nginx/sites-available/ecomom.in"

# Enable the site
if [ ! -L "/etc/nginx/sites-enabled/ecomom.in" ]; then
    ln -s "/etc/nginx/sites-available/ecomom.in" "/etc/nginx/sites-enabled/ecomom.in"
    print_status "Nginx site enabled"
fi

# Test nginx configuration
print_info "Testing nginx configuration..."
if nginx -t; then
    print_status "Nginx configuration is valid"
else
    print_error "Nginx configuration test failed"
    exit 1
fi

# Restart nginx
print_info "Restarting nginx..."
systemctl restart nginx
systemctl enable nginx
print_status "Nginx restarted and enabled"

# Check if the site is accessible
print_info "Checking site accessibility..."
sleep 2

if curl -s -o /dev/null -w "%{http_code}" http://localhost | grep -q "200"; then
    print_status "Site is accessible locally"
else
    print_warning "Site might not be fully accessible yet"
fi

print_status "Deployment completed successfully!"
print_info ""
print_info "Next steps:"
print_info "1. Update your DNS records to point ecomom.in to this server's IP"
print_info "2. Consider setting up SSL certificate with Let's Encrypt:"
print_info "   sudo apt install certbot python3-certbot-nginx"
print_info "   sudo certbot --nginx -d ecomom.in -d www.ecomom.in"
print_info ""
print_info "Your site should now be available at:"
print_info "- http://ecomom.in"
print_info "- http://www.ecomom.in"
print_info ""
print_info "Local test: http://$(curl -s ifconfig.me)"
