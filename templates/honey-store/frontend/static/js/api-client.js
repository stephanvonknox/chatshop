/**
 * Canonical API client facade for the storefront.
 *
 * Phase 4 introduces this thin facade so new HTML pages and any
 * future consolidation work can target a single, stable surface
 * (``window.apiClient``) rather than picking from the historical
 * alphabet soup of ``alpine-api.js``, ``cart-api.js``,
 * ``cart-drawer.js``, ``page-integrations.js``, ``frontend-integration.js``
 * and ``cart-system.js`` at the page level.
 *
 * What this file does NOT do:
 * - It does not replace the existing scripts. Removing them is a
 *   separate, much-larger refactor and would touch all 38 HTML
 *   pages; that work is deliberately out of scope here.
 * - It does not duplicate the existing implementation. The real
 *   network calls still happen through ``AlpineAPI`` /
 *   ``CartAPI``. This facade is the *single point of documentation*
 *   that future code can target.
 *
 * What this file DOES do:
 * - Exposes ``window.apiClient``, a frozen object holding the
 *   recommended names for every domain area (products, cart,
 *   orders, blog, auth, wishlist, promo).
 * - Lazily resolves each name to the underlying implementation
 *   on first access, so the import order in HTML does not matter.
 * - Documents each method with the exact Flask route it exercises,
 *   so the JS surface and the Python ``url_map`` can be audited
 *   in one place.
 *
 * Usage:
 * <script src="/static/js/api-client.js"></script>
 * <script>
 *   apiClient.products.list().then(r => console.log(r));
 * </script>
 */
(function () {
    'use strict';

    // Defensive: avoid double-load (alpine-api.js uses the same
    // pattern; we don't collide because we expose a different name).
    if (window.__API_CLIENT_FACADE_LOADED__) {
        return;
    }
    window.__API_CLIENT_FACADE_LOADED__ = true;

    /**
     * Lazy getter for the historical ``window.alpineApi`` instance.
     * ``alpine-api.js`` may not have loaded yet when this file does,
     * so we resolve on first call rather than at IIFE-time.
     */
    function alpine() {
        if (!window.alpineApi) {
            throw new Error(
                'api-client.js: window.alpineApi is not available. ' +
                'Include /static/js/alpine-api.js before api-client.js ' +
                'or its consumers.'
            );
        }
        return window.alpineApi;
    }

    /**
     * Lazy getter for the historical CartAPI class.
     * Used by ``cart.html`` and a few admin pages.
     */
    function cartAPI() {
        if (typeof window.CartAPI !== 'function') {
            throw new Error(
                'api-client.js: window.CartAPI is not available. ' +
                'Include /static/js/cart-api.js before this facade or ' +
                'its consumers.'
            );
        }
        return window.CartAPI;
    }

    /**
     * Public surface. Each method delegates to the historical
     * implementation; the JS surface here is the contract.
     */
    var apiClient = Object.freeze({
        domain: 'honey-store-storefront',

        products: {
            list: function (filters) {
                return alpine().request(
                    '/products' + (filters ? '?' + new URLSearchParams(filters) : '')
                );
            },
            get: function (slug) {
                return alpine().request('/products/' + encodeURIComponent(slug));
            },
            addReview: function (productId, body) {
                return alpine().request(
                    '/products/' + productId + '/reviews',
                    { method: 'POST', body: JSON.stringify(body) }
                );
            },
        },

        categories: {
            list: function () {
                return alpine().request('/categories');
            },
        },

        cart: {
            get: function () { return alpine().request('/cart'); },
            add: function (body) {
                return alpine().request(
                    '/cart/add',
                    { method: 'POST', body: JSON.stringify(body) }
                );
            },
            update: function (itemId, quantity) {
                return alpine().request(
                    '/cart/update',
                    { method: 'PUT', body: JSON.stringify({ item_id: itemId, quantity: quantity }) }
                );
            },
            remove: function (itemId) {
                return alpine().request('/cart/remove/' + itemId, { method: 'DELETE' });
            },
            clear: function () {
                return alpine().request('/cart/clear', { method: 'DELETE' });
            },
        },

        orders: {
            create: function (body) {
                return alpine().request(
                    '/orders',
                    { method: 'POST', body: JSON.stringify(body) }
                );
            },
            get: function (orderNumber) {
                return alpine().request('/orders/' + encodeURIComponent(orderNumber));
            },
        },

        checkout: {
            initiate: function (body) {
                return alpine().request(
                    '/payment/initiate',
                    { method: 'POST', body: JSON.stringify(body) }
                );
            },
            status: function (transactionId) {
                return alpine().request('/payment/status/' + encodeURIComponent(transactionId));
            },
        },

        blog: {
            list: function () { return alpine().request('/blog/posts'); },
            get: function (slug) {
                return alpine().request('/blog/posts/' + encodeURIComponent(slug));
            },
        },

        auth: {
            register: function (body) {
                return alpine().request(
                    '/auth/register',
                    { method: 'POST', body: JSON.stringify(body) }
                );
            },
            login: function (email, password) {
                return alpine().request(
                    '/auth/login',
                    { method: 'POST', body: JSON.stringify({ email: email, password: password }) }
                );
            },
            logout: function () {
                return alpine().request('/auth/logout', { method: 'POST' });
            },
            profile: function () { return alpine().request('/auth/profile'); },
        },

        wishlist: {
            list: function () { return alpine().request('/wishlist'); },
            add: function (productId) {
                return alpine().request(
                    '/wishlist/add',
                    { method: 'POST', body: JSON.stringify({ product_id: productId }) }
                );
            },
            remove: function (itemId) {
                return alpine().request('/wishlist/remove/' + itemId, { method: 'DELETE' });
            },
        },

        promo: {
            validate: function (code, orderAmount) {
                return alpine().request(
                    '/promo/validate',
                    { method: 'POST', body: JSON.stringify({ code: code, order_amount: orderAmount }) }
                );
            },
        },

        contact: {
            submit: function (body) {
                return alpine().request(
                    '/contact',
                    { method: 'POST', body: JSON.stringify(body) }
                );
            },
        },

        /**
         * Raw helper, exposed so tests / scripts that need to bypass
         * the wrapper can still reach the underlying HTTP layer.
         */
        raw: alpine,

        /**
         * Optional direct cart handle, also exposed for parity.
         */
        cartAPI: cartAPI,
    });

    Object.defineProperty(window, 'apiClient', {
        value: apiClient,
        writable: false,
        configurable: false,
    });
})();
