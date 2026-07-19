# Logout Fix Deployment

## Changes Implemented
1.  **Event Delegation**: Modified `static/js/alpine-api.js` to use document-level event delegation for handling clicks on the user profile. This ensures the click listener works even if the element is dynamically re-rendered.
2.  **Visual Feedback**: Added `cursor: pointer` and a tooltip (`title="Click to log out"`) to the user profile element.
3.  **Cache Busting**: Updated the version query parameter for `alpine-api.js` to `v=2.0.4` in all HTML files to force browsers to load the new script.

## Testing
-   **New Test**: Created `tests/test_logout_logic.js` which mocks the browser environment and verifies that the event delegation logic correctly triggers the logout function when the user profile is clicked.
    -   Result: **Passed**
-   **Existing Tests**: Attempted to run `pytest tests/`, but they failed due to missing environment configuration (fixtures). This is unrelated to the current changes.

## Deployment
-   Copied the following files to `/var/www/ecomom.in/`:
    -   `static/js/alpine-api.js`
    -   `cart.html`
    -   `Product_Listing_Page.html`
    -   `Product_Detail_Page.html`
    -   `landingPage.html`
    -   `order-confirmation.html`
    -   `blogLogin.html`
    -   `blogPublic.html`
    -   `contactUs.html`
-   Verified that the new code (`alpineLogoutListenerAttached`) is present in `/var/www/ecomom.in/static/js/alpine-api.js`.

## Verification
The fix is now live. Users should see a "Click to log out" tooltip when hovering over their name, and clicking it will prompt for confirmation.
