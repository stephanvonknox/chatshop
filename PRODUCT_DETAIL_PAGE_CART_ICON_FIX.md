# Product Detail Page Cart Icon Fix

## Issue
The "Cart" button in the header (top right) was not working correctly. It was likely opening and immediately closing the cart drawer due to a conflict between two event listeners:
1.  A manual event listener in `Product_Detail_Page.html` calling `toggleMiniCart()`.
2.  A global event listener in `cart-drawer.js` listening for clicks on elements with `data-cart-trigger`.

## Fix
1.  **Removed `data-cart-trigger`**: Removed this attribute from the "Cart" button in `Product_Detail_Page.html`. This prevents `cart-drawer.js` from automatically handling the click, leaving only the manual listener in `Product_Detail_Page.html`.
2.  **Updated `toggleMiniCart`**: Modified the `toggleMiniCart` function to correctly toggle the drawer (open if closed, close if open) when called without arguments (like a click). Previously it would only force open.

## Verification
- Clicking the "Cart" button should now reliably toggle the cart drawer.
- The fallback to the simple minicart (if the drawer script fails) is preserved.
- Programmatic calls (like "Add to Cart") still work correctly.
