# Ecomom.in Deployment Guide

This guide will help you deploy the landingPage.html to the ecomom.in domain.

## Quick Deployment

To deploy the landing page to ecomom.in, run the deployment script as root:

```bash
sudo /root/honey/deploy/deploy-ecomom.sh
```

## What the deployment script does:

1. **Creates web directory structure**:
   - `/var/www/ecomom.in/` (main directory)
   - `/var/www/ecomom.in/static/` (static assets)
   - `/var/www/ecomom.in/uploads/` (upload directory)

2. **Copies files**:
   - Copies `landingPage.html` to the web directory
   - Copies static assets and uploads if they exist
   - Sets proper file permissions for web server

3. **Configures nginx**:
   - Installs nginx if not present
   - Sets up nginx configuration for ecomom.in
   - Enables the site and restarts nginx

4. **Security features**:
   - Adds security headers
   - Configures gzip compression
   - Sets up caching for static assets
   - Denies access to sensitive files

## Post-deployment steps:

### 1. DNS Configuration
Point your domain to this server:
- **A Record**: `ecomom.in` → `YOUR_SERVER_IP`
- **CNAME Record**: `www.ecomom.in` → `ecomom.in`

### 2. SSL Certificate (Recommended)
After DNS propagation, set up SSL:
```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d ecomom.in -d www.ecomom.in
```

### 3. Backend API (if needed)
If you need backend functionality, ensure your Python Flask/Django app is running on port 8000.

## File Structure After Deployment:

```
/var/www/ecomom.in/
├── landingPage.html (main file)
├── static/ (CSS, JS, images)
└── uploads/ (user uploads)
```

## Nginx Configuration:

- **Config file**: `/etc/nginx/sites-available/ecomom.in`
- **Enabled site**: `/etc/nginx/sites-enabled/ecomom.in`
- **Document root**: `/var/www/ecomom.in`

## Testing:

After deployment, test your site:
- Local: `http://localhost`
- Domain: `http://ecomom.in` (after DNS setup)
- HTTPS: `https://ecomom.in` (after SSL setup)

## Troubleshooting:

1. **Check nginx status**: `sudo systemctl status nginx`
2. **Test nginx config**: `sudo nginx -t`
3. **View nginx logs**: `sudo tail -f /var/log/nginx/error.log`
4. **Restart nginx**: `sudo systemctl restart nginx`

## Updating the site:

To update the landing page:
1. Edit `/root/honey/landingPage.html`
2. Run the deployment script again: `sudo /root/honey/deploy/deploy-ecomom.sh`

The script is idempotent and safe to run multiple times.