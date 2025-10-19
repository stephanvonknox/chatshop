Deploying loading.html to ecomom.in
=================================

This folder contains a small, safe rsync uploader and instructions to publish `loading.html` to `https://ecomom.in/loading.html`.

Files added
- `deploy_loading.sh` - rsync-based uploader script. Run it from the repository root (where `loading.html` lives).
- `nginx_ecomom_loading.conf` - recommended Nginx snippet to serve the file.

Quick start (recommended)
1. Ensure you have SSH access to the server `ecomom.in` and the target web root (commonly `/var/www/ecomom.in/html`).
2. From the repo root run (example):

```bash
cd /root/honey
./deploy/deploy_loading.sh deploy@ecomom.in:/var/www/ecomom.in/html --key ~/.ssh/id_rsa
```

3. Test from your machine:

```bash
curl -I https://ecomom.in/loading.html
```

If you see HTTP/1.1 200 OK or 304 Not Modified, the page is accessible.

Dry-run
------
To preview what rsync will do:

```bash
./deploy/deploy_loading.sh deploy@ecomom.in:/var/www/ecomom.in/html --dry-run
```

Alternate methods
- Use SFTP / scp: copy `loading.html` to the server and place it in the target web root.
- Use your hosting control panel file manager to upload the file.
- If the site is deployed from Git, add the file to the repository used by your server and push.

Testing (server-side)
- After upload, SSH to the server and verify the file exists and permissions:

```bash
ssh deploy@ecomom.in
ls -l /var/www/ecomom.in/html/loading.html
```

- Ensure the webserver user (www-data/nginx) can read it. Permissions 644 are fine.

Recommended Nginx snippet
-------------------------
Place this inside your server block for `ecomom.in` (e.g., `/etc/nginx/sites-available/ecomom.in`):

```nginx
location = /loading.html {
    root /var/www/ecomom.in/html;
    try_files /loading.html =404;
    access_log off;
    add_header Cache-Control "public, max-age=60";
}
```

Reload nginx after editing:

```bash
sudo nginx -t && sudo systemctl reload nginx
```

Security notes
- Do not expose SSH keys. Use a deploy user with restricted permissions and consider uploading via CI.

If you want, I can (1) attempt an upload for you if you provide temporary credentials, or (2) provide a git-based deployment PR. Tell me which you prefer.
