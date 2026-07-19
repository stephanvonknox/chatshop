# Portrait Mode Fix

## Changes Applied

1.  **Homepage (`landingPage.html`)**:
    -   Updated the dynamic product card generation script to set image height to `400px` (was `200px`).
    -   Updated the fallback static HTML content to set image height to `400px` (was `200px`).
    -   This ensures that the product thumbnails on the homepage are displayed in portrait mode as requested.

2.  **Product Listing Page (`Product_Listing_Page.html`)**:
    -   Updated the CSS for `.product-image` to set height to `400px` (was `240px`).
    -   This ensures stylistic consistency across the site, making product cards on the listing page also appear in portrait mode.

## Verification

-   Check the homepage (`https://ecomom.in/`) to see the product thumbnails in the "Shop Now" section are now taller (portrait).
-   Check the "Shop All Products" page to see that the product cards there are also consistent with the new portrait style.
