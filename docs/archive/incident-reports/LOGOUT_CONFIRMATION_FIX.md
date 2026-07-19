# Logout Confirmation Fix

## Issue
The user requested that clicking on the user profile name/icon anywhere on the website should prompt a confirmation dialog to log out.

## Solution
Modified `static/js/alpine-api.js` to implement the following changes:

1.  **CSS Update**: Changed the cursor style for `.user-profile-display` from `default` to `pointer` to indicate it is clickable.
2.  **Event Listener**: Added a click event listener to the `user-profile-display` element when it is created.
    -   The listener triggers a `confirm('Do you want to log out?')` dialog.
    -   If the user confirms, it calls the `this.logout()` method of the `AlpineAPI` class.

## Files Modified
-   `static/js/alpine-api.js`

## Verification
1.  Log in to the website.
2.  The "Sign in" button should be replaced by the user profile display (name and icon).
3.  Hover over the user profile display; the cursor should change to a pointer.
4.  Click on the user profile display.
5.  A confirmation dialog "Do you want to log out?" should appear.
6.  Clicking "Cancel" should do nothing.
7.  Clicking "OK" should log the user out and redirect/update the UI accordingly.
