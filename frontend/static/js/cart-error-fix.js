/**
 * Cart Error Fix - Safety wrapper for alpine API calls
 * This prevents console errors when alpine API hasn't loaded yet
 */
(function() {
    'use strict';
    
    // Track if we've already initialized
    if (window.__CART_ERROR_FIX_LOADED__) {
        return;
    }
    window.__CART_ERROR_FIX_LOADED__ = true;
    
    // Safe wrapper for alpineAPI calls
    window.safeAlpineCall = function(callback, fallback) {
        try {
            if (typeof window.alpineAPI !== 'undefined' && window.alpineAPI !== null) {
                return callback(window.alpineAPI);
            } else {
                console.warn('[Cart] Alpine API not available yet');
                if (fallback) {
                    return fallback();
                }
                return null;
            }
        } catch (error) {
            console.error('[Cart] Alpine API Error:', error);
            if (fallback) {
                return fallback();
            }
            return null;
        }
    };
    
    // Safe currency formatter fallback
    window.safeFormatCurrency = function(amount) {
        return window.safeAlpineCall(
            function(api) {
                return api.formatCurrency(amount);
            },
            function() {
                // Fallback formatter
                return '₹' + Number(amount || 0).toFixed(2);
            }
        );
    };
    
    // Safe notification fallback
    window.safeShowNotification = function(message, type) {
        return window.safeAlpineCall(
            function(api) {
                return api.showNotification(message, type || 'info');
            },
            function() {
                // Fallback notification
                console.log('[Notification]', type || 'info', ':', message);
                alert(message);
            }
        );
    };
    
    // Safe add to cart
    window.safeAddToCart = function(productId, quantity) {
        return window.safeAlpineCall(
            function(api) {
                return api.addToCart(productId, quantity || 1);
            },
            function() {
                // Fallback
                console.log('[Cart] Would add product', productId, 'qty:', quantity);
                return Promise.reject(new Error('Cart system not available'));
            }
        );
    };
    
    // Safe API request
    window.safeAPIRequest = function(url, options) {
        return window.safeAlpineCall(
            function(api) {
                return api.request(url, options);
            },
            function() {
                // Fallback
                console.log('[API] Would call', url, options);
                return Promise.reject(new Error('API system not available'));
            }
        );
    };
    
    // Wait for alpine API to load with timeout
    var checkInterval;
    var checkTimeout;
    var checkCount = 0;
    var maxChecks = 50; // 5 seconds max (50 * 100ms)
    
    function checkAlpineAPI() {
        checkCount++;
        
        if (typeof window.alpineAPI !== 'undefined') {
            clearInterval(checkInterval);
            clearTimeout(checkTimeout);
            console.log('✅ [Cart] Alpine API loaded successfully after', checkCount * 100, 'ms');
            
            // Dispatch ready events (compatibility)
            var eventDetail = { loadedAt: Date.now() };
            try {
                window.dispatchEvent(new CustomEvent('alpine:api-ready', { detail: eventDetail }));
            } catch (e) { /* ignore */ }
            try {
                window.dispatchEvent(new CustomEvent('alpine:apiReady', { detail: eventDetail }));
            } catch (e) { /* ignore */ }
            try {
                window.dispatchEvent(new CustomEvent('alpine:apiReady')); // older listeners
            } catch (e) { /* ignore */ }
            return;
        }
        
        if (checkCount >= maxChecks) {
            clearInterval(checkInterval);
            console.error('❌ [Cart] Alpine API failed to load within timeout');
            
            // Dispatch error event
            window.dispatchEvent(new CustomEvent('alpine:api-error', {
                detail: { message: 'Alpine API failed to load' }
            }));
        }
    }
    
    // Start checking when DOM is ready
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', function() {
            checkInterval = setInterval(checkAlpineAPI, 100);
            checkTimeout = setTimeout(function() {
                clearInterval(checkInterval);
            }, 5000);
        });
    } else {
        checkInterval = setInterval(checkAlpineAPI, 100);
        checkTimeout = setTimeout(function() {
            clearInterval(checkInterval);
        }, 5000);
    }
    
    // Global error handler to catch and log all errors
    window.addEventListener('error', function(e) {
        if (e.filename && e.filename.includes('alpine-api.js')) {
            console.error('❌ [Alpine API] Script Error:', e.message, 'at', e.lineno + ':' + e.colno);
        }
    });
    
    // Catch unhandled promise rejections
    window.addEventListener('unhandledrejection', function(e) {
        console.error('❌ [Cart] Unhandled Promise Rejection:', e.reason);
    });
    
    console.log('✅ [Cart] Error fix script loaded');
    
})();
