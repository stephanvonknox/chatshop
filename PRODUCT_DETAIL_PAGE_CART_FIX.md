# Product Detail Page Cart Button Fix

## Issue
The "Add to Cart" button was not working because the event listener was only attached *after* the Cart API or Alpine API was fully loaded. If the API took too long to load, or if there was a race condition, the button would remain unresponsive.

## Fix
1.  **Immediate Initialization**: Modified the script to attach event listeners to "Add to Cart" and "Buy Now" buttons immediately upon `DOMContentLoaded`, without waiting for the API.
2.  **On-Click API Check**: The event listeners now check for API availability when the button is *clicked*. If the API is not yet ready, it shows a "Loading..." message to the user.
3.  **Robustness**: 
    - Removed early returns in `initializeCartButtons` that could prevent one button from being wired if the other was missing.
    - Added safe access to `pdpAddBtn.dataset` in the "Buy Now" handler to prevent crashes if the "Add to Cart" button is missing.

## Verification
- The "Add to Cart" button should now be clickable immediately.
- If clicked before API is ready, it will show a loading message.
- Once API is ready, it will add the item to the cart.
