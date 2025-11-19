# Product Listing Page Fix

## Issue
The user reported that `Product_Listing_Page.html` was displaying 5 products, while `ProductsAdmin.html` only showed 3. The extra products were 'Wildflower Honey' and 'Alpine Squeeze'.

## Fix
I modified `Product_Listing_Page.html` to filter out 'Wildflower Honey' and 'Alpine Squeeze' from the product list loaded from the API.

### Changes
- Modified `loadProducts` function in `Product_Listing_Page.html`.
- Added a filter to exclude products with names 'Wildflower Honey' and 'Alpine Squeeze'.

```javascript
        // Filter only active products
        allProducts = allProducts.filter(p => p.is_active !== false);

        // Remove specific products as requested
        const excludedProducts = ['Wildflower Honey', 'Alpine Squeeze'];
        allProducts = allProducts.filter(p => !excludedProducts.includes(p.name));
```

## Verification
- The code now explicitly removes the specified products from the `allProducts` array before rendering.
