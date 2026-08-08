/**
 * ========================================
 * ACME STOREFRONT GOODS - STANDALONE CART SYSTEM
 * ========================================
 * 
 * Zero dependencies. Pure vanilla JavaScript.
 * Complete error handling. localStorage persistence.
 * 
 * Version: 2.0.0
 * Author: Acme Storefront Development Team
 * Date: October 2025
 */

(function(window) {
    'use strict';

    // Prevent double initialization
    if (window.Acme StorefrontCart) {
        console.warn('[Cart] Already initialized');
        return;
    }

    /**
     * Currency formatter
     */
    function formatCurrency(amount) {
        try {
            const num = parseFloat(amount) || 0;
            return '₹' + num.toFixed(2);
        } catch (error) {
            console.error('[Cart] Currency format error:', error);
            return '₹0.00';
        }
    }

    /**
     * Toast notification system
     */
    function showToast(message, type) {
        type = type || 'info';
        
        try {
            let toast = document.getElementById('cart-toast');
            
            if (!toast) {
                toast = document.createElement('div');
                toast.id = 'cart-toast';
                toast.style.cssText = `
                    position: fixed;
                    top: 20px;
                    right: 20px;
                    min-width: 300px;
                    padding: 16px 24px;
                    border-radius: 8px;
                    color: white;
                    font-family: 'Inter', sans-serif;
                    font-size: 14px;
                    font-weight: 500;
                    box-shadow: 0 4px 12px rgba(0,0,0,0.15);
                    z-index: 10000;
                    opacity: 0;
                    transform: translateX(400px);
                    transition: all 0.3s ease;
                    pointer-events: none;
                `;
                document.body.appendChild(toast);
            }

            // Set color based on type
            const colors = {
                success: '#27ae60',
                error: '#e74c3c',
                warning: '#f39c12',
                info: '#3498db'
            };
            toast.style.backgroundColor = colors[type] || colors.info;

            // Show message
            toast.textContent = message;
            toast.style.opacity = '1';
            toast.style.transform = 'translateX(0)';
            toast.style.pointerEvents = 'auto';

            // Auto hide
            setTimeout(function() {
                toast.style.opacity = '0';
                toast.style.transform = 'translateX(400px)';
                toast.style.pointerEvents = 'none';
            }, 3000);
        } catch (error) {
            console.error('[Cart] Toast error:', error);
            // Fallback to alert
            alert(message);
        }
    }

    /**
     * Main Cart Class
     */
    class CartSystem {
        constructor() {
            this.items = [];
            this.storageKey = 'acme-storefront_cart';
            this.taxRate = 0.08; // 8%
            this.promoCode = null;
            this.promoDiscount = 0;
            this.listeners = {};
            
            this.init();
        }

        init() {
            try {
                this.loadFromStorage();
                console.log('✅ [Cart] System initialized successfully');
            } catch (error) {
                console.error('❌ [Cart] Init error:', error);
                this.items = [];
            }
        }

        /**
         * Load cart from localStorage
         */
        loadFromStorage() {
            try {
                const stored = localStorage.getItem(this.storageKey);
                if (stored) {
                    const data = JSON.parse(stored);
                    this.items = data.items || [];
                    this.promoCode = data.promoCode || null;
                    this.promoDiscount = data.promoDiscount || 0;
                }
            } catch (error) {
                console.error('[Cart] Storage load error:', error);
                this.items = [];
            }
        }

        /**
         * Save cart to localStorage
         */
        saveToStorage() {
            try {
                const data = {
                    items: this.items,
                    promoCode: this.promoCode,
                    promoDiscount: this.promoDiscount,
                    savedAt: new Date().toISOString()
                };
                localStorage.setItem(this.storageKey, JSON.stringify(data));
                this.emit('cart:updated', this.getSummary());
            } catch (error) {
                console.error('[Cart] Storage save error:', error);
            }
        }

        /**
         * Get cart item by SKU
         */
        getItem(sku) {
            return this.items.find(function(item) {
                return item.sku === sku;
            });
        }

        /**
         * Add item to cart
         */
        addItem(item) {
            try {
                const existing = this.getItem(item.sku);
                
                if (existing) {
                    existing.quantity += (item.quantity || 1);
                } else {
                    this.items.push({
                        sku: item.sku,
                        name: item.name,
                        price: parseFloat(item.price) || 0,
                        quantity: item.quantity || 1,
                        image: item.image || '🛍️',
                        addedAt: new Date().toISOString()
                    });
                }

                this.saveToStorage();
                showToast('Added to cart: ' + item.name, 'success');
                return true;
            } catch (error) {
                console.error('[Cart] Add item error:', error);
                showToast('Failed to add item', 'error');
                return false;
            }
        }

        /**
         * Update item quantity
         */
        updateQuantity(sku, quantity) {
            try {
                const item = this.getItem(sku);
                if (item) {
                    item.quantity = Math.max(1, parseInt(quantity) || 1);
                    this.saveToStorage();
                    return true;
                }
                return false;
            } catch (error) {
                console.error('[Cart] Update quantity error:', error);
                return false;
            }
        }

        /**
         * Remove item from cart
         */
        removeItem(sku) {
            try {
                const index = this.items.findIndex(function(item) {
                    return item.sku === sku;
                });
                
                if (index > -1) {
                    const item = this.items[index];
                    this.items.splice(index, 1);
                    this.saveToStorage();
                    showToast('Removed: ' + item.name, 'info');
                    return true;
                }
                return false;
            } catch (error) {
                console.error('[Cart] Remove item error:', error);
                return false;
            }
        }

        /**
         * Clear cart
         */
        clear() {
            try {
                this.items = [];
                this.promoCode = null;
                this.promoDiscount = 0;
                this.saveToStorage();
                showToast('Cart cleared', 'info');
            } catch (error) {
                console.error('[Cart] Clear error:', error);
            }
        }

        /**
         * Apply promo code
         */
        applyPromo(code) {
            const promoCodes = {
                'WELCOME10': 0.10,
                'SWEET15': 0.15,
                'GOLD20': 0.20,
                'WELCOME25': 0.25
            };

            const upperCode = (code || '').toUpperCase().trim();
            
            if (promoCodes[upperCode]) {
                this.promoCode = upperCode;
                this.promoDiscount = promoCodes[upperCode];
                this.saveToStorage();
                showToast('Promo code applied: ' + Math.round(this.promoDiscount * 100) + '% off!', 'success');
                return true;
            }

            showToast('Invalid promo code', 'error');
            return false;
        }

        /**
         * Remove promo code
         */
        removePromo() {
            this.promoCode = null;
            this.promoDiscount = 0;
            this.saveToStorage();
        }

        /**
         * Calculate subtotal
         */
        getSubtotal() {
            return this.items.reduce(function(sum, item) {
                return sum + (item.price * item.quantity);
            }, 0);
        }

        /**
         * Calculate bulk discount (5+ items)
         */
        getBulkDiscount() {
            const totalItems = this.items.reduce(function(sum, item) {
                return sum + item.quantity;
            }, 0);

            if (totalItems >= 5) {
                return this.getSubtotal() * 0.05; // 5% discount
            }
            return 0;
        }

        /**
         * Calculate tax
         */
        getTax() {
            const subtotal = this.getSubtotal();
            const bulkDiscount = this.getBulkDiscount();
            const afterBulk = subtotal - bulkDiscount;
            return afterBulk * this.taxRate;
        }

        /**
         * Calculate promo discount amount
         */
        getPromoDiscountAmount() {
            const subtotal = this.getSubtotal();
            const bulkDiscount = this.getBulkDiscount();
            const afterBulk = subtotal - bulkDiscount;
            return afterBulk * this.promoDiscount;
        }

        /**
         * Calculate total
         */
        getTotal() {
            const subtotal = this.getSubtotal();
            const bulkDiscount = this.getBulkDiscount();
            const tax = this.getTax();
            const promoDiscount = this.getPromoDiscountAmount();
            return subtotal - bulkDiscount + tax - promoDiscount;
        }

        /**
         * Get cart summary
         */
        getSummary() {
            const totalItems = this.items.reduce(function(sum, item) {
                return sum + item.quantity;
            }, 0);

            return {
                items: this.items,
                itemCount: totalItems,
                subtotal: this.getSubtotal(),
                bulkDiscount: this.getBulkDiscount(),
                tax: this.getTax(),
                promoCode: this.promoCode,
                promoDiscount: this.getPromoDiscountAmount(),
                total: this.getTotal()
            };
        }

        /**
         * Event system
         */
        on(event, callback) {
            if (!this.listeners[event]) {
                this.listeners[event] = [];
            }
            this.listeners[event].push(callback);
        }

        emit(event, data) {
            if (this.listeners[event]) {
                this.listeners[event].forEach(function(callback) {
                    try {
                        callback(data);
                    } catch (error) {
                        console.error('[Cart] Event callback error:', error);
                    }
                });
            }
        }
    }

    /**
     * Global API
     */
    const cart = new CartSystem();

    window.Acme StorefrontCart = {
        // Core methods
        addItem: function(item) { return cart.addItem(item); },
        updateQuantity: function(sku, qty) { return cart.updateQuantity(sku, qty); },
        removeItem: function(sku) { return cart.removeItem(sku); },
        clear: function() { return cart.clear(); },
        
        // Promo
        applyPromo: function(code) { return cart.applyPromo(code); },
        removePromo: function() { return cart.removePromo(); },
        
        // Getters
        getItems: function() { return cart.items; },
        getSummary: function() { return cart.getSummary(); },
        getTotal: function() { return cart.getTotal(); },
        
        // Events
        on: function(event, callback) { return cart.on(event, callback); },
        
        // Utils
        formatCurrency: formatCurrency,
        showToast: showToast,
        
        // Info
        version: '2.0.0',
        initialized: true
    };

    // Dispatch ready event
    try {
        window.dispatchEvent(new CustomEvent('acme-storefront:cart-ready', {
            detail: { version: '2.0.0' }
        }));
    } catch (e) {
        console.warn('[Cart] Event dispatch error:', e);
    }

    console.log('✅ [Cart] Acme Storefront Cart System v2.0.0 loaded');

})(window);
