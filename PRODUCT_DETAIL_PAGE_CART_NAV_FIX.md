# Product Detail Page Cart Button Navigation Fix

## Issue
The user reported that clicking the "Cart" button in the top right corner was not leading to the cart page. Instead, it was opening the cart drawer (side panel). While this is often desired behavior, the user explicitly expected navigation to the full cart page.

## Fix
Modified the event listener for the `miniCartBtn` in `Product_Detail_Page.html`.
- **Old Behavior**: Called `toggleMiniCart()` to open the side drawer.
- **New Behavior**: Directly sets `window.location.href = '/cart.html'` to navigate to the cart page.

## Verification
- Clicking the "Cart" button in the header should now immediately redirect the browser to `/cart.html`.
- The "Add to Cart" button will still open the drawer (via `toggleMiniCart(true)`) to show confirmation, which preserves the nice UX of staying on the page after adding an item.
