/**
 * ACME STOREFRONT GOODS - CART API INTEGRATION
 * Version 1.0.0
 * 
 * Provides a unified interface for cart operations with backend sync
 * and localStorage fallback for offline resilience.
 */

(function() {
  'use strict';

  // Configuration
  const CONFIG = {
    API_BASE_URL: '/api/cart',
    STORAGE_KEY: 'acme-storefront_cart_backup',
    RETRY_ATTEMPTS: 3,
    RETRY_DELAY: 1000,
    TIMEOUT: 10000
  };

  /**
   * Cart API Class
   */
  class CartAPI {
    constructor() {
      this.listeners = {};
      this.syncInProgress = false;
      this.offlineMode = false;
      
      // Initialize
      this.init();
    }

    /**
     * Initialize the Cart API
     */
    async init() {
      // Check if backend is reachable
      try {
        await this.checkBackendHealth();
        console.log('✅ [CartAPI] Backend connected');
      } catch (error) {
        console.warn('⚠️ [CartAPI] Backend unavailable, using offline mode');
        this.offlineMode = true;
      }

      // Sync localStorage with backend on init
      if (!this.offlineMode) {
        await this.syncWithBackend();
      }

      // Dispatch ready event
      window.dispatchEvent(new CustomEvent('cart:api-ready'));
    }

    /**
     * Get headers with auth token
     */
    getHeaders() {
      const headers = {
        'Content-Type': 'application/json'
      };
      const token = localStorage.getItem('alpine_auth_token');
      if (token) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      return headers;
    }

    /**
     * Check backend health
     */
    async checkBackendHealth(retrying = false) {
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 10000);

      try {
        const response = await fetch(`${CONFIG.API_BASE_URL}`, {
          method: 'GET',
          credentials: 'include',
          headers: this.getHeaders(),
          signal: controller.signal
        });
        clearTimeout(timeoutId);
        return response.ok;
      } catch (error) {
        clearTimeout(timeoutId);
        // This call and cart.html's own independent window.CartAPI.getCart()
        // call both hit CONFIG.API_BASE_URL within milliseconds of each
        // other on page load; the browser sometimes aborts one of the two
        // identical concurrent requests (net::ERR_ABORTED). That's transient,
        // not a real backend outage -- one retry avoids permanently flipping
        // offlineMode (and hiding a real server-side cart) over it.
        if (!retrying) {
          return this.checkBackendHealth(true);
        }
        console.error('❌ [CartAPI] Health check failed:', error);
        throw error;
      }
    }

    /**
     * Sync localStorage with backend
     */
    async syncWithBackend() {
      if (this.syncInProgress) return;
      this.syncInProgress = true;

      try {
        const backendCart = await this.fetchCartFromBackend();
        this.saveToLocalStorage(backendCart);
        this.emit('cart:synced', backendCart);
      } catch (error) {
        console.error('[CartAPI] Sync failed:', error);
      } finally {
        this.syncInProgress = false;
      }
    }

    /**
     * Fetch cart from backend
     */
    async fetchCartFromBackend() {
      const response = await fetch(`${CONFIG.API_BASE_URL}`, {
        method: 'GET',
        credentials: 'include',
        headers: this.getHeaders()
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      return data.cart || { items: [], total_items: 0, subtotal: 0 };
    }

    /**
     * Get current cart
     */
    async getCart() {
      if (this.offlineMode) {
        return this.getFromLocalStorage();
      }

      try {
        const cart = await this.fetchCartFromBackend();
        this.saveToLocalStorage(cart);
        return cart;
      } catch (error) {
        // init() calls checkBackendHealth() and this can both hit
        // CONFIG.API_BASE_URL within milliseconds of each other on page
        // load; the browser sometimes aborts one of the two identical
        // concurrent requests (net::ERR_ABORTED), which is transient, not
        // a real backend outage. One retry avoids treating that race as a
        // hard failure and permanently hiding a real server-side cart
        // behind an empty local fallback.
        try {
          const cart = await this.fetchCartFromBackend();
          this.saveToLocalStorage(cart);
          return cart;
        } catch (retryError) {
          console.warn('[CartAPI] Failed to fetch from backend, using local:', retryError);
          this.offlineMode = true;
          return this.getFromLocalStorage();
        }
      }
    }

    /**
     * Add item to cart
     */
    async addItem(product) {
      const quantity = (product && product.quantity) || 1;

      try {
        // Validate input
        if (!product || !product.id) {
          throw new Error('Invalid product data');
        }

        if (this.offlineMode) {
          return this.addItemLocal(product, quantity);
        }

        // Call backend API
        const response = await fetch(`${CONFIG.API_BASE_URL}/add`, {
          method: 'POST',
          credentials: 'include',
          headers: this.getHeaders(),
          body: JSON.stringify({
            product_id: product.id,
            quantity: quantity,
            variant_sku: product.variant_sku || null,  // Pass variant SKU
            variant_name: product.variant || null  // Pass variant display name
          })
        });

        if (!response.ok) {
          let errorData = null;
          try {
            errorData = await response.json();
          } catch (e) {
            // ignore JSON parse errors
          }

          // Keep local cart consistent with server on validation failures.
          try {
            const refreshedCart = await this.fetchCartFromBackend();
            this.saveToLocalStorage(refreshedCart);
            this.emit('cart:updated', refreshedCart);
          } catch (e) {
            // ignore refresh failures
          }

          const err = new Error((errorData && errorData.error) || 'Failed to add item');
          err.status = response.status;
          err.data = errorData;
          throw err;
        }

        const data = await response.json();
        const cart = data.cart;

        // Update localStorage backup
        this.saveToLocalStorage(cart);

        // Emit event
        this.emit('cart:updated', cart);
        this.emit('cart:item-added', { product, quantity, cart });

        return cart;
      } catch (error) {
        console.error('[CartAPI] Add item failed:', error);

        // If we got a server response, do not flip to offline mode.
        if (!this.offlineMode && (error && typeof error.status === 'number')) {
          throw error;
        }

        // Fallback to local storage only for network/transport failures.
        if (!this.offlineMode) {
          console.warn('[CartAPI] Falling back to offline mode');
          this.offlineMode = true;
          return this.addItemLocal(product, quantity);
        }

        throw error;
      }
    }

    /**
     * Add item to local storage (offline mode)
     */
    addItemLocal(product, quantity) {
      const cart = this.getFromLocalStorage();
      
      // Check if item exists
      const existingItemIndex = cart.items.findIndex(item => 
        item.product && item.product.id === product.id
      );

      if (existingItemIndex >= 0) {
        // Update quantity
        cart.items[existingItemIndex].quantity += quantity;
      } else {
        // Add new item
        cart.items.push({
          id: Date.now(), // Temporary ID
          product: product,
          quantity: quantity,
          price: product.price,
          total_price: product.price * quantity
        });
      }

      // Recalculate totals
      cart.total_items = cart.items.reduce((sum, item) => sum + item.quantity, 0);
      cart.subtotal = cart.items.reduce((sum, item) => sum + item.total_price, 0);

      this.saveToLocalStorage(cart);
      this.emit('cart:updated', cart);
      this.emit('cart:item-added', { product, quantity, cart });

      return cart;
    }

    /**
     * Update cart item quantity
     */
    async updateItem(itemId, quantity) {
      try {
        if (this.offlineMode) {
          return this.updateItemLocal(itemId, quantity);
        }

        const response = await fetch(`${CONFIG.API_BASE_URL}/update`, {
          method: 'PUT',
          credentials: 'include',
          headers: this.getHeaders(),
          body: JSON.stringify({
            item_id: itemId,
            quantity: quantity
          })
        });

        if (!response.ok) {
          let errorData = null;
          try {
            errorData = await response.json();
          } catch (e) {
            // ignore JSON parse errors
          }

          // Keep local cart consistent with server on validation failures.
          try {
            const refreshedCart = await this.fetchCartFromBackend();
            this.saveToLocalStorage(refreshedCart);
            this.emit('cart:updated', refreshedCart);
          } catch (e) {
            // If refresh fails, still surface the original error.
          }

          const err = new Error((errorData && errorData.error) || 'Failed to update item');
          err.status = response.status;
          err.data = errorData;
          throw err;
        }

        const data = await response.json();
        const cart = data.cart;

        this.saveToLocalStorage(cart);
        this.emit('cart:updated', cart);
        this.emit('cart:item-updated', { itemId, quantity, cart });

        return cart;
      } catch (error) {
        console.error('[CartAPI] Update item failed:', error);

        // Only fall back to offline mode for network/transport failures.
        // If we received a server response (status present), do not mutate local cart.
        if (!this.offlineMode && (error && typeof error.status === 'number')) {
          throw error;
        }

        if (!this.offlineMode) {
          this.offlineMode = true;
          return this.updateItemLocal(itemId, quantity);
        }

        throw error;
      }
    }

    /**
     * Update item in local storage
     */
    updateItemLocal(itemId, quantity) {
      const cart = this.getFromLocalStorage();

      const targetId = String(itemId);
      const itemIndex = cart.items.findIndex(item => {
        const candidates = [];
        if (item && item.id != null) candidates.push(String(item.id));
        if (item && item.item_id != null) candidates.push(String(item.item_id));
        return candidates.includes(targetId);
      });
      if (itemIndex < 0) {
        throw new Error('Item not found');
      }

      if (quantity <= 0) {
        // Remove item
        cart.items.splice(itemIndex, 1);
      } else {
        // Update quantity
        cart.items[itemIndex].quantity = quantity;
        cart.items[itemIndex].total_price = cart.items[itemIndex].price * quantity;
      }

      // Recalculate totals
      cart.total_items = cart.items.reduce((sum, item) => sum + item.quantity, 0);
      cart.subtotal = cart.items.reduce((sum, item) => sum + item.total_price, 0);

      this.saveToLocalStorage(cart);
      this.emit('cart:updated', cart);

      return cart;
    }

    /**
     * Remove item from cart
     */
    async removeItem(itemId) {
      try {
        if (this.offlineMode) {
          return this.updateItemLocal(itemId, 0);
        }

        const response = await fetch(`${CONFIG.API_BASE_URL}/remove/${itemId}`, {
          method: 'DELETE',
          credentials: 'include',
          headers: this.getHeaders()
        });

        // Handle 404 (Item already gone) as success
        if (response.status === 404) {
            console.warn('[CartAPI] Item not found on server, removing locally:', itemId);
            try {
                return this.updateItemLocal(itemId, 0);
            } catch (e) {
                // Item not found locally either, which is fine - it's gone.
                // Return current cart state
                const cart = this.getFromLocalStorage();
                this.emit('cart:updated', cart);
                this.emit('cart:item-removed', { itemId, cart });
                return cart;
            }
        }

        if (!response.ok) {
          let errorData = null;
          try {
            errorData = await response.json();
          } catch (e) {
            // ignore JSON parse errors
          }

          // Keep local cart consistent with server on validation failures.
          try {
            const refreshedCart = await this.fetchCartFromBackend();
            this.saveToLocalStorage(refreshedCart);
            this.emit('cart:updated', refreshedCart);
          } catch (e) {
            // If refresh fails, still surface the original error.
          }

          const err = new Error((errorData && errorData.error) || 'Failed to remove item');
          err.status = response.status;
          err.data = errorData;
          throw err;
        }

        const data = await response.json();
        const cart = data.cart;

        this.saveToLocalStorage(cart);
        this.emit('cart:updated', cart);
        this.emit('cart:item-removed', { itemId, cart });

        return cart;
      } catch (error) {
        console.error('[CartAPI] Remove item failed:', error);

        // If we got a server response, do not mutate local cart.
        if (!this.offlineMode && (error && typeof error.status === 'number')) {
          throw error;
        }

        if (!this.offlineMode) {
          // Network/transport failure fallback only.
          this.offlineMode = true;
          return this.updateItemLocal(itemId, 0);
        }

        throw error;
      }
    }

    /**
     * Clear entire cart
     */
    async clearCart() {
      try {
        if (this.offlineMode) {
          return this.clearCartLocal();
        }

        const response = await fetch(`${CONFIG.API_BASE_URL}/clear`, {
          method: 'DELETE',
          credentials: 'include',
          headers: this.getHeaders()
        });

        if (!response.ok) {
          const errorData = await response.json();
          throw new Error(errorData.error || 'Failed to clear cart');
        }

        const data = await response.json();
        const cart = data.cart;

        this.saveToLocalStorage(cart);
        this.emit('cart:updated', cart);
        this.emit('cart:cleared', cart);

        return cart;
      } catch (error) {
        console.error('[CartAPI] Clear cart failed:', error);
        
        if (!this.offlineMode) {
          this.offlineMode = true;
          return this.clearCartLocal();
        }
        
        throw error;
      }
    }

    /**
     * Clear cart in local storage
     */
    clearCartLocal() {
      const cart = { items: [], total_items: 0, subtotal: 0 };
      this.saveToLocalStorage(cart);
      this.emit('cart:updated', cart);
      this.emit('cart:cleared', cart);
      return cart;
    }

    /**
     * Get cart count (total items)
     */
    async getCartCount() {
      const cart = await this.getCart();
      return cart.total_items || 0;
    }

    /**
     * Event listener management
     */
    on(event, callback) {
      if (!this.listeners[event]) {
        this.listeners[event] = [];
      }
      this.listeners[event].push(callback);
    }

    off(event, callback) {
      if (!this.listeners[event]) return;
      this.listeners[event] = this.listeners[event].filter(cb => cb !== callback);
    }

    emit(event, data) {
      if (!this.listeners[event]) return;
      this.listeners[event].forEach(callback => {
        try {
          callback(data);
        } catch (error) {
          console.error(`[CartAPI] Listener error for ${event}:`, error);
        }
      });

      // Also dispatch DOM event
      window.dispatchEvent(new CustomEvent(event, { detail: data }));
    }

    /**
     * Local Storage helpers
     */
    saveToLocalStorage(cart) {
      try {
        localStorage.setItem(CONFIG.STORAGE_KEY, JSON.stringify(cart));
      } catch (error) {
        console.error('[CartAPI] Failed to save to localStorage:', error);
      }
    }

    getFromLocalStorage() {
      try {
        const stored = localStorage.getItem(CONFIG.STORAGE_KEY);
        if (stored) {
          return JSON.parse(stored);
        }
      } catch (error) {
        console.error('[CartAPI] Failed to read from localStorage:', error);
      }
      
      return { items: [], total_items: 0, subtotal: 0 };
    }

    /**
     * Utility: Format currency
     */
    formatCurrency(amount) {
      return '₹' + parseFloat(amount || 0).toFixed(2);
    }

    /**
     * Utility: Show toast notification
     */
    showToast(message, type = 'success') {
      // Dispatch event for page to handle
      this.emit('cart:toast', { message, type });
      
      // Also try to use any existing toast system
      if (window.Acme StorefrontCart && window.Acme StorefrontCart.showToast) {
        window.Acme StorefrontCart.showToast(message, type);
      } else if (window.showNotification) {
        window.showNotification(message, type);
      } else {
        console.log(`[${type.toUpperCase()}] ${message}`);
      }
    }
  }

  // Create and expose global instance
  window.CartAPI = new CartAPI();

  // Also expose as module if needed
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = CartAPI;
  }

  console.log('✅ [CartAPI] Loaded successfully');
})();
