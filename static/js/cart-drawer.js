/**
 * ECOMOM HONEY - CART DRAWER
 * Beautiful sliding cart panel with database integration
 * Version 1.0.0
 */

(function() {
  'use strict';

  /**
   * Cart Drawer Class
   */
  class CartDrawer {
    constructor() {
      this.isOpen = false;
      this.cart = null;
      this.drawer = null;
      this.overlay = null;
      
      this.init();
    }

    /**
     * Initialize the cart drawer
     */
    async init() {
      try {
        // Wait for CartAPI to be ready
        if (!window.CartAPI) {
          console.log('[CartDrawer] Waiting for CartAPI...');
          await new Promise(resolve => {
            const timeout = setTimeout(() => {
              console.error('[CartDrawer] CartAPI timeout');
              resolve();
            }, 12000);
            
            window.addEventListener('cart:api-ready', () => {
              clearTimeout(timeout);
              resolve();
            }, { once: true });
          });
        }

        // Create drawer HTML structure
        this.createDrawerHTML();
        
        // Get references
        this.drawer = document.getElementById('cartDrawer');
        this.overlay = document.getElementById('cartDrawerOverlay');
        
        if (!this.drawer || !this.overlay) {
          console.error('[CartDrawer] Failed to create drawer elements');
          return;
        }

        // Attach event listeners
        this.attachEventListeners();
        
        // Listen for cart updates
        window.addEventListener('cart:updated', (event) => {
          console.log('[CartDrawer] Received cart:updated event', event.detail);
          this.cart = event.detail;
          if (this.isOpen) {
            this.renderCart(this.cart);
          }
          this.updateCartBadge();
        });

        window.addEventListener('cart:item-added', (event) => {
          console.log('[CartDrawer] Received cart:item-added event', event.detail);
          this.cart = event.detail.cart;
          this.open();
          this.renderCart(this.cart);
        });

        // Load initial cart (with timeout and graceful fallback)
        if (window.CartAPI) {
          try {
            this.cart = await this.promiseWithTimeout(window.CartAPI.getCart(), 4000);
          } catch (err) {
            console.warn('[CartDrawer] getCart timeout/error, falling back to local:', err);
            try {
              this.cart = await window.CartAPI.getCart(); // attempt again without timeout to allow offline mode to return
            } catch (err2) {
              console.error('[CartDrawer] Failed to load cart from API; using local storage or empty cart', err2);
              // Best-effort fallback: set empty cart if we have nothing
              this.cart = { items: [], total_items: 0, subtotal: 0 };
            }
          }
          this.updateCartBadge();
        }

        console.log('✅ [CartDrawer] Initialized successfully');
      } catch (error) {
        console.error('[CartDrawer] Initialization error:', error);
      }
    }

    /**
     * Create the drawer HTML structure
     */
    createDrawerHTML() {
      // Check if drawer already exists
      if (document.getElementById('cartDrawer')) {
        return;
      }

      const drawerHTML = `
        <!-- Cart Drawer Overlay -->
        <div class="cart-drawer-overlay" id="cartDrawerOverlay"></div>

        <!-- Cart Drawer -->
        <div class="cart-drawer" id="cartDrawer">
          <!-- Header -->
          <div class="cart-drawer-header">
            <div class="cart-drawer-title">
              <span class="cart-icon">🛒</span>
              <h3>Your Cart</h3>
            </div>
            <div class="cart-drawer-actions">
              <button class="cart-close-btn" id="cartCloseBtn" aria-label="Close cart">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <line x1="18" y1="6" x2="6" y2="18"></line>
                  <line x1="6" y1="6" x2="18" y2="18"></line>
                </svg>
              </button>
            </div>
          </div>

          <!-- Body -->
          <div class="cart-drawer-body" id="cartDrawerBody">
            <div class="cart-drawer-loading">
              <div class="loading-spinner">🍯</div>
              <p>Loading your cart...</p>
            </div>
          </div>

          <!-- Footer -->
          <div class="cart-drawer-footer" id="cartDrawerFooter">
            <div class="cart-drawer-totals">
              <div class="cart-subtotal-row">
                <span>Subtotal</span>
                <span id="drawerSubtotal">₹0.00</span>
              </div>
              <div class="cart-total-row">
                <span>Total</span>
                <span id="drawerTotal">₹0.00</span>
              </div>
            </div>
            <button class="cart-checkout-btn" id="drawerCheckoutBtn">
              🔒 Secure Checkout
            </button>
            <button class="cart-view-full-btn" id="drawerViewFullBtn">
              View Full Cart
            </button>
          </div>
        </div>
      `;

      document.body.insertAdjacentHTML('beforeend', drawerHTML);
    }

    /**
     * Attach event listeners
     */
    attachEventListeners() {
      // Close button
      const closeBtn = document.getElementById('cartCloseBtn');
      if (closeBtn) {
        closeBtn.addEventListener('click', () => this.close());
      }

      // Overlay click to close
      if (this.overlay) {
        this.overlay.addEventListener('click', () => this.close());
      }

      // Escape key to close
      document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && this.isOpen) {
          this.close();
        }
      });

      // View full cart button
      const viewFullBtn = document.getElementById('drawerViewFullBtn');
      if (viewFullBtn) {
        viewFullBtn.addEventListener('click', () => {
          window.location.href = '/cart.html';
        });
      }

      // Checkout button
      const checkoutBtn = document.getElementById('drawerCheckoutBtn');
      if (checkoutBtn) {
        checkoutBtn.addEventListener('click', () => {
          this.proceedToCheckout();
        });
      }

      // Listen for cart icon clicks
      document.addEventListener('click', (e) => {
        const cartIcon = e.target.closest('.cart-icon, [data-cart-trigger]');
        if (cartIcon) {
          e.preventDefault();
          this.toggle();
        }
      });
    }

    /**
     * Open the drawer
     */
    open() {
      if (!this.drawer || !this.overlay) return;
      
      this.isOpen = true;
      this.overlay.classList.add('active');
      this.drawer.classList.add('open');
      document.body.style.overflow = 'hidden';
      
      // Attempt to sync from localStorage immediately to ensure fresh data
      try {
          const stored = localStorage.getItem('ecomom_cart_backup');
          if (stored) {
              const parsed = JSON.parse(stored);
              // Update if we don't have a cart or if stored seems valid
              if (parsed && Array.isArray(parsed.items)) {
                  console.log('[CartDrawer] Synced from localStorage on open');
                  this.cart = parsed;
              }
          }
      } catch(e) { console.warn('[CartDrawer] LocalStorage sync failed', e); }

      // Render cart if we have data
      if (this.cart) {
        this.renderCart(this.cart);
      } else if (window.CartAPI) {
        // Load cart data but timeout if the backend doesn't respond quickly
        this.promiseWithTimeout(window.CartAPI.getCart(), 4000)
          .then(cart => {
            this.cart = cart;
            this.renderCart(cart);
          })
          .catch(async (err) => {
            console.warn('[CartDrawer] getCart timed out or failed on open:', err);
            // Try a best-effort fallback to local storage
            try {
              const cart = await window.CartAPI.getCart();
              this.cart = cart;
              this.renderCart(cart);
            } catch (err2) {
              console.error('[CartDrawer] Failed to load cart on open, showing empty state', err2);
              this.cart = { items: [], total_items: 0, subtotal: 0 };
              this.renderCart(this.cart);
            }
          });
      }
    }

    // Small utility to add a timeout to promises
    promiseWithTimeout(promise, ms = 3000) {
      let timeout;
      const timeoutPromise = new Promise((_, reject) => {
        timeout = setTimeout(() => reject(new Error('Timeout')), ms);
      });
      return Promise.race([promise, timeoutPromise]).finally(() => clearTimeout(timeout));
    }

    /**
     * Close the drawer
     */
    close() {
      if (!this.drawer || !this.overlay) return;
      
      this.isOpen = false;
      this.overlay.classList.remove('active');
      this.drawer.classList.remove('open');
      document.body.style.overflow = '';
    }

    /**
     * Toggle the drawer
     */
    toggle() {
      if (this.isOpen) {
        this.close();
      } else {
        this.open();
      }
    }

    /**
     * Render cart items
     */
    renderCart(cart) {
      console.log('[CartDrawer] Rendering cart:', cart);
      const body = this.drawer.querySelector('.cart-drawer-body');
      if (!body) return;

      if (!cart || !cart.items || cart.items.length === 0) {
        body.innerHTML = this.renderEmptyCart();
        this.updateTotals(cart);
        return;
      }

      let html = '<div class="cart-drawer-items">';
      
      cart.items.forEach(item => {
        // Handle both nested product object and flat item structure
        const product = item.product || item;
        const placeholderImg = '🍯';
        // Check both locations for image
        const imageUrl = product.image_url || product.image || item.image || null;
        const itemPrice = parseFloat(item.price || product.price || 0);
        const itemQty = parseInt(item.quantity || 1);
        const totalPrice = parseFloat(item.total_price || (itemPrice * itemQty));
        const variantName = item.variant_name || null;  // Get stored variant name

        html += `
          <div class="cart-drawer-item" data-item-id="${item.id}">
            <div class="item-image-wrapper">
              ${imageUrl ? 
                `<img src="${imageUrl}" alt="${product.name || 'Product'}" class="item-image" 
                     onerror="this.style.display='none';this.nextElementSibling.style.display='block';">
                 <div class="item-image-fallback" style="display:none">${placeholderImg}</div>` : 
                `<div class="item-image-fallback">${placeholderImg}</div>`
              }
            </div>
            <div class="item-info">
              <h4 class="item-name">${product.name || 'Product'}</h4>
              ${this.getVariantDisplay(product, itemPrice, variantName)}
              <p class="item-price">₹${itemPrice.toFixed(2)}</p>
              <div class="item-qty-controls">
                <button class="qty-btn qty-decrease" data-item-id="${item.id}" aria-label="Decrease quantity">−</button>
                <span class="qty-display">${itemQty}</span>
                <button class="qty-btn qty-increase" data-item-id="${item.id}" aria-label="Increase quantity">+</button>
              </div>
            </div>
            <div class="item-actions">
              <div class="item-total">₹${totalPrice.toFixed(2)}</div>
              <button class="item-remove-btn" data-item-id="${item.id}" aria-label="Remove item">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <line x1="18" y1="6" x2="6" y2="18"></line>
                  <line x1="6" y1="6" x2="18" y2="18"></line>
                </svg>
              </button>
            </div>
          </div>
        `;
      });

      html += '</div>';
      body.innerHTML = html;

      // Attach item event listeners
      this.attachItemListeners();
      
      // Update totals
      this.updateTotals(cart);
    }

    /**
     * Render empty cart state
     */
    renderEmptyCart() {
      return `
        <div class="cart-drawer-empty">
          <div class="empty-icon">🛒</div>
          <h3>Your cart is empty</h3>
          <p>Add some delicious honey to get started!</p>
          <button class="continue-shopping-btn" onclick="window.location.href='/'">
            Continue Shopping
          </button>
        </div>
      `;
    }

    /**
     * Get variant display text (weight/size) based on actual selected variant
     */
    getVariantDisplay(product, itemPrice, variantName) {
      // PRIORITY 1: Use the stored variant_name from cart item (most reliable)
      if (variantName) {
        return `<p class="item-variant">Selected Weight: ${variantName}</p>`;
      }
      
      // PRIORITY 2: Match the variant by price (fallback for old cart items)
      if (product.variants && product.variants.length > 0) {
        // Find the variant that matches the item's price
        const matchedVariant = product.variants.find(v => 
          Math.abs(parseFloat(v.price) - parseFloat(itemPrice)) < 0.01
        );
        
        if (matchedVariant && matchedVariant.weight) {
          const weightInG = parseFloat(matchedVariant.weight);
          if (weightInG >= 1000) {
            return `<p class="item-variant">Selected Weight: ${(weightInG / 1000).toFixed(1)}kg</p>`;
          } else {
            return `<p class="item-variant">Selected Weight: ${weightInG}g</p>`;
          }
        }
      }
      
      // PRIORITY 3: Use default variant
      if (product.default_variant && product.default_variant.weight) {
        const weightInG = parseFloat(product.default_variant.weight);
        if (weightInG >= 1000) {
          return `<p class="item-variant">Selected Weight: ${(weightInG / 1000).toFixed(1)}kg</p>`;
        } else {
          return `<p class="item-variant">Selected Weight: ${weightInG}g</p>`;
        }
      }
      
      // PRIORITY 4: Use product weight
      if (product.weight) {
        const weightInG = parseFloat(product.weight);
        if (weightInG >= 1000) {
          return `<p class="item-variant">Selected Weight: ${(weightInG / 1000).toFixed(1)}kg</p>`;
        } else {
          return `<p class="item-variant">Selected Weight: ${weightInG}g</p>`;
        }
      }
      
      return ''; // No variant info available
    }

    /**
     * Attach item-specific event listeners
     */
    attachItemListeners() {
      // Quantity decrease
      document.querySelectorAll('.qty-decrease').forEach(btn => {
        btn.addEventListener('click', async (e) => {
          const itemId = parseInt(btn.dataset.itemId);
          await this.decreaseQuantity(itemId);
        });
      });

      // Quantity increase
      document.querySelectorAll('.qty-increase').forEach(btn => {
        btn.addEventListener('click', async (e) => {
          const itemId = parseInt(btn.dataset.itemId);
          await this.increaseQuantity(itemId);
        });
      });

      // Remove item
      document.querySelectorAll('.item-remove-btn').forEach(btn => {
        btn.addEventListener('click', async (e) => {
          const itemId = parseInt(btn.dataset.itemId);
          await this.removeItem(itemId);
        });
      });
    }

    /**
     * Increase item quantity
     */
    async increaseQuantity(itemId) {
      try {
        if (!window.CartAPI) return;
        
        const item = this.cart.items.find(i => i.id === itemId);
        if (!item) return;
        
        const newQty = item.quantity + 1;
        this.cart = await window.CartAPI.updateItem(itemId, newQty);
        this.renderCart(this.cart);
        this.showToast('Quantity updated!');
      } catch (error) {
        console.error('[CartDrawer] Failed to increase quantity:', error);
        this.showToast('Failed to update quantity', 'error');
      }
    }

    /**
     * Decrease item quantity
     */
    async decreaseQuantity(itemId) {
      try {
        if (!window.CartAPI) return;
        
        const item = this.cart.items.find(i => i.id === itemId);
        if (!item) return;
        
        // If quantity is 1, remove the item
        if (item.quantity <= 1) {
            await this.removeItem(itemId);
            return;
        }
        
        const newQty = item.quantity - 1;
        this.cart = await window.CartAPI.updateItem(itemId, newQty);
        this.renderCart(this.cart);
        this.showToast('Quantity updated!');
      } catch (error) {
        console.error('[CartDrawer] Failed to decrease quantity:', error);
        this.showToast('Failed to update quantity', 'error');
      }
    }

    /**
     * Remove item from cart
     */
    async removeItem(itemId) {
      try {
        if (!window.CartAPI) return;
        
        this.cart = await window.CartAPI.removeItem(itemId);
        this.renderCart(this.cart);
        this.showToast('Item removed from cart', 'info');
      } catch (error) {
        console.error('[CartDrawer] Failed to remove item:', error);
        this.showToast('Failed to remove item', 'error');
      }
    }

    /**
     * Update cart totals in footer
     */
    updateTotals(cart) {
      const subtotal = cart?.subtotal || 0;
      const tax = subtotal * 0.08;
      const total = subtotal + tax;

      const subtotalEl = document.getElementById('drawerSubtotal');
      const totalEl = document.getElementById('drawerTotal');

      if (subtotalEl) subtotalEl.textContent = `₹${subtotal.toFixed(2)}`;
      if (totalEl) totalEl.textContent = `₹${total.toFixed(2)}`;
    }

    /**
     * Update cart badge on page
     */
    updateCartBadge() {
      const totalItems = this.cart?.total_items || 0;
      
      document.querySelectorAll('.cart-count, [data-cart-count]').forEach(badge => {
        badge.textContent = totalItems;
        badge.style.display = totalItems > 0 ? 'flex' : 'none';
      });
    }

    /**
     * Proceed to checkout
     */
    proceedToCheckout() {
      if (!this.cart || !this.cart.items || this.cart.items.length === 0) {
        this.showToast('Your cart is empty', 'error');
        return;
      }
      
      // Redirect to new beautiful cart page
      window.location.href = '/cart.html';
    }

    /**
     * Show toast notification
     */
    showToast(message, type = 'success') {
      // Try to use existing toast systems
      if (window.CartAPI && window.CartAPI.showToast) {
        window.CartAPI.showToast(message, type);
      } else if (window.showToast) {
        window.showToast(message, type);
      } else {
        console.log(`[${type.toUpperCase()}] ${message}`);
        
        // Create a simple toast if nothing exists
        const toast = document.createElement('div');
        toast.className = `cart-drawer-toast ${type}`;
        toast.textContent = message;
        toast.style.cssText = `
          position: fixed;
          top: 20px;
          right: 20px;
          background: ${type === 'error' ? '#e74c3c' : type === 'info' ? '#3498db' : '#27ae60'};
          color: white;
          padding: 1rem 1.5rem;
          border-radius: 8px;
          box-shadow: 0 4px 12px rgba(0,0,0,0.15);
          z-index: 10000;
          animation: slideIn 0.3s ease;
        `;
        
        document.body.appendChild(toast);
        
        setTimeout(() => {
          toast.style.animation = 'slideOut 0.3s ease';
          setTimeout(() => toast.remove(), 300);
        }, 3000);
      }
    }
  }

  // Expose class globally
  window.CartDrawer = CartDrawer;

  // Initialize when DOM is ready
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
      if (!window.cartDrawer) window.cartDrawer = new CartDrawer();
    });
  } else {
    if (!window.cartDrawer) window.cartDrawer = new CartDrawer();
  }

  console.log('✅ [CartDrawer] Script loaded');
})();
