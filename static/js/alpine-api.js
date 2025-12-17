// Lightweight shim for alpine-api.js
// Purpose: avoid console 404s for pages that include /static/js/alpine-api.js
// CART INTERCEPTION DISABLED - Real backend is now active!
// Carousel shim kept for landing page compatibility
(function () {
  if (window.__ALPINE_API_SHIM_LOADED__) return;
  window.__ALPINE_API_SHIM_LOADED__ = true;

  const originalFetch = window.fetch.bind(window);

  function isCarouselUrl(url) {
    try {
      // handle Request objects and strings
      const u = typeof url === 'string' ? url : (url && url.url) || '';
      return u.startsWith('/api/carousel') || u.indexOf('/api/carousel') !== -1;
    } catch (e) {
      return false;
    }
  }

  window.fetch = function (input, init) {
    try {
      // CART INTERCEPTION REMOVED - Let requests go to real backend
      // Only intercept carousel requests now
      if (isCarouselUrl(input)) {
        // Return mock carousel data for landing page
        const body = JSON.stringify({
          success: true,
          images: [
            { id: 1, filename: '1st.png', url: '/uploads/1st.png', display_order: 1, active: true },
            { id: 2, filename: '2nd.png', url: '/uploads/2nd.png', display_order: 2, active: true }
          ]
        });
        const headers = new Headers({ 'Content-Type': 'application/json' });
        const response = new Response(body, { status: 200, headers });
        return Promise.resolve(response);
      }
    } catch (e) {
      // fall through to original fetch on any error
    }
    return originalFetch(input, init);
  };

  // Cart API no-ops REMOVED - Use CartAPI class from cart-api.js instead
  // Carousel global API kept for compatibility
  window.alpineApi = window.alpineApi || {};
})();
/**
 * Alpine Gold Honey - Professional API Integration System
 * =======================================================
 * 
 * A comprehensive JavaScript SDK that connects all HTML pages with the Flask backend.
 * Implements authentication, state management, error handling, and dynamic content loading.
 * 
 * Author: Elite Backend Developer
 * Version: 1.0.0
 */

