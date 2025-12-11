# Deployment Fix

## Issue
The user reported that changes made to `landingPage.html` were not visible on the live site.

## Diagnosis
The changes were made to `/root/honey/landingPage.html`, but the live site is served from `/root/honey/₹WEB_DIR/`. The file was not copied to the deployment directory.

## Fix
Executed the following command to deploy the changes:
```bash
cp /root/honey/landingPage.html /root/honey/₹WEB_DIR/landingPage.html
```

## Verification
Verified that the class `.product-thumbnail-image` now exists in `/root/honey/₹WEB_DIR/landingPage.html`.
