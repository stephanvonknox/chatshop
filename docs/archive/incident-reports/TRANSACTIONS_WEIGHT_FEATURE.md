# Transactions Weight Class Feature

## Changes
1.  **Frontend (`transactions.html`):**
    - Added "Weight Class" column to the transactions table.
    - Added "Weight Class" dropdown (250G, 500G, 1KG, Mixed, Other) to the "Add Manual Transaction" modal.
    - Updated `addManualTransaction` to send `weightClass` in the payload.
    - Updated `renderTransactions` to display the `weightClass` field.

2.  **Backend (`backend/app.py`):**
    - **POST /api/transactions:**
        - Extracts `weightClass` from the request payload.
        - Stores it in the `product_sku` field of the `OrderItem` for manual transactions.
    - **GET /api/transactions:**
        - **Manual Transactions:** Retrieves the weight class from the `product_sku` field.
        - **Online Transactions:** Calculates the weight class by looking up the associated products and formatting their weights (e.g., 500 -> 500G, 1000 -> 1KG).
        - Returns a `weightClass` field in the JSON response.

## Deployment
- Copied `transactions.html` to `/var/www/html/honey/transactions.html` (Fixing the issue where previous changes weren't reflecting).
- Copied `backend/app.py` to `/var/www/html/honey/backend/app.py`.
- Restarted `alpine-honey-backend.service`.

## Verification
- Refresh `transactions.html`.
- You should see both "Address" and "Weight Class" columns.
- Try adding a manual transaction with a specific weight class.
- It should appear in the table with the selected weight.