class AlpineAPI {
    constructor() {
        this.baseURL = window.location.origin;
        this.apiURL = `${this.baseURL}/api`;
        this.isAuthenticated = false;
        this.currentUser = null;
        this.cart = null;
        this.authToken = null;
        
        // Initialize on DOM ready
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', () => this.init());
        } else {
            this.init();
        }
    }
    
    /**
     * Initialize the API system
     */
    async init() {
        try {
            console.log('🍯 Alpine Gold Honey API - Initializing...');
            
            // Sanitize any previously stored return URL to prevent open-redirects
            try {
                const storedReturn = localStorage.getItem('alpine_return_url');
                if (storedReturn && !this.isSafeRedirect(storedReturn)) {
                    console.warn('Removing unsafe stored return URL:', storedReturn);
                    localStorage.removeItem('alpine_return_url');
                }
            } catch (e) {
                console.warn('Could not sanitize stored return URL', e);
            }

            // Check authentication status
            await this.checkAuthStatus();
            
            // Setup Auth UI (Sign In Button)
            this.setupAuthUI();
            
            // Initialize cart
            await this.loadCart();
            
            // Set up page-specific functionality
            this.initializePageSpecificFeatures();
            
            // Set up global event listeners
            this.setupGlobalEventListeners();
            
            console.log('✅ Alpine Gold Honey API - Initialized successfully');
            
        } catch (error) {
            console.error('❌ Alpine Gold API initialization failed:', error);
        }
    }
    
    /**
     * HTTP Request Helper with Authentication and Error Handling
     */
    async request(endpoint, options = {}) {
        const url = endpoint.startsWith('http') ? endpoint : `${this.apiURL}${endpoint}`;
        
        const defaultOptions = {
            headers: {
                'Content-Type': 'application/json',
                ...(this.authToken && { 'Authorization': `Bearer ${this.authToken}` })
            },
            credentials: 'include', // Include cookies for session management
        };
        
        const finalOptions = { ...defaultOptions, ...options };
        
        try {
            const response = await fetch(url, finalOptions);
            
            // Handle authentication errors
            if (response.status === 401) {
                this.handleAuthenticationError();
                throw new Error('Authentication required');
            }
            
            // Handle other errors
            if (!response.ok) {
                const errorData = await response.json().catch(() => ({ error: 'Request failed' }));
                throw new Error(errorData.error || `HTTP ${response.status}`);
            }
            
            return await response.json();
        } catch (error) {
            console.error(`API Request failed for ${endpoint}:`, error);
            throw error;
        }
    }
    
    /**
     * Authentication Methods
     */
    async login(email, password) {
        try {
            const response = await this.request('/auth/login', {
                method: 'POST',
                body: JSON.stringify({ email, password })
            });
            
            this.isAuthenticated = true;
            this.currentUser = response.user;
            this.authToken = response.token;
            
            // Store authentication data
            localStorage.setItem('alpine_auth_token', this.authToken);
            localStorage.setItem('alpine_user', JSON.stringify(this.currentUser));
            
            // Reload cart with user data
            await this.loadCart();
            
            // Dispatch authentication event
            window.dispatchEvent(new CustomEvent('alpine:authenticated', { detail: this.currentUser }));
            
            return response;
        } catch (error) {
            throw new Error(`Login failed: ${error.message}`);
        }
    }
    
    async register(userData) {
        try {
            const response = await this.request('/auth/register', {
                method: 'POST',
                body: JSON.stringify(userData)
            });
            
            // Auto-login after registration
            if (response.success) {
                await this.login(userData.email, userData.password);
            }
            
            return response;
        } catch (error) {
            throw new Error(`Registration failed: ${error.message}`);
        }
    }
    
    async logout() {
        try {
            await this.request('/auth/logout', { method: 'POST' });
        } catch (error) {
            console.warn('Logout request failed:', error);
        } finally {
            // Clear local authentication data
            this.isAuthenticated = false;
            this.currentUser = null;
            this.authToken = null;
            
            localStorage.removeItem('alpine_auth_token');
            localStorage.removeItem('alpine_user');
            
            // Clear cart
            this.cart = null;
            
            // Dispatch logout event
            window.dispatchEvent(new CustomEvent('alpine:logout'));
            
            // Define public pages that don't require authentication
            const publicPages = [
                'login.html',
                'adminLogin.html',
                'blogLogin.html',
                'landingPage.html',
                'Product_Listing_Page.html',
                'Product_Detail_Page.html',
                'aboutUs.html',
                'contactUs.html',
                'blogPublic.html',
                'honeyBlog.html',
                'admin.html'
            ];
            
            const currentPath = window.location.pathname;
            const currentPage = currentPath.substring(currentPath.lastIndexOf('/') + 1) || 'landingPage.html';
            
            // Only redirect to login if we're NOT on a public page
            if (!publicPages.includes(currentPage)) {
                console.log('🔐 Redirecting to login from protected page');
                window.location.href = '/login.html';
            } else {
                console.log('✅ Staying on public page:', currentPage);
            }
        }
    }
    
    async checkAuthStatus() {
        // Check local storage for existing authentication
        const storedToken = localStorage.getItem('alpine_auth_token');
        const storedUser = localStorage.getItem('alpine_user');
        
        if (storedToken && storedUser) {
            try {
                this.authToken = storedToken;
                this.currentUser = JSON.parse(storedUser);
                
                // Verify token is still valid
                const response = await this.request('/auth/verify');
                
                if (response.valid) {
                    this.isAuthenticated = true;
                    window.dispatchEvent(new CustomEvent('alpine:authenticated', { detail: this.currentUser }));
                } else {
                    // Token expired, clear auth data
                    await this.logout();
                }
            } catch (error) {
                console.warn('Auth verification failed:', error);
                await this.logout();
            }
        }
    }
    
    handleAuthenticationError() {
        console.warn('Authentication error - redirecting to login');
        this.logout();
    }
    
    /**
     * Google OAuth Integration
     * Production implementation using OAuth 2.0 popup flow (more reliable than One Tap)
     */
    async handleGoogleSignIn() {
        try {
            // Check if Google library loaded — if not, handle gracefully and fall back to page login
            if (typeof google === 'undefined' || !google.accounts || !google.accounts.oauth2) {
                console.warn('Google Sign-In library not available on this page');
                // Provide a useful user hint and redirect to login flow instead of throwing
                this.showNotification('Google Sign-In not available — opening admin login page', 'info');
                // store return URL so user lands back on same page
                try { localStorage.setItem('alpine_return_url', window.location.pathname + window.location.hash || ''); } catch(e){}
                // redirect to the admin login which supports server-side auth
                window.location.href = '/adminLogin.html' + (window.location.hash || '');
                return;
            }
            
            // Get Client ID from page config
            const CLIENT_ID = window.GOOGLE_CLIENT_ID;
            if (!CLIENT_ID) {
                this.showNotification('Google Client ID missing. Please use email login.', 'error');
                return;
            }
            
            console.log('🔐 Initializing Google Sign-In via OAuth popup...');
            
            // Show loading notification
            this.showNotification('Opening Google Sign-In...', 'info', 0);
            
            // Use OAuth 2.0 popup flow (more reliable than One Tap)
            const client = google.accounts.oauth2.initTokenClient({
                client_id: CLIENT_ID,
                scope: 'email profile openid',
                callback: async (response) => {
                    // Close loading notification
                    document.querySelector('.alpine-notification')?.remove();
                    
                    if (response.access_token) {
                        console.log('✅ Got access token, fetching user info...');
                        this.showNotification('Signing you in...', 'info', 0);
                        
                        try {
                            // Get user info from Google
                            const userInfoResponse = await fetch('https://www.googleapis.com/oauth2/v3/userinfo', {
                                headers: {
                                    'Authorization': `Bearer ${response.access_token}`
                                }
                            });
                            
                            const userInfo = await userInfoResponse.json();
                            console.log('📧 User info received:', userInfo.email);
                            
                            // Create an ID token equivalent for backend
                            // Since we have user info, we'll send it to backend differently
                            await this.handleGoogleUserInfo(userInfo, response.access_token);
                            
                        } catch (error) {
                            console.error('❌ Error fetching user info:', error);
                            document.querySelector('.alpine-notification')?.remove();
                            this.showNotification('Failed to get user information. Please try again.', 'error');
                        }
                    } else if (response.error) {
                        console.error('❌ OAuth error:', response.error);
                        document.querySelector('.alpine-notification')?.remove();
                        
                        if (response.error === 'popup_closed_by_user') {
                            this.showNotification('Sign-in cancelled. Click the button to try again.', 'info');
                        } else {
                            this.showNotification('Sign-in failed. Please try email login.', 'error');
                        }
                    }
                },
            });
            
            // Request access token - this opens popup
            client.requestAccessToken();
            
        } catch (error) {
            console.error('❌ Google Sign In error:', error);
            
            // Close any loading notifications
            document.querySelector('.alpine-notification')?.remove();
            
            // Show user-friendly error
            this.showNotification(
                error.message || 'Google Sign-In temporarily unavailable. Please use email login.',
                'error'
            );
        }
    }
    
    /**
     * Handle Google user info from OAuth 2.0 flow
     * @param {Object} userInfo - User info from Google API
     * @param {string} accessToken - OAuth access token
     */
    async handleGoogleUserInfo(userInfo, accessToken) {
        try {
            console.log('🔍 Sending user info to backend...');
            
            // Send user info to backend for verification
            const response = await fetch('/api/auth/google', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    // Send user info instead of ID token
                    user_info: {
                        email: userInfo.email,
                        email_verified: userInfo.email_verified,
                        sub: userInfo.sub,
                        name: userInfo.name,
                        picture: userInfo.picture,
                        given_name: userInfo.given_name,
                        family_name: userInfo.family_name
                    },
                    access_token: accessToken,
                    auth_method: 'oauth2_popup'
                })
            });
            
            const data = await response.json();
            
            // Close loading notification
            document.querySelector('.alpine-notification')?.remove();
            
            if (!response.ok || !data.success) {
                throw new Error(data.error || 'Authentication failed');
            }
            
            console.log('✅ Backend authentication successful');
            
            // Store authentication data
            this.authToken = data.token;
            this.currentUser = data.user;
            this.isAuthenticated = true;
            
            localStorage.setItem('alpine_auth_token', data.token);
            localStorage.setItem('alpine_user', JSON.stringify(data.user));
            
            // Show success notification
            this.showNotification('Successfully signed in with Google!', 'success');
            
            // Load user's cart
            await this.loadCart();
            
            // Trigger authentication event
            window.dispatchEvent(new CustomEvent('alpine:authenticated', {
                detail: data.user
            }));
            
            // Wait a moment for user to see success message
            await new Promise(resolve => setTimeout(resolve, 1000));
            
            // Handle redirect
            const returnUrl = localStorage.getItem('alpine_return_for_publish') || localStorage.getItem('alpine_return_url');
            
            if (returnUrl && this.isSafeRedirect(returnUrl)) {
                console.log('↩️ Redirecting to:', returnUrl);
                localStorage.removeItem('alpine_return_url');
                window.location.href = returnUrl;
            } else {
                // Default redirect to home page
                console.log('🏠 Redirecting to home page');
                window.location.href = '/landingPage.html';
            }
            
        } catch (error) {
            console.error('❌ Authentication error:', error);
            
            document.querySelector('.alpine-notification')?.remove();
            this.showNotification(
                `Sign in failed: ${error.message}. Please try email login.`,
                'error'
            );
        }
    }
    
    /**
     * Handle Google OAuth response
     * @param {Object} response - Google credential response
     */
    async handleGoogleResponse(response) {
        try {
            console.log('📧 Google response received');
            
            if (!response.credential) {
                throw new Error('No credential received from Google');
            }
            
            // Show loading state
            this.showNotification('Signing in with Google...', 'info', 0);
            
            // Send ID token to backend for verification
            const result = await this.verifyGoogleToken(response.credential);
            
            // Close loading notification
            document.querySelector('.alpine-notification')?.remove();
            
            if (result.success) {
                console.log('✅ Google authentication successful');
                
                // Show success notification
                this.showNotification('Successfully signed in with Google!', 'success');
                
                // Wait a moment for user to see success message
                await new Promise(resolve => setTimeout(resolve, 1000));
                
                // The verifyGoogleToken method already handles redirect
                // So we don't need to do anything else here
            } else {
                throw new Error(result.error || 'Authentication failed');
            }
            
        } catch (error) {
            console.error('❌ Google response handling error:', error);
            
            // Close any existing notifications
            document.querySelector('.alpine-notification')?.remove();
            
            // Show error to user
            this.showNotification(
                `Sign in failed: ${error.message}. Please try email login.`,
                'error'
            );
            
            // Redirect to email login after error
            setTimeout(() => {
                window.location.href = '/login.html';
            }, 3000);
        }
    }
    
    /**
     * Verify Google ID token with backend
     * @param {string} idToken - Google ID token from OAuth response
     * @returns {Promise<Object>} Authentication result
     */
    async verifyGoogleToken(idToken) {
        try {
            console.log('🔍 Verifying Google token with backend...');
            
            // Send token to backend for server-side verification
            const response = await fetch('/api/auth/google', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    id_token: idToken
                })
            });
            
            const data = await response.json();
            
            if (!response.ok) {
                throw new Error(data.error || 'Token verification failed');
            }
            
            if (data.success) {
                console.log('✅ Token verified, user authenticated');
                
                // Store authentication data
                this.authToken = data.token;
                this.currentUser = data.user;
                this.isAuthenticated = true;
                
                localStorage.setItem('alpine_auth_token', data.token);
                localStorage.setItem('alpine_user', JSON.stringify(data.user));
                
                // Load user's cart
                await this.loadCart();
                
                // Trigger authentication event for other components
                window.dispatchEvent(new CustomEvent('alpine:authenticated', {
                    detail: data.user
                }));
                
                // Handle redirect
                const returnUrl = localStorage.getItem('alpine_return_url');
                
                if (returnUrl && this.isSafeRedirect(returnUrl)) {
                    console.log('↩️ Redirecting to:', returnUrl);
                    localStorage.removeItem('alpine_return_url');
                    window.location.href = returnUrl;
                } else {
                    // Default redirect to home page
                    console.log('🏠 Redirecting to home page');
                    window.location.href = '/landingPage.html';
                }
            }
            
            return data;
            
        } catch (error) {
            console.error('❌ Token verification error:', error);
            return {
                success: false,
                error: error.message
            };
        }
    }
    
    /**
     * Product Methods
     */
    async getProducts(params = {}) {
        try {
            const queryString = new URLSearchParams(params).toString();
            const endpoint = queryString ? `/products?${queryString}` : '/products';
            return await this.request(endpoint);
        } catch (error) {
            throw new Error(`Failed to fetch products: ${error.message}`);
        }
    }
    
    async getProduct(slug) {
        try {
            return await this.request(`/products/${slug}`);
        } catch (error) {
            throw new Error(`Failed to fetch product: ${error.message}`);
        }
    }
    
    async addProductReview(productId, reviewData) {
        try {
            return await this.request(`/products/${productId}/reviews`, {
                method: 'POST',
                body: JSON.stringify(reviewData)
            });
        } catch (error) {
            throw new Error(`Failed to add review: ${error.message}`);
        }
    }
    
    /**
     * Cart Methods
     */
    async loadCart() {
        // Try to load from local storage first for immediate feedback
        try {
            const cachedCart = localStorage.getItem('ecomom_cart_backup');
            if (cachedCart) {
                const parsed = JSON.parse(cachedCart);
                // Basic validation
                if (parsed && parsed.items) {
                    this.cart = parsed;
                    // Ensure item_count is set
                    if (typeof this.cart.total_items === 'number') {
                        this.cart.item_count = this.cart.total_items;
                    } else if (typeof this.cart.item_count !== 'number') {
                        this.cart.item_count = this.cart.items.reduce((sum, item) => sum + item.quantity, 0);
                    }
                    window.dispatchEvent(new CustomEvent('alpine:cartUpdated', { detail: this.cart }));
                }
            }
        } catch (e) {
            console.warn('Failed to load cached cart:', e);
        }

        try {
            const response = await this.request('/cart');
            // Ensure cart is always a valid object with default values
            this.cart = response.cart || { items: [], subtotal: 0, item_count: 0 };
            
            // Ensure required properties exist
            if (!this.cart.items) this.cart.items = [];
            if (typeof this.cart.subtotal !== 'number') this.cart.subtotal = 0;
            
            // Map backend field names (total_items -> item_count for compatibility)
            if (typeof this.cart.total_items === 'number') {
                this.cart.item_count = this.cart.total_items;
            } else if (typeof this.cart.item_count !== 'number') {
                this.cart.item_count = 0;
            }
            
            // Save to local storage for other pages/offline
            localStorage.setItem('ecomom_cart_backup', JSON.stringify(this.cart));
            
            window.dispatchEvent(new CustomEvent('alpine:cartUpdated', { detail: this.cart }));
            return this.cart;
        } catch (error) {
            console.warn('Failed to load cart from API:', error);
            // If we haven't loaded from cache yet, or if cache was empty/invalid
            if (!this.cart) {
                this.cart = { items: [], subtotal: 0, item_count: 0 };
            }
            return this.cart;
        }
    }
    
    async addToCart(productId, quantity = 1, options = {}) {
        try {
            const body = { 
                product_id: productId, 
                quantity 
            };

            if (options.variant_sku) body.variant_sku = options.variant_sku;
            if (options.variant_name) body.variant_name = options.variant_name;

            const response = await this.request('/cart/add', {
                method: 'POST',
                body: JSON.stringify(body)
            });
            
            this.cart = response.cart || { items: [], subtotal: 0, item_count: 0 };
            
            // Map backend field names
            if (typeof this.cart.total_items === 'number') {
                this.cart.item_count = this.cart.total_items;
            }
            
            // Save to local storage
            localStorage.setItem('ecomom_cart_backup', JSON.stringify(this.cart));
            
            // Dispatch Alpine events
            window.dispatchEvent(new CustomEvent('alpine:cartUpdated', { detail: this.cart }));
            window.dispatchEvent(new CustomEvent('alpine:productAdded', { 
                detail: { productId, quantity, cart: this.cart, ...options } 
            }));

            // Dispatch CartAPI events (for cart-drawer.js compatibility)
            // NOTE: cart-drawer.js expects event.detail to be the cart object for 'cart:updated'
            // and event.detail.cart for 'cart:item-added'
            window.dispatchEvent(new CustomEvent('cart:updated', { detail: this.cart }));
            window.dispatchEvent(new CustomEvent('cart:item-added', { 
                detail: { productId, quantity, cart: this.cart, ...options } 
            }));
            
            return response;
        } catch (error) {
            throw new Error(`Failed to add to cart: ${error.message}`);
        }
    }
    
    async updateCartItem(itemId, quantity) {
        try {
            const response = await this.request(`/cart/items/${itemId}`, {
                method: 'PUT',
                body: JSON.stringify({ quantity })
            });
            
            this.cart = response.cart || { items: [], subtotal: 0, item_count: 0 };
            if (typeof this.cart.total_items === 'number') {
                this.cart.item_count = this.cart.total_items;
            }
            
            // Save to local storage
            localStorage.setItem('ecomom_cart_backup', JSON.stringify(this.cart));
            
            // Dispatch Alpine events
            window.dispatchEvent(new CustomEvent('alpine:cartUpdated', { detail: this.cart }));

            // Dispatch CartAPI events (for cart-drawer.js compatibility)
            window.dispatchEvent(new CustomEvent('cart:updated', { detail: this.cart }));
            
            return response;
        } catch (error) {
            throw new Error(`Failed to update cart: ${error.message}`);
        }
    }
    
    async removeFromCart(itemId) {
        try {
            const response = await this.request(`/cart/items/${itemId}`, {
                method: 'DELETE'
            });
            
            this.cart = response.cart || { items: [], subtotal: 0, item_count: 0 };
            if (typeof this.cart.total_items === 'number') {
                this.cart.item_count = this.cart.total_items;
            }
            
            // Save to local storage
            localStorage.setItem('ecomom_cart_backup', JSON.stringify(this.cart));
            
            // Dispatch Alpine events
            window.dispatchEvent(new CustomEvent('alpine:cartUpdated', { detail: this.cart }));

            // Dispatch CartAPI events (for cart-drawer.js compatibility)
            window.dispatchEvent(new CustomEvent('cart:updated', { detail: this.cart }));
            
            return response;
        } catch (error) {
            throw new Error(`Failed to remove from cart: ${error.message}`);
        }
    }
    
    /**
     * Order Methods
     */
    async createOrder(orderData) {
        try {
            const response = await this.request('/orders', {
                method: 'POST',
                body: JSON.stringify(orderData)
            });
            
            // Clear cart after successful order
            this.cart = { items: [], subtotal: 0, item_count: 0 };
            
            // Clear local storage
            localStorage.removeItem('ecomom_cart_backup');
            
            window.dispatchEvent(new CustomEvent('alpine:cartUpdated', { detail: this.cart }));
            window.dispatchEvent(new CustomEvent('alpine:orderCreated', { detail: response.order }));
            
            return response;
        } catch (error) {
            throw new Error(`Failed to create order: ${error.message}`);
        }
    }
    
    async getOrder(orderNumber) {
        try {
            return await this.request(`/orders/${orderNumber}`);
        } catch (error) {
            throw new Error(`Failed to fetch order: ${error.message}`);
        }
    }
    
    /**
     * Blog Methods
     */
    async getBlogPosts(params = {}) {
        try {
            const queryString = new URLSearchParams(params).toString();
            const endpoint = queryString ? `/blog/posts?${queryString}` : '/blog/posts';
            return await this.request(endpoint);
        } catch (error) {
            throw new Error(`Failed to fetch blog posts: ${error.message}`);
        }
    }
    
    async getBlogPost(slug) {
        try {
            return await this.request(`/blog/posts/${slug}`);
        } catch (error) {
            throw new Error(`Failed to fetch blog post: ${error.message}`);
        }
    }
    
    /**
     * Admin Methods (for admin pages)
     */
    async getAdminStats() {
        try {
            return await this.request('/admin/stats');
        } catch (error) {
            throw new Error(`Failed to fetch admin stats: ${error.message}`);
        }
    }
    
    async getAdminOrders(params = {}) {
        try {
            const queryString = new URLSearchParams(params).toString();
            const endpoint = queryString ? `/admin/orders?${queryString}` : '/admin/orders';
            return await this.request(endpoint);
        } catch (error) {
            throw new Error(`Failed to fetch admin orders: ${error.message}`);
        }
    }
    
    async updateOrderStatus(orderId, status) {
        try {
            return await this.request(`/admin/orders/${orderId}/status`, {
                method: 'PUT',
                body: JSON.stringify({ status })
            });
        } catch (error) {
            throw new Error(`Failed to update order status: ${error.message}`);
        }
    }
    
    async getPromoCodeStats() {
        try {
            return await this.request('/admin/promo-codes/stats');
        } catch (error) {
            throw new Error(`Failed to fetch promo code stats: ${error.message}`);
        }
    }
    
    async createPromoCode(promoData) {
        try {
            return await this.request('/admin/promo-codes', {
                method: 'POST',
                body: JSON.stringify(promoData)
            });
        } catch (error) {
            throw new Error(`Failed to create promo code: ${error.message}`);
        }
    }
    
    async getAdminBlogPosts() {
        try {
            return await this.request('/admin/blog/posts');
        } catch (error) {
            throw new Error(`Failed to fetch admin blog posts: ${error.message}`);
        }
    }
    
    async createBlogPost(postData) {
        try {
            return await this.request('/admin/blog/posts', {
                method: 'POST',
                body: JSON.stringify(postData)
            });
        } catch (error) {
            throw new Error(`Failed to create blog post: ${error.message}`);
        }
    }
    
    async updateBlogPost(postId, postData) {
        try {
            return await this.request(`/admin/blog/posts/${postId}`, {
                method: 'PUT',
                body: JSON.stringify(postData)
            });
        } catch (error) {
            throw new Error(`Failed to update blog post: ${error.message}`);
        }
    }
    
    async deleteBlogPost(postId) {
        try {
            return await this.request(`/admin/blog/posts/${postId}`, {
                method: 'DELETE'
            });
        } catch (error) {
            throw new Error(`Failed to delete blog post: ${error.message}`);
        }
    }
    
    /**
     * Utility Methods
     */
    async validatePromoCode(code) {
        try {
            return await this.request('/promo-codes/validate', {
                method: 'POST',
                body: JSON.stringify({ code })
            });
        } catch (error) {
            throw new Error(`Failed to validate promo code: ${error.message}`);
        }
    }
    
    async search(query, type = 'all') {
        try {
            return await this.request(`/search?q=${encodeURIComponent(query)}&type=${type}`);
        } catch (error) {
            throw new Error(`Search failed: ${error.message}`);
        }
    }
    
    /**
     * Page-Specific Initialization
     */
    initializePageSpecificFeatures() {
        const currentPage = this.getCurrentPageName();
        
        switch (currentPage) {
            case 'login.html':
                this.initLoginPage();
                break;
            case 'admin.html':
                this.initAdminPage();
                break;
            case 'honeyCart.html':
                this.initCartPage();
                break;
            case 'Product_Listing_Page.html':
                this.initProductListingPage();
                break;
            // case 'Product_Detail_Page.html':
            //     this.initProductDetailPage();
            //     break;
            case 'honeyBlog.html':
                this.initBlogPage();
                break;
            case 'blogLogin.html':
                this.initBlogLoginPage();
                break;
            case 'promocodeadmin.html':
                this.initPromoCodeAdminPage();
                break;
            case 'clientManagementTool.html':
                this.initClientManagementPage();
                break;
            case 'Carousel-landing_page_admin.html':
                this.initCarouselAdminPage();
                break;
            default:
                this.initGeneralPage();
        }
    }
    
    getCurrentPageName() {
        const path = window.location.pathname;
        return path.substring(path.lastIndexOf('/') + 1) || 'landingPage.html';
    }
    
    /**
     * Global Event Listeners
     */
    setupGlobalEventListeners() {
        // Cart icon updates
        window.addEventListener('alpine:cartUpdated', (event) => {
            this.updateCartDisplay(event.detail);
        });
        
        // Authentication state changes
        window.addEventListener('alpine:authenticated', (event) => {
            this.updateAuthDisplay(event.detail);
        });
        
        window.addEventListener('alpine:logout', () => {
            this.updateAuthDisplay(null);
        });
        
        // Handle navigation clicks
        document.addEventListener('click', (event) => {
            const link = event.target.closest('a[href]');
            if (link && this.isInternalLink(link.href)) {
                this.handleInternalNavigation(link, event);
            }
        });
    }
    
    updateCartDisplay(cart) {
        // Update cart count in header
        const cartCountElements = document.querySelectorAll('.cart-count, [data-cart-count]');
        cartCountElements.forEach(el => {
            el.textContent = cart.item_count || 0;
            el.style.display = cart.item_count > 0 ? 'inline' : 'none';
        });
        
        // Update cart total
        const cartTotalElements = document.querySelectorAll('.cart-total, [data-cart-total]');
        cartTotalElements.forEach(el => {
            el.textContent = this.formatCurrency(cart.subtotal || 0);
        });
    }
    
    updateAuthDisplay(user) {
        const authElements = document.querySelectorAll('[data-auth-required]');
        const guestElements = document.querySelectorAll('[data-guest-only]');
        
        authElements.forEach(el => {
            el.style.display = user ? 'block' : 'none';
        });
        
        guestElements.forEach(el => {
            el.style.display = user ? 'none' : 'block';
        });
        
        // Update user name display
        const userNameElements = document.querySelectorAll('[data-user-name]');
        userNameElements.forEach(el => {
            el.textContent = user ? `${user.first_name} ${user.last_name}` : '';
        });
    }
    
    isInternalLink(href) {
        try {
            const url = new URL(href, window.location.origin);
            return url.origin === window.location.origin && url.pathname.endsWith('.html');
        } catch {
            return false;
        }
    }

    /**
     * Validate that a given return URL is internal and safe to redirect to.
     * Only allows same-origin .html pages. Prevents open-redirects to external domains.
     */
    isSafeRedirect(href) {
        if (!href) return false;
        try {
            const url = new URL(href, window.location.origin);
            // Only allow same origin and HTML pages
            return url.origin === window.location.origin && url.pathname.endsWith('.html');
        } catch (e) {
            return false;
        }
    }
    
    handleInternalNavigation(link, event) {
        // Add smooth transitions between pages
        const href = link.getAttribute('href');
        
        // Check if authentication is required for this page
        if (this.requiresAuthentication(href) && !this.isAuthenticated) {
            event.preventDefault();
            this.redirectToLogin(href);
            return;
        }
        
        // Add loading state
        document.body.classList.add('page-transitioning');
    }
    
    requiresAuthentication(href) {
        const authRequiredPages = [
            'admin.html',
            'clientManagementTool.html',
            'Carousel-landing_page_admin.html',
            'cart.html',
            'honeyCart.html'
        ];
        
        return authRequiredPages.some(page => href.includes(page));
    }
    
    redirectToLogin(returnUrl) {
        // Only store internal return URLs. If provided returnUrl is external/unsafe, use home.
        const safeUrl = this.isSafeRedirect(returnUrl) ? returnUrl : '/landingPage.html';
        try {
            localStorage.setItem('alpine_return_url', safeUrl);
        } catch (e) {
            console.warn('Failed to store return URL', e);
        }
        window.location.href = '/login.html';
    }
    
    /**
     * Utility Methods
     */
    formatCurrency(amount, currency = 'INR') {
        return new Intl.NumberFormat('en-IN', {
            style: 'currency',
            currency: currency
        }).format(amount);
    }
    
    debounce(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    }
    
    showNotification(message, type = 'info', duration = 3000) {
        const notification = document.createElement('div');
        notification.className = `alpine-notification alpine-notification--${type}`;
        notification.innerHTML = `
            <div class="alpine-notification__content">
                <span class="alpine-notification__message">${message}</span>
                <button class="alpine-notification__close" onclick="this.parentElement.parentElement.remove()">×</button>
            </div>
        `;
        
        // Add styles if not already present
        if (!document.querySelector('#alpine-notification-styles')) {
            const styles = document.createElement('style');
            styles.id = 'alpine-notification-styles';
            styles.textContent = `
                .alpine-notification {
                    position: fixed;
                    top: 20px;
                    right: 20px;
                    z-index: 10000;
                    max-width: 400px;
                    padding: 1rem;
                    border-radius: 8px;
                    box-shadow: 0 4px 12px rgba(0,0,0,0.15);
                    animation: slideInRight 0.3s ease;
                }
                .alpine-notification--success { background: #10b981; color: white; }
                .alpine-notification--error { background: #ef4444; color: white; }
                .alpine-notification--warning { background: #f59e0b; color: white; }
                .alpine-notification--info { background: #3b82f6; color: white; }
                .alpine-notification__content { display: flex; justify-content: space-between; align-items: center; }
                .alpine-notification__close { background: none; border: none; color: inherit; font-size: 1.5rem; cursor: pointer; }
                @keyframes slideInRight { from { transform: translateX(100%); } to { transform: translateX(0); } }
            `;
            document.head.appendChild(styles);
        }
        
        document.body.appendChild(notification);
        
        if (duration > 0) {
            setTimeout(() => {
                notification.remove();
            }, duration);
        }
    }
    
    /**
     * Setup Authentication UI (Sign In Button / User Profile)
     */
    setupAuthUI() {
        // Inject styles if not present
        if (!document.getElementById('alpine-auth-styles')) {
            const styles = document.createElement('style');
            styles.id = 'alpine-auth-styles';
            styles.textContent = `
                .google-signin-btn {
                    background: white;
                    color: #757575;
                    padding: 0.65rem 1.5rem;
                    border: 1px solid #dadce0;
                    border-radius: 50px;
                    font-weight: 500;
                    font-size: 0.95rem;
                    cursor: pointer;
                    transition: all 0.3s ease;
                    display: inline-flex;
                    align-items: center;
                    justify-content: center;
                    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.12);
                    touch-action: manipulation;
                    min-height: 44px;
                    text-decoration: none;
                }
                .google-signin-btn:hover {
                    background: #f8f9fa;
                    border-color: #d2d3d4;
                    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.15);
                    transform: translateY(-1px);
                }
                .user-profile-display {
                    display: flex;
                    align-items: center;
                    gap: 0.5rem;
                    padding: 0.65rem 1.5rem;
                    font-weight: 600;
                    color: var(--forest-green, #2d5016);
                    background: rgba(255, 255, 255, 0.5);
                    border-radius: 50px;
                    border: 1px solid rgba(212, 165, 116, 0.3);
                    cursor: pointer;
                    min-height: 44px;
                }
            `;
            document.head.appendChild(styles);
        }

        const updateDisplay = () => {
            const googleSignInBtn = document.getElementById('googleSignInBtn');
            if (!googleSignInBtn) return;
            
            let userDisplay = document.getElementById('user-profile-display');
            
            if (this.isAuthenticated && this.currentUser) {
                // User is logged in
                googleSignInBtn.style.display = 'none';
                
                try {
                    const user = this.currentUser;
                    const username = user.name || user.first_name || user.email || 'User';
                    
                    if (!userDisplay) {
                        userDisplay = document.createElement('div');
                        userDisplay.id = 'user-profile-display';
                        userDisplay.className = 'user-profile-display';
                        userDisplay.title = 'Click to log out';
                        googleSignInBtn.parentNode.insertBefore(userDisplay, googleSignInBtn.nextSibling);
                    }
                    
                    // Ensure cursor is pointer
                    userDisplay.style.cursor = 'pointer';
                    
                    userDisplay.innerHTML = `
                        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                            <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path>
                            <circle cx="12" cy="7" r="4"></circle>
                        </svg>
                        <span>${username}</span>
                    `;
                    userDisplay.style.display = 'flex';
                    
                } catch (e) {
                    console.error('Error updating user display:', e);
                    googleSignInBtn.style.display = 'inline-flex';
                }
            } else {
                // User is logged out
                googleSignInBtn.style.display = 'inline-flex';
                if (userDisplay) {
                    userDisplay.style.display = 'none';
                }
            }
        };

        // Initial update
        updateDisplay();

        // Listen for auth events
        window.addEventListener('alpine:authenticated', updateDisplay);
        window.addEventListener('alpine:logout', updateDisplay);

        // Handle click
        const googleSignInBtn = document.getElementById('googleSignInBtn');
        if (googleSignInBtn && !googleSignInBtn.hasAttribute('data-listener-attached')) {
            googleSignInBtn.addEventListener('click', () => {
                this.handleGoogleSignIn();
            });
            googleSignInBtn.setAttribute('data-listener-attached', 'true');
        }

        // Global delegation for logout click (safer than attaching to element)
        if (!window.alpineLogoutListenerAttached) {
            document.addEventListener('click', (e) => {
                const profile = e.target.closest('#user-profile-display');
                if (profile) {
                    e.preventDefault();
                    e.stopPropagation();
                    if (confirm('Do you want to log out?')) {
                        this.logout();
                    }
                }
            });
            window.alpineLogoutListenerAttached = true;
        }
    }

    /**
     * Page-Specific Initialization Methods
     */
    initLoginPage() {
        const loginForm = document.querySelector('#loginForm, form[action*="login"]');
        if (loginForm) {
            loginForm.addEventListener('submit', async (e) => {
                e.preventDefault();
                
                const email = loginForm.querySelector('input[type="email"], input[name="email"]').value;
                const password = loginForm.querySelector('input[type="password"], input[name="password"]').value;
                
                try {
                    await this.login(email, password);
                    
                    // Redirect to return URL or home (validate to prevent open redirects)
                    // Prefer any publish-specific return URL (set by admin pages when requiring login)
                    let returnUrl = localStorage.getItem('alpine_return_for_publish') || localStorage.getItem('alpine_return_url') || '/landingPage.html';
                    try { localStorage.removeItem('alpine_return_for_publish'); } catch(e){}
                    try { localStorage.removeItem('alpine_return_url'); } catch (e) { /* ignore */ }

                    try {
                        const url = new URL(returnUrl, window.location.origin);
                        if (!(url.origin === window.location.origin && url.pathname.endsWith('.html'))) {
                            returnUrl = '/landingPage.html';
                        }
                    } catch (e) {
                        returnUrl = '/landingPage.html';
                    }

                    window.location.href = returnUrl;
                } catch (error) {
                    this.showNotification(error.message, 'error');
                }
            });
        }
    }
    
    initPromoCodeAdminPage() {
        // Promo code admin page - no authentication check required
        console.log('🎫 Promo Code Admin Page Initialized');
    }
    
    initClientManagementPage() {
        // Client management page - no authentication check required
        console.log('👥 Client Management Page Initialized');
        // The page has its own inline scripts for client management
        // This function exists to prevent initialization errors
    }

    initBlogLoginPage() {
        // Blog admin new-post page initialization
        console.log('📝 Blog Admin Page Initialization');

        // If a return URL was stored when prompting for login, restore it after authentication
        try {
            const returnUrl = localStorage.getItem('alpine_return_url');
            if (returnUrl) {
                if (this.isAuthenticated) {
                    try { localStorage.removeItem('alpine_return_url'); } catch (e){}
                    window.location.href = returnUrl;
                } else {
                    const onAuth = () => {
                        try { localStorage.removeItem('alpine_return_url'); } catch (e){}
                        window.removeEventListener('alpine:authenticated', onAuth);
                        setTimeout(() => { window.location.href = returnUrl; }, 200);
                    };
                    window.addEventListener('alpine:authenticated', onAuth);
                }
            }
        } catch (e) {
            console.warn('initBlogLoginPage: could not handle return URL', e);
        }
    }
    
    initCarouselAdminPage() {
        // Carousel admin page initialization
        console.log('🎠 Carousel Admin Page Initialized');
        
        // No authentication required for carousel admin
        // The page has its own inline scripts for carousel management
        // This function exists to prevent initialization errors
        
        // Optional: Set up any global event listeners or utilities
        this.setupCarouselAdminFeatures();
    }
    
    setupCarouselAdminFeatures() {
        // Provide API helper methods that carousel admin can use
        window.carouselAPI = {
            getImages: () => this.request('/api/carousel'),
            uploadImage: (file) => {
                const formData = new FormData();
                formData.append('image', file);
                return this.request('/api/carousel/upload', {
                    method: 'POST',
                    body: formData,
                    headers: {} // Let browser set Content-Type for FormData
                });
            },
            addImage: (imageData) => this.request('/api/carousel', {
                method: 'POST',
                body: JSON.stringify(imageData)
            }),
            deleteImage: (id) => this.request(`/api/carousel/${id}`, {
                method: 'DELETE'
            })
        };
        
        console.log('✅ Carousel API helpers available at window.carouselAPI');
    }
    
    initAdminPage() {
        if (!this.isAuthenticated) {
            this.redirectToLogin(window.location.pathname);
            return;
        }
        
        // Load admin dashboard data
        this.loadAdminDashboard();
    }
    
    async loadAdminDashboard() {
        try {
            const stats = await this.getAdminStats();
            this.renderAdminStats(stats);
            
            const orders = await this.getAdminOrders({ limit: 10 });
            this.renderRecentOrders(orders);
        } catch (error) {
            this.showNotification('Failed to load admin dashboard', 'error');
        }
    }
    
    initCartPage() {
        this.renderCartPage();
        
        // Set up cart event listeners
        window.addEventListener('alpine:cartUpdated', () => {
            this.renderCartPage();
        });
    }
    
    async renderCartPage() {
        const cartContainer = document.querySelector('#cart-items, .cart-items');
        if (!cartContainer) return;
        
        if (!this.cart || this.cart.items.length === 0) {
            cartContainer.innerHTML = `
                <div class="empty-cart">
                    <h2>Your cart is empty</h2>
                    <p>Add some delicious honey to your cart!</p>
                    <a href="/Product_Listing_Page.html" class="btn btn-primary">Shop Now</a>
                </div>
            `;
            return;
        }
        
        // Render cart items
        const itemsHTML = this.cart.items.map(item => `
            <div class="cart-item" data-item-id="${item.id}">
                <img src="${item.product.image_url}" alt="${item.product.name}" class="cart-item-image">
                <div class="cart-item-details">
                    <h3>${item.product.name}</h3>
                    <p class="cart-item-price">${this.formatCurrency(item.price)}</p>
                    <div class="quantity-controls">
                        <button onclick="alpineAPI.updateCartQuantity(${item.id}, ${item.quantity - 1})">-</button>
                        <span>${item.quantity}</span>
                        <button onclick="alpineAPI.updateCartQuantity(${item.id}, ${item.quantity + 1})">+</button>
                    </div>
                    <button onclick="alpineAPI.removeFromCart(${item.id})" class="remove-btn">Remove</button>
                </div>
            </div>
        `).join('');
        
        cartContainer.innerHTML = itemsHTML;
        
        // Update totals
        const totalElement = document.querySelector('.cart-total');
        if (totalElement) {
            totalElement.textContent = this.formatCurrency(this.cart.subtotal);
        }
    }
    
    async updateCartQuantity(itemId, quantity) {
        try {
            if (quantity <= 0) {
                await this.removeFromCart(itemId);
            } else {
                await this.updateCartItem(itemId, quantity);
            }
        } catch (error) {
            this.showNotification(error.message, 'error');
        }
    }
    
    initProductListingPage() {
        this.loadProducts();
        // Defensive: some older cached copies may not include setupProductFilters.
        // Check existence before calling to avoid `this.setupProductFilters is not a function`.
        if (typeof this.setupProductFilters === 'function') {
            this.setupProductFilters();
        } else {
            // Helpful debug info for stale-cache situations
            console.warn('setupProductFilters not found on AlpineAPI instance. If you recently deployed changes, try hard-refreshing or bumping the static asset version parameter.');
        }
    }
    
    async loadProducts(params = {}) {
        try {
            const response = await this.getProducts(params);
            this.renderProducts(response.products);
            this.renderPagination(response.pagination);
        } catch (error) {
            this.showNotification('Failed to load products', 'error');
        }
    }
    
    renderProducts(products) {
        const container = document.querySelector('#products-grid, .products-grid');
        if (!container) return;
        
        const productsHTML = products.map(product => `
            <div class="product-card" data-product-id="${product.id}">
                <a href="/Product_Detail_Page.html?product=${product.slug}">
                    <img src="${product.image_url}" alt="${product.name}" class="product-image">
                    <h3 class="product-name">${product.name}</h3>
                    <p class="product-price">${this.formatCurrency(product.price)}</p>
                    ${product.average_rating ? `<div class="product-rating">${'★'.repeat(Math.floor(product.average_rating))}</div>` : ''}
                </a>
                <button onclick="alpineAPI.addToCart(${product.id})" class="btn btn-primary add-to-cart-btn">
                    Add to Cart
                </button>
            </div>
        `).join('');
        
        container.innerHTML = productsHTML;
    }
    
    setupProductFilters() {
        // Setup category filters
        const categoryFilters = document.querySelectorAll('.category-filter, [data-filter-category]');
        categoryFilters.forEach(filter => {
            filter.addEventListener('click', (e) => {
                e.preventDefault();
                const category = filter.dataset.filterCategory || filter.dataset.category;
                this.loadProducts({ category });
            });
        });
        
        // Setup price range filter
        const priceFilter = document.querySelector('#price-range, .price-filter');
        if (priceFilter) {
            priceFilter.addEventListener('change', (e) => {
                const minPrice = priceFilter.querySelector('[name="min_price"]')?.value;
                const maxPrice = priceFilter.querySelector('[name="max_price"]')?.value;
                this.loadProducts({ min_price: minPrice, max_price: maxPrice });
            });
        }
        
        // Setup sort options
        const sortSelect = document.querySelector('#sort-products, .sort-select');
        if (sortSelect) {
            sortSelect.addEventListener('change', (e) => {
                const sortBy = e.target.value;
                this.loadProducts({ sort: sortBy });
            });
        }
        
        // Setup search within products
        const productSearch = document.querySelector('#product-search, .product-search');
        if (productSearch) {
            productSearch.addEventListener('input', (e) => {
                const query = e.target.value;
                if (query.length >= 3) {
                    this.loadProducts({ search: query });
                } else if (query.length === 0) {
                    this.loadProducts();
                }
            });
        }
    }
    
    renderPagination(pagination) {
        const container = document.querySelector('#pagination, .pagination');
        if (!container || !pagination) return;
        
        const { current_page, total_pages, has_prev, has_next } = pagination;
        
        let paginationHTML = '<div class="pagination-controls">';
        
        if (has_prev) {
            paginationHTML += `<button onclick="alpineAPI.loadProducts({ page: ${current_page - 1} })" class="btn btn-secondary">Previous</button>`;
        }
        
        paginationHTML += `<span class="page-info">Page ${current_page} of ${total_pages}</span>`;
        
        if (has_next) {
            paginationHTML += `<button onclick="alpineAPI.loadProducts({ page: ${current_page + 1} })" class="btn btn-secondary">Next</button>`;
        }
        
        paginationHTML += '</div>';
        container.innerHTML = paginationHTML;
    }
    
    initProductDetailPage() {
        const urlParams = new URLSearchParams(window.location.search);
        const productSlug = urlParams.get('product');
        
        if (productSlug) {
            this.loadProductDetail(productSlug);
        }
    }
    
    async loadProductDetail(slug) {
        try {
            const response = await this.getProduct(slug);
            this.renderProductDetail(response.product);
        } catch (error) {
            this.showNotification('Failed to load product details', 'error');
        }
    }
    
    initBlogPage() {
        this.loadBlogPosts();
    }
    
    async loadBlogPosts(params = {}) {
        try {
            const response = await this.getBlogPosts(params);
            this.renderBlogPosts(response.posts);
        } catch (error) {
            this.showNotification('Failed to load blog posts', 'error');
        }
    }
    
    initGeneralPage() {
        // Initialize features common to all pages
        this.setupSearch();
        this.setupNewsletterSignup();
    }
    
    setupSearch() {
        const searchForm = document.querySelector('#search-form, .search-form');
        if (searchForm) {
            searchForm.addEventListener('submit', async (e) => {
                e.preventDefault();
                const query = searchForm.querySelector('input[type="search"], input[name="q"]').value;
                
                try {
                    const results = await this.search(query);
                    this.displaySearchResults(results);
                } catch (error) {
                    this.showNotification('Search failed', 'error');
                }
            });
        }
    }
    
    setupNewsletterSignup() {
        const newsletterForm = document.querySelector('#newsletter-form, .newsletter-form');
        if (newsletterForm) {
            newsletterForm.addEventListener('submit', async (e) => {
                e.preventDefault();
                const email = newsletterForm.querySelector('input[type="email"]').value;
                
                try {
                    await this.request('/newsletter/subscribe', {
                        method: 'POST',
                        body: JSON.stringify({ email })
                    });
                    
                    this.showNotification('Successfully subscribed to newsletter!', 'success');
                    newsletterForm.reset();
                } catch (error) {
                    this.showNotification('Newsletter signup failed', 'error');
                }
            });
        }
    }
}

// Initialize global API instance
window.alpineAPI = new AlpineAPI();

// Export for ES6 modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = AlpineAPI;
}