# Transactions Address Column Feature

## Changes
1.  **Backend (`backend/app.py`):**
    - Updated `/api/transactions` endpoint to include an `address` field in the response.
    - The address is formatted by joining `address_line_1`, `city`, `state`, and `postal_code` from the order's shipping address.

2.  **Frontend (`transactions.html`):**
    - Added a new "Address" column header (`<th>`) to both Unattended and Attended tables.
    - Updated the row rendering logic to include a `<td>` for the address.
    - Updated the `colspan` for empty state rows from 7 to 8 to account for the new column.

## Verification
- Refresh `transactions.html`.
- You should see a new "Address" column.
- For online orders with shipping addresses, the address should be displayed.
- For manual orders or orders without addresses, it should show "—".
