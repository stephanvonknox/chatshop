/**
 * Alpine Gold Honey - Page-Specific Integrations
 * ===============================================
 * 
 * Comprehensive JavaScript implementations for each HTML page
 * connecting them with the Flask backend APIs
 */

// Login Page Integration
class LoginPageIntegration {
    constructor(apiClient) {
        this.api = apiClient;
        this.init();
    }
    
    init() {
        this.setupLoginForm();
        this.setupRegisterForm();
        this.setupSocialLogin();
        this.setupPasswordReset();
    }
    
    setupLoginForm() {
        const loginForm = document.querySelector('#loginForm, .login-form');
        if (!loginForm) return;
        
        loginForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            
            const submitBtn = loginForm.querySelector('button[type="submit"]');
            const originalText = submitBtn.textContent;
            
            try {
                submitBtn.disabled = true;
                submitBtn.textContent = 'Signing in...';
                
                const formData = new FormData(loginForm);
                const email = formData.get('email')?.trim();
                const password = formData.get('password');
                const rememberMe = formData.get('remember-me') === 'on';
                
                // Validate required fields
                if (!email || !password) {
                    throw new Error('Please enter both email and password');
                }
                
                await this.api.login(email, password);
                
                this.api.showNotification('Welcome back! Login successful.', 'success');
                
                // Redirect to intended page
                // Validate stored return URL to prevent open redirect vulnerabilities
                // Prefer publish-specific return URL, then general return URL
                const publishReturn = localStorage.getItem('alpine_return_for_publish');
                let returnUrl = publishReturn || localStorage.getItem('alpine_return_url') || '/admin.html';
                
                try { localStorage.removeItem('alpine_return_for_publish'); } catch (e) {}
                try { localStorage.removeItem('alpine_return_url'); } catch (e) { /* ignore */ }

                // Check if admin user and redirect to admin dashboard, BUT respect publish return
                if (!publishReturn && this.api.currentUser && this.api.currentUser.email === 'admin@alpinegold.com') {
                    returnUrl = '/admin.html';
                }

                // Only allow same-origin .html pages
                try {
                    const url = new URL(returnUrl, window.location.origin);
                    if (!(url.origin === window.location.origin && url.pathname.endsWith('.html'))) {
                        returnUrl = '/admin.html';
                    }
                } catch (e) {
                    returnUrl = '/admin.html';
                }

                setTimeout(() => {
                    window.location.href = returnUrl;
                }, 1000);
                
            } catch (error) {
                this.api.showNotification(error.message, 'error');
                submitBtn.disabled = false;
                submitBtn.textContent = originalText;
            }
        });
    }
    
    setupRegisterForm() {
        const registerForm = document.querySelector('#registerForm, .register-form');
        if (!registerForm) return;
        
        registerForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            
            const submitBtn = registerForm.querySelector('button[type="submit"]');
            const originalText = submitBtn.textContent;
            
            try {
                submitBtn.disabled = true;
                submitBtn.textContent = 'Creating account...';
                
                const formData = new FormData(registerForm);
                const userData = {
                    email: formData.get('email'),
                    password: formData.get('password'),
                    first_name: formData.get('first_name') || formData.get('firstName'),
                    last_name: formData.get('last_name') || formData.get('lastName'),
                    phone: formData.get('phone') || ''
                };
                
                // Validate password confirmation
                const confirmPassword = formData.get('confirm_password') || formData.get('confirmPassword');
                if (userData.password !== confirmPassword) {
                    throw new Error('Passwords do not match');
                }
                
                await this.api.register(userData);
                
                this.api.showNotification('Account created successfully! Welcome to Alpine Gold Honey.', 'success');
                
                setTimeout(() => {
                    window.location.href = '/landingPage.html';
                }, 1500);
                
            } catch (error) {
                this.api.showNotification(error.message, 'error');
                submitBtn.disabled = false;
                submitBtn.textContent = originalText;
            }
        });
    }
    
    setupSocialLogin() {
        // Google OAuth placeholder
        const googleBtn = document.querySelector('.google-login-btn');
        if (googleBtn) {
            googleBtn.addEventListener('click', () => {
                this.api.showNotification('Social login coming soon!', 'info');
            });
        }
        
        // Facebook OAuth placeholder
        const facebookBtn = document.querySelector('.facebook-login-btn');
        if (facebookBtn) {
            facebookBtn.addEventListener('click', () => {
                this.api.showNotification('Social login coming soon!', 'info');
            });
        }
    }
    
    setupPasswordReset() {
        const resetForm = document.querySelector('#resetForm, .reset-form');
        if (!resetForm) return;
        
        resetForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            
            const email = resetForm.querySelector('input[type="email"]').value;
            
            try {
                // In a real app, you'd call a password reset API
                await new Promise(resolve => setTimeout(resolve, 1000)); // Simulate API call
                
                this.api.showNotification('Password reset instructions sent to your email.', 'success');
                resetForm.reset();
                
            } catch (error) {
                this.api.showNotification('Failed to send reset instructions. Please try again.', 'error');
            }
        });
    }
}

// Admin Dashboard Integration
class AdminDashboardIntegration {
    constructor(apiClient) {
        this.api = apiClient;
        this.init();
    }
    
    init() {
        this.checkAdminAccess();
        this.loadDashboardData();
        this.setupRealtimeUpdates();
    }
    
    checkAdminAccess() {
        if (!this.api.isAuthenticated) {
            this.api.redirectToLogin(window.location.pathname);
            return;
        }
        
        // In a real app, you'd check admin role
        console.log('Admin access verified');
    }
    
    async loadDashboardData() {
        try {
            const stats = await this.api.getAdminStats();
            this.renderDashboard(stats);
        } catch (error) {
            this.api.showNotification('Failed to load dashboard data', 'error');
        }
    }
    
    renderDashboard(data) {
        // Render statistics
        this.renderStats(data.stats);
        
        // Render recent orders
        this.renderRecentOrders(data.recent_orders);
        
        // Render low stock alerts
        this.renderLowStockAlerts(data.low_stock_products);
        
        // Render revenue chart
        this.renderRevenueChart(data.monthly_revenue);
    }
    
    renderStats(stats) {
        const statsContainer = document.querySelector('.admin-stats, #admin-stats');
        if (!statsContainer) return;
        
        statsContainer.innerHTML = `
            <div class="stat-card">
                <h3>Total Products</h3>
                <span class="stat-value">${stats.total_products}</span>
            </div>
            <div class="stat-card">
                <h3>Total Orders</h3>
                <span class="stat-value">${stats.total_orders}</span>
            </div>
            <div class="stat-card">
                <h3>Total Users</h3>
                <span class="stat-value">${stats.total_users}</span>
            </div>
            <div class="stat-card">
                <h3>Total Revenue</h3>
                <span class="stat-value">${this.api.formatCurrency(stats.total_revenue)}</span>
            </div>
            <div class="stat-card">
                <h3>Avg Order Value</h3>
                <span class="stat-value">${this.api.formatCurrency(stats.avg_order_value)}</span>
            </div>
        `;
    }
    
    renderRecentOrders(orders) {
        const container = document.querySelector('.recent-orders, #recent-orders');
        if (!container) return;
        
        const ordersHTML = orders.map(order => `
            <div class="order-item" data-order-id="${order.id}">
                <div class="order-number">#${order.order_number}</div>
                <div class="order-customer">${order.email}</div>
                <div class="order-total">${this.api.formatCurrency(order.total_amount)}</div>
                <div class="order-status">
                    <select onchange="updateOrderStatus(${order.id}, this.value)">
                        <option value="pending" ${order.status === 'pending' ? 'selected' : ''}>Pending</option>
                        <option value="processing" ${order.status === 'processing' ? 'selected' : ''}>Processing</option>
                        <option value="shipped" ${order.status === 'shipped' ? 'selected' : ''}>Shipped</option>
                        <option value="delivered" ${order.status === 'delivered' ? 'selected' : ''}>Delivered</option>
                        <option value="cancelled" ${order.status === 'cancelled' ? 'selected' : ''}>Cancelled</option>
                    </select>
                </div>
            </div>
        `).join('');
        
        container.innerHTML = `
            <h3>Recent Orders</h3>
            <div class="orders-list">${ordersHTML}</div>
        `;
    }
    
    renderLowStockAlerts(products) {
        const container = document.querySelector('.low-stock-alerts, #low-stock-alerts');
        if (!container) return;
        
        if (products.length === 0) {
            container.innerHTML = '<p>No low stock items</p>';
            return;
        }
        
        const alertsHTML = products.map(product => `
            <div class="stock-alert">
                <span class="product-name">${product.name}</span>
                <span class="stock-level ${product.stock_quantity === 0 ? 'out-of-stock' : 'low-stock'}">
                    ${product.stock_quantity} remaining
                </span>
            </div>
        `).join('');
        
        container.innerHTML = `
            <h3>Low Stock Alerts</h3>
            <div class="alerts-list">${alertsHTML}</div>
        `;
    }
    
    renderRevenueChart(monthlyData) {
        const container = document.querySelector('.revenue-chart, #revenue-chart');
        if (!container) return;
        
        // Simple text-based chart for now
        // In a real app, you'd use Chart.js or similar
        const chartHTML = monthlyData.slice(0, 6).reverse().map(item => `
            <div class="chart-item">
                <span class="chart-label">${item.month}</span>
                <div class="chart-bar">
                    <div class="chart-fill" style="width: ${Math.min(100, item.revenue / 1000 * 100)}%"></div>
                </div>
                <span class="chart-value">${this.api.formatCurrency(item.revenue)}</span>
            </div>
        `).join('');
        
        container.innerHTML = `
            <h3>Monthly Revenue (Last 6 Months)</h3>
            <div class="chart">${chartHTML}</div>
        `;
    }
    
    setupRealtimeUpdates() {
        // Refresh dashboard data every 5 minutes
        setInterval(() => {
            this.loadDashboardData();
        }, 5 * 60 * 1000);
    }
}

// Cart Page Integration
class CartPageIntegration {
    constructor(apiClient) {
        this.api = apiClient;
        this.init();
    }
    
    init() {
        this.renderCartPage();
        this.setupEventListeners();
    }
    
    async renderCartPage() {
        await this.api.loadCart();
        
        const cartContainer = document.querySelector('#cart-container, .cart-container');
        if (!cartContainer) return;
        
        if (!this.api.cart || this.api.cart.items.length === 0) {
            this.renderEmptyCart(cartContainer);
            return;
        }
        
        this.renderCartItems(cartContainer);
        this.renderCartSummary();
    }
    
    renderEmptyCart(container) {
        container.innerHTML = `
            <div class="empty-cart">
                <div class="empty-cart-icon">🍯</div>
                <h2>Your cart is empty</h2>
                <p>Discover our premium honey collection and add some sweetness to your life!</p>
                <a href="/Product_Listing_Page.html" class="btn btn-primary btn-large">
                    Explore Our Honey
                </a>
            </div>
        `;
    }
    
    renderCartItems(container) {
        const itemsHTML = this.api.cart.items.map(item => `
            <div class="cart-item" data-item-id="${item.id}">
                <div class="item-image">
                    <img src="${item.product.image_url || '/static/images/honey-placeholder.jpg'}" 
                         alt="${item.product.name}" 
                         loading="lazy">
                </div>
                <div class="item-details">
                    <h3 class="item-name">${item.product.name}</h3>
                    <p class="item-description">${item.product.short_description || ''}</p>
                    <div class="item-meta">
                        <span class="item-sku">SKU: ${item.product.sku}</span>
                        ${item.product.weight ? `<span class="item-weight">${item.product.weight}g</span>` : ''}
                    </div>
                </div>
                <div class="item-quantity">
                    <label>Quantity:</label>
                    <div class="quantity-controls">
                        <button class="qty-btn" onclick="cartIntegration.updateQuantity(${item.id}, ${item.quantity - 1})">
                            <span>−</span>
                        </button>
                        <input type="number" value="${item.quantity}" min="1" max="99" 
                               onchange="cartIntegration.updateQuantity(${item.id}, this.value)">
                        <button class="qty-btn" onclick="cartIntegration.updateQuantity(${item.id}, ${item.quantity + 1})">
                            <span>+</span>
                        </button>
                    </div>
                </div>
                <div class="item-price">
                    <div class="unit-price">${this.api.formatCurrency(item.price)} each</div>
                    <div class="total-price">${this.api.formatCurrency(item.price * item.quantity)}</div>
                </div>
                <div class="item-actions">
                    <button class="remove-btn" onclick="cartIntegration.removeItem(${item.id})">
                        <span>🗑️</span> Remove
                    </button>
                </div>
            </div>
        `).join('');
        
        container.innerHTML = `
            <div class="cart-header">
                <h1>Shopping Cart</h1>
                <span class="item-count">${this.api.cart.item_count} items</span>
            </div>
            <div class="cart-items">${itemsHTML}</div>
        `;
    }
    
    renderCartSummary() {
        const summaryContainer = document.querySelector('#cart-summary, .cart-summary');
        if (!summaryContainer) return;
        
        const cart = this.api.cart;
        const shipping = cart.subtotal >= 50 ? 0 : 5.99; // Free shipping over ₹50
        const tax = cart.subtotal * 0.08; // 8% tax
        const total = cart.subtotal + shipping + tax;
        
        summaryContainer.innerHTML = `
            <div class="summary-header">
                <h3>Order Summary</h3>
            </div>
            <div class="summary-line">
                <span>Subtotal (${cart.item_count} items)</span>
                <span>${this.api.formatCurrency(cart.subtotal)}</span>
            </div>
            <div class="summary-line">
                <span>Shipping</span>
                <span>${shipping === 0 ? 'FREE' : this.api.formatCurrency(shipping)}</span>
            </div>
            <div class="summary-line">
                <span>Tax</span>
                <span>${this.api.formatCurrency(tax)}</span>
            </div>
            <hr>
            <div class="summary-total">
                <span>Total</span>
                <span>${this.api.formatCurrency(total)}</span>
            </div>
            <div class="checkout-actions">
                <button class="btn btn-primary btn-large" onclick="cartIntegration.proceedToCheckout()">
                    Proceed to Checkout
                </button>
                <a href="/Product_Listing_Page.html" class="continue-shopping">
                    Continue Shopping
                </a>
            </div>
            ${cart.subtotal < 50 ? `
                <div class="shipping-notice">
                    <p>💡 Add ${this.api.formatCurrency(50 - cart.subtotal)} more for FREE shipping!</p>
                </div>
            ` : ''}
        `;
    }
    
    async updateQuantity(itemId, quantity) {
        try {
            quantity = Math.max(0, parseInt(quantity));
            
            if (quantity === 0) {
                await this.removeItem(itemId);
                return;
            }
            
            await this.api.updateCartItem(itemId, quantity);
            this.api.showNotification('Cart updated successfully', 'success');
            
        } catch (error) {
            this.api.showNotification(error.message, 'error');
            // Refresh cart to show correct quantities
            this.renderCartPage();
        }
    }
    
    async removeItem(itemId) {
        try {
            await this.api.removeFromCart(itemId);
            this.api.showNotification('Item removed from cart', 'success');
            
        } catch (error) {
            this.api.showNotification(error.message, 'error');
        }
    }
    
    async proceedToCheckout() {
        // Get cart data
        const cartData = JSON.parse(localStorage.getItem('alpine_cart') || '[]');
        if (!cartData || cartData.length === 0) {
            this.api.showNotification('Your cart is empty!', 'error');
            return;
        }

        // Get shipping info if saved
        const shippingInfo = JSON.parse(localStorage.getItem('shipping_info') || '{}');
        
        // Validate shipping address if on cart page
        const shipName = document.getElementById('shipName')?.value?.trim();
        const shipPhone = document.getElementById('shipPhone')?.value?.trim();
        
        if (document.getElementById('shipName') && (!shipName || !shipPhone)) {
            this.api.showNotification('Please fill in shipping address fields', 'error');
            const shippingSection = document.querySelector('.shipping-section');
            if (shippingSection) {
                shippingSection.scrollIntoView({ behavior: 'smooth' });
            }
            return;
        }

        // Calculate total
        const subtotal = cartData.reduce((sum, item) => sum + (parseFloat(item.price) * parseInt(item.quantity)), 0);
        
        // Apply promo discount if any
        let promoDiscount = 0;
        if (window.appliedPromo && window.appliedPromo.discount_amount) {
            promoDiscount = window.appliedPromo.discount_amount;
        }
        
        const total = Math.max(0, subtotal - promoDiscount);

        if (total <= 0) {
            this.api.showNotification('Invalid cart total', 'error');
            return;
        }

        // Show loading
        this.api.showNotification('Initiating payment...', 'info');

        try {
            // Get user info if logged in
            const user = JSON.parse(localStorage.getItem('alpine_user') || '{}');
            const userId = user.id || user.email || 'guest_' + Date.now();
            const phoneDigits = (shipPhone || shippingInfo.phone || '').replace(/\D/g, '');

            // Call payment initiation API
            const response = await fetch('/api/payment/initiate', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    amount: total,
                    mobile: phoneDigits.slice(-10),
                    user_id: userId,
                    email: user.email || '',
                    order_details: {
                        items: cartData,
                        shipping: shippingInfo,
                        subtotal: subtotal,
                        discount: promoDiscount,
                        promo_code: window.appliedPromo?.code || null,
                        total: total
                    }
                })
            });

            const data = await response.json();

            if (data.success && data.redirectUrl) {
                // Store transaction ID for verification later
                localStorage.setItem('pending_transaction_id', data.transactionId);
                localStorage.setItem('pending_order_amount', total.toString());
                
                // Redirect to PhonePe payment page
                this.api.showNotification('Redirecting to payment...', 'success');
                setTimeout(() => {
                    window.location.href = data.redirectUrl;
                }, 500);
            } else {
                throw new Error(data.error || 'Payment initiation failed');
            }

        } catch (error) {
            console.error('Checkout error:', error);
            this.api.showNotification(error.message || 'Payment failed. Please try again.', 'error');
        }
    }
    
    setupEventListeners() {
        // Listen for cart updates
        window.addEventListener('alpine:cartUpdated', () => {
            this.renderCartPage();
        });
    }
}

// Product Listing Page Integration
class ProductListingIntegration {
    constructor(apiClient) {
        this.api = apiClient;
        this.currentFilters = {};
        this.currentPage = 1;
        this.init();
    }
    
    init() {
        this.loadProducts();
        this.setupFilters();
        this.setupSearch();
        this.setupSorting();
    }
    
    async loadProducts(filters = {}) {
        try {
            const params = {
                page: this.currentPage,
                per_page: 12,
                ...this.currentFilters,
                ...filters
            };
            
            const response = await this.api.getProducts(params);
            this.renderProducts(response.products);
            this.renderPagination(response.pagination);
            
        } catch (error) {
            this.api.showNotification('Failed to load products', 'error');
        }
    }
    
    renderProducts(products) {
        const container = document.querySelector('#products-grid, .products-grid, #grid, .grid');
        if (!container) return;
        
        if (products.length === 0) {
            container.innerHTML = `
                <div class="no-products">
                    <h3>No products found</h3>
                    <p>Try adjusting your filters or search terms.</p>
                </div>
            `;
            return;
        }
        
        // Use the createProductCard function if it exists (from Product_Listing_Page.html)
        // Otherwise fall back to simple rendering
        if (typeof window.createProductCard === 'function') {
            // Clear existing products
            container.innerHTML = '';
            
            // Use the page's existing createProductCard function
            products.forEach((product, index) => {
                const productElement = window.createProductCard(product, index);
                container.appendChild(productElement);
            });
        } else {
            // Fallback rendering with links to product detail page
            const productsHTML = products.map((product, index) => `
                <article class="prod" data-product-id="${product.id}" data-visible="1" 
                         data-notes="${(product.floral_notes || []).join(' ')}"
                         data-texture="Smooth"
                         data-alt="${product.harvest_altitude || 3000}ft"
                         data-price="${product.price || 0}"
                         style="animation:pop .5s ease ${index*.08}s backwards">
                    ${product.is_featured ? '<span class="badge">Featured</span>' : ''}
                    ${product.stock_quantity === 0 ? '<span class="badge badge-danger">Out of Stock</span>' : ''}
                    <button class="wish" aria-pressed="false" aria-label="Add to wishlist">♡</button>
                    <a href="/Product_Detail_Page.html?product=${product.slug}" style="text-decoration:none;color:inherit;display:block;">
                        <figure class="media" aria-label="${product.name}">
                            ${product.image_url ? 
                                `<img src="${product.image_url}" alt="${product.name}" style="width:100%;height:100%;object-fit:cover;border-radius:12px;">` :
                                `<div class="jar">
                                    <div class="lid"></div>
                                    <div class="body"></div>
                                    <div class="label">${product.name.split(' ')[0] || 'Honey'}</div>
                                </div>`
                            }
                        </figure>
                    </a>
                    <div class="content">
                        <h3 class="title">
                            <a href="/Product_Detail_Page.html?product=${product.slug}" style="text-decoration:none;color:inherit;">
                                ${product.name}
                            </a>
                        </h3>
                        <p class="note">${product.short_description || product.description || 'Premium honey'}</p>
                        <div class="stars">${'★'.repeat(Math.round(product.average_rating || 5))} <span class="micro">(${product.review_count || 0})</span></div>
                        <div class="price">
                            <span class="now">₹${Number(product.price).toFixed(2)}</span>
                            ${product.compare_at_price ? `<span class="mrp">₹${Number(product.compare_at_price).toFixed(2)}</span>` : ''}
                        </div>
                        <div class="cta">
                            <button class="btn btn-primary btn-block" data-add="${product.name}" data-product-id="${product.id}" ${!product.is_in_stock || product.stock_quantity === 0 ? 'disabled' : ''}>
                                ${product.is_in_stock && product.stock_quantity > 0 ? 'Add to Cart' : 'Out of Stock'}
                            </button>
                            <button class="btn btn-outline" data-quick="${product.name}">Quick view</button>
                        </div>
                    </div>
                    <div class="hoverbar">
                        <span class="micro">🌿 Organic</span>
                        ${product.sku ? `<span class="micro">SKU: ${product.sku}</span>` : ''}
                        <button class="btn btn-outline" data-compare="${product.name}">Detailed View</button>
                    </div>
                </article>
            `).join('');
            
            container.innerHTML = productsHTML;
        }
        
        // Re-bind dynamic events for newly created products
        if (typeof window.bindDynamicCardEvents === 'function') {
            window.bindDynamicCardEvents(container);
        }
    }
    
    renderStars(rating) {
        const fullStars = Math.floor(rating);
        const hasHalfStar = rating % 1 >= 0.5;
        const emptyStars = 5 - fullStars - (hasHalfStar ? 1 : 0);
        
        return '★'.repeat(fullStars) + 
               (hasHalfStar ? '☆' : '') + 
               '☆'.repeat(emptyStars);
    }
    
    renderPagination(pagination) {
        const container = document.querySelector('#pagination, .pagination');
        if (!container) return;
        
        let paginationHTML = '';
        
        if (pagination.has_prev) {
            paginationHTML += `<button onclick="productListingIntegration.goToPage(${pagination.page - 1})">Previous</button>`;
        }
        
        for (let i = 1; i <= pagination.pages; i++) {
            if (i === pagination.page) {
                paginationHTML += `<button class="active">${i}</button>`;
            } else {
                paginationHTML += `<button onclick="productListingIntegration.goToPage(${i})">${i}</button>`;
            }
        }
        
        if (pagination.has_next) {
            paginationHTML += `<button onclick="productListingIntegration.goToPage(${pagination.page + 1})">Next</button>`;
        }
        
        container.innerHTML = paginationHTML;
    }
    
    async addToCart(productId) {
        try {
            await this.api.addToCart(productId, 1);
            this.api.showNotification('Added to cart successfully!', 'success');
            
        } catch (error) {
            this.api.showNotification(error.message, 'error');
        }
    }
    
    quickView(productId) {
        // Implement quick view modal
        this.api.showNotification('Quick view coming soon!', 'info');
    }
    
    goToPage(page) {
        this.currentPage = page;
        this.loadProducts();
        
        // Scroll to top of products
        const container = document.querySelector('#products-grid, .products-grid, #grid, .grid');
        if (container) {
            container.scrollIntoView({ behavior: 'smooth' });
        }
    }
    
    setupFilters() {
        // Category filter
        const categoryFilter = document.querySelector('#category-filter');
        if (categoryFilter) {
            categoryFilter.addEventListener('change', (e) => {
                this.currentFilters.category_id = e.target.value || undefined;
                this.currentPage = 1;
                this.loadProducts();
            });
        }
        
        // Price range filter
        const minPriceInput = document.querySelector('#min-price');
        const maxPriceInput = document.querySelector('#max-price');
        
        if (minPriceInput && maxPriceInput) {
            const updatePriceFilter = this.api.debounce(() => {
                this.currentFilters.min_price = minPriceInput.value || undefined;
                this.currentFilters.max_price = maxPriceInput.value || undefined;
                this.currentPage = 1;
                this.loadProducts();
            }, 500);
            
            minPriceInput.addEventListener('input', updatePriceFilter);
            maxPriceInput.addEventListener('input', updatePriceFilter);
        }
    }
    
    setupSearch() {
        const searchInput = document.querySelector('#product-search, .product-search');
        if (!searchInput) return;
        
        const searchProducts = this.api.debounce((query) => {
            this.currentFilters.search = query || undefined;
            this.currentPage = 1;
            this.loadProducts();
        }, 300);
        
        searchInput.addEventListener('input', (e) => {
            searchProducts(e.target.value.trim());
        });
    }
    
    setupSorting() {
        const sortSelect = document.querySelector('#sort-by');
        if (!sortSelect) return;
        
        sortSelect.addEventListener('change', (e) => {
            this.currentFilters.sort = e.target.value;
            this.currentPage = 1;
            this.loadProducts();
        });
    }
}

// Product Detail Page Integration
class ProductDetailIntegration {
    constructor(apiClient) {
        this.api = apiClient;
        this.product = null;
        this.selectedQuantity = 1;
        this.init();
    }
    
    init() {
        const urlParams = new URLSearchParams(window.location.search);
        const productSlug = urlParams.get('slug') || urlParams.get('product');
        
        if (productSlug) {
            this.loadProduct(productSlug);
        } else {
            this.showProductNotFound();
        }
    }
    
    async loadProduct(slug) {
        try {
            const response = await this.api.getProduct(slug);
            this.product = response.product;
            this.renderProductDetail();
            
        } catch (error) {
            this.showProductNotFound();
        }
    }
    
    showProductNotFound() {
        const container = document.querySelector('#product-detail-container, .product-detail-container');
        if (container) {
            container.innerHTML = `
                <div class="product-not-found">
                    <h2>Product Not Found</h2>
                    <p>Sorry, the product you're looking for doesn't exist or is no longer available.</p>
                    <a href="/Product_Listing_Page.html" class="btn btn-primary">Browse All Products</a>
                </div>
            `;
        }
    }
    
    renderProductDetail() {
        const container = document.querySelector('#product-detail-container, .product-detail-container');
        if (!container) return;
        
        const product = this.product;
        
        container.innerHTML = `
            <div class="product-detail-layout">
                <div class="product-images">
                    <div class="main-image">
                        <img src="${product.image_url || '/static/images/honey-placeholder.jpg'}" 
                             alt="${product.name}" 
                             id="main-product-image">
                    </div>
                    ${product.gallery_images && product.gallery_images.length > 0 ? `
                        <div class="image-thumbnails">
                            ${product.gallery_images.map((img, index) => `
                                <img src="${img}" 
                                     alt="${product.name}" 
                                     onclick="productDetailIntegration.changeMainImage('${img}')"
                                     class="thumbnail ${index === 0 ? 'active' : ''}">
                            `).join('')}
                        </div>
                    ` : ''}
                </div>
                
                <div class="product-info">
                    <div class="product-header">
                        <h1>${product.name}</h1>
                        <div class="product-meta">
                            <span class="product-sku">SKU: ${product.sku}</span>
                            ${product.harvest_location ? `<span class="product-origin">Origin: ${product.harvest_location}</span>` : ''}
                        </div>
                    </div>
                    
                    <div class="product-rating">
                        ${this.renderStars(product.average_rating)}
                        <span class="review-count">${product.review_count} customer reviews</span>
                    </div>
                    
                    <div class="product-price">
                        ${product.compare_at_price ? `<span class="original-price">${this.api.formatCurrency(product.compare_at_price)}</span>` : ''}
                        <span class="current-price">${this.api.formatCurrency(product.price)}</span>
                        ${product.compare_at_price ? `<span class="savings">Save ${this.api.formatCurrency(product.compare_at_price - product.price)}</span>` : ''}
                    </div>
                    
                    <div class="product-description">
                        <p>${product.short_description}</p>
                    </div>
                    
                    <div class="product-attributes">
                        ${product.weight ? `<div class="attribute"><strong>Weight:</strong> ${product.weight}g</div>` : ''}
                        ${product.volume ? `<div class="attribute"><strong>Volume:</strong> ${product.volume}ml</div>` : ''}
                        ${product.harvest_altitude ? `<div class="attribute"><strong>Altitude:</strong> ${product.harvest_altitude}m</div>` : ''}
                        ${product.harvest_season ? `<div class="attribute"><strong>Harvest Season:</strong> ${product.harvest_season}</div>` : ''}
                    </div>
                    
                    <div class="purchase-section">
                        <div class="quantity-selector">
                            <label>Quantity:</label>
                            <div class="quantity-controls">
                                <button onclick="productDetailIntegration.changeQuantity(-1)">−</button>
                                <input type="number" value="1" min="1" max="99" id="quantity-input" 
                                       onchange="productDetailIntegration.setQuantity(this.value)">
                                <button onclick="productDetailIntegration.changeQuantity(1)">+</button>
                            </div>
                        </div>
                        
                        <div class="stock-info">
                            ${product.stock_quantity > 10 ? 
                                '<span class="in-stock">✓ In Stock</span>' : 
                                product.stock_quantity > 0 ? 
                                `<span class="low-stock">Only ${product.stock_quantity} left in stock</span>` :
                                '<span class="out-of-stock">Out of Stock</span>'
                            }
                        </div>
                        
                        <div class="purchase-buttons">
                            <button class="btn btn-primary btn-large add-to-cart" 
                                    onclick="productDetailIntegration.addToCart()"
                                    ${product.stock_quantity === 0 ? 'disabled' : ''}>
                                Add to Cart - ${this.api.formatCurrency(product.price)}
                            </button>
                            <button class="btn btn-secondary wishlist-btn" 
                                    onclick="productDetailIntegration.addToWishlist()">
                                ♡ Add to Wishlist
                            </button>
                        </div>
                    </div>
                </div>
            </div>
            
            <div class="product-details-tabs">
                <div class="tab-buttons">
                    <button class="tab-button active" onclick="productDetailIntegration.showTab('description')">Description</button>
                    <button class="tab-button" onclick="productDetailIntegration.showTab('reviews')">Reviews (${product.review_count})</button>
                    <button class="tab-button" onclick="productDetailIntegration.showTab('shipping')">Shipping Info</button>
                </div>
                
                <div class="tab-content">
                    <div class="tab-panel active" id="description-tab">
                        <div class="product-long-description">
                            ${product.description || 'No detailed description available.'}
                        </div>
                        
                        ${product.floral_notes && product.floral_notes.length > 0 ? `
                            <div class="floral-notes">
                                <h4>Flavor Notes</h4>
                                <div class="notes-list">
                                    ${product.floral_notes.map(note => `<span class="note-tag">${note}</span>`).join('')}
                                </div>
                            </div>
                        ` : ''}
                        
                        ${product.nutritional_info ? `
                            <div class="nutritional-info">
                                <h4>Nutritional Information</h4>
                                <div class="nutrition-table">
                                    ${Object.entries(product.nutritional_info).map(([key, value]) => 
                                        `<div class="nutrition-row"><span>${key}:</span><span>${value}</span></div>`
                                    ).join('')}
                                </div>
                            </div>
                        ` : ''}
                    </div>
                    
                    <div class="tab-panel" id="reviews-tab">
                        <div id="reviews-section">
                            <div class="reviews-summary">
                                <div class="average-rating">
                                    <span class="rating-number">${product.average_rating.toFixed(1)}</span>
                                    <div class="rating-stars">${this.renderStars(product.average_rating)}</div>
                                    <span class="review-count">Based on ${product.review_count} reviews</span>
                                </div>
                            </div>
                            
                            <div class="reviews-list" id="reviews-list">
                                ${this.renderReviews(product.reviews || [])}
                            </div>
                            
                            <div class="write-review-section">
                                <h4>Write a Review</h4>
                                <form id="review-form">
                                    <div class="form-group">
                                        <label>Rating:</label>
                                        <div class="rating-input">
                                            ${[5,4,3,2,1].map(rating => `
                                                <input type="radio" name="rating" value="${rating}" id="rating-${rating}">
                                                <label for="rating-${rating}">★</label>
                                            `).join('')}
                                        </div>
                                    </div>
                                    <div class="form-group">
                                        <label>Title:</label>
                                        <input type="text" name="title" required>
                                    </div>
                                    <div class="form-group">
                                        <label>Review:</label>
                                        <textarea name="comment" rows="4" required></textarea>
                                    </div>
                                    <button type="submit" class="btn btn-primary">Submit Review</button>
                                </form>
                            </div>
                        </div>
                    </div>
                    
                    <div class="tab-panel" id="shipping-tab">
                        <div class="shipping-info">
                            <h4>Shipping Information</h4>
                            <ul>
                                <li>Free shipping on orders over ₹50</li>
                                <li>Standard delivery: 3-5 business days</li>
                                <li>Express delivery: 1-2 business days (additional charges apply)</li>
                                <li>All honey products are carefully packaged to prevent breakage</li>
                                <li>Tracking information provided for all orders</li>
                            </ul>
                            
                            <h4>Return Policy</h4>
                            <ul>
                                <li>30-day return policy on unopened products</li>
                                <li>Contact customer service for returns</li>
                                <li>Original receipt required</li>
                            </ul>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        this.setupReviewForm();
    }
    
    renderStars(rating) {
        const fullStars = Math.floor(rating);
        const hasHalfStar = rating % 1 >= 0.5;
        const emptyStars = 5 - fullStars - (hasHalfStar ? 1 : 0);
        
        return '★'.repeat(fullStars) + 
               (hasHalfStar ? '☆' : '') + 
               '☆'.repeat(emptyStars);
    }
    
    renderReviews(reviews) {
        if (!reviews || reviews.length === 0) {
            return '<p>No reviews yet. Be the first to review this product!</p>';
        }
        
        return reviews.map(review => `
            <div class="review-item">
                <div class="review-header">
                    <div class="review-rating">${this.renderStars(review.rating)}</div>
                    <div class="review-title">${review.title}</div>
                    <div class="review-date">${new Date(review.created_at).toLocaleDateString()}</div>
                </div>
                <div class="review-content">
                    <p>${review.comment}</p>
                </div>
            </div>
        `).join('');
    }
    
    changeMainImage(imageSrc) {
        const mainImage = document.getElementById('main-product-image');
        if (mainImage) {
            mainImage.src = imageSrc;
        }
        
        // Update thumbnail active state
        document.querySelectorAll('.thumbnail').forEach(thumb => thumb.classList.remove('active'));
        event.target.classList.add('active');
    }
    
    changeQuantity(delta) {
        this.selectedQuantity = Math.max(1, Math.min(99, this.selectedQuantity + delta));
        const input = document.getElementById('quantity-input');
        if (input) {
            input.value = this.selectedQuantity;
        }
    }
    
    setQuantity(value) {
        this.selectedQuantity = Math.max(1, Math.min(99, parseInt(value) || 1));
        const input = document.getElementById('quantity-input');
        if (input) {
            input.value = this.selectedQuantity;
        }
    }
    
    async addToCart() {
        try {
            await this.api.addToCart(this.product.id, this.selectedQuantity);
            this.api.showNotification(`${this.selectedQuantity} x ${this.product.name} added to cart!`, 'success');
            
        } catch (error) {
            this.api.showNotification(error.message, 'error');
        }
    }
    
    addToWishlist() {
        // Placeholder for wishlist functionality
        this.api.showNotification('Wishlist feature coming soon!', 'info');
    }
    
    showTab(tabName) {
        // Remove active class from all tabs
        document.querySelectorAll('.tab-button').forEach(btn => btn.classList.remove('active'));
        document.querySelectorAll('.tab-panel').forEach(panel => panel.classList.remove('active'));
        
        // Add active class to selected tab
        event.target.classList.add('active');
        document.getElementById(`${tabName}-tab`).classList.add('active');
    }
    
    setupReviewForm() {
        const reviewForm = document.getElementById('review-form');
        if (!reviewForm) return;
        
        reviewForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            
            const formData = new FormData(reviewForm);
            const reviewData = {
                rating: parseInt(formData.get('rating')),
                title: formData.get('title'),
                comment: formData.get('comment')
            };
            
            if (!reviewData.rating) {
                this.api.showNotification('Please select a rating', 'error');
                return;
            }
            
            try {
                await this.api.addProductReview(this.product.id, reviewData);
                this.api.showNotification('Review submitted successfully!', 'success');
                reviewForm.reset();
                
                // Reload product to show new review
                this.loadProduct(this.product.slug);
                
            } catch (error) {
                this.api.showNotification(error.message, 'error');
            }
        });
    }
}

// Blog Page Integration
class BlogPageIntegration {
    constructor(apiClient) {
        this.api = apiClient;
        this.currentPage = 1;
        this.currentFilters = {};
        this.init();
    }
    
    init() {
        // Wait for API to be ready before loading blog posts
        if (window.alpineAPI && window.alpineAPI.initialized) {
            this.loadBlogPosts();
        } else {
            // Wait for API initialization
            window.addEventListener('alpine:apiReady', () => {
                this.loadBlogPosts();
            });
        }
        
        // Setup real-time sync listeners
        this.setupSyncListeners();
        
        this.setupSearch();
        this.setupTagFilter();
    }
    
    /**
     * Setup real-time synchronization listeners
     */
    setupSyncListeners() {
        // Listen for post creation (optimistic + confirmed)
        window.addEventListener('blogSync:post:creating', (e) => {
            this.handleOptimisticCreate(e.detail);
        });
        
        window.addEventListener('blogSync:post:created', (e) => {
            this.handlePostCreated(e.detail);
        });
        
        window.addEventListener('blogSync:post:create-failed', (e) => {
            this.handleCreateFailed(e.detail);
        });
        
        // Listen for post updates
        window.addEventListener('blogSync:post:updating', (e) => {
            this.handleOptimisticUpdate(e.detail);
        });
        
        window.addEventListener('blogSync:post:updated', (e) => {
            this.handlePostUpdated(e.detail);
        });
        
        window.addEventListener('blogSync:post:update-failed', (e) => {
            this.handleUpdateFailed(e.detail);
        });
        
        window.addEventListener('blogSync:post:update-rollback', (e) => {
            this.handleUpdateRollback(e.detail);
        });
        
        // Listen for post deletion
        window.addEventListener('blogSync:post:deleting', (e) => {
            this.handleOptimisticDelete(e.detail);
        });
        
        window.addEventListener('blogSync:post:deleted', (e) => {
            this.handlePostDeleted(e.detail);
        });
        
        window.addEventListener('blogSync:post:delete-failed', (e) => {
            this.handleDeleteFailed(e.detail);
        });
        
        window.addEventListener('blogSync:post:delete-rollback', (e) => {
            this.handleDeleteRollback(e.detail);
        });
        
        // Listen for bulk sync
        window.addEventListener('blogSync:posts:synced', (e) => {
            this.handlePostsSynced(e.detail);
        });
        
        // Network status
        window.addEventListener('blogSync:network:online', () => {
            this.api.showNotification('🌐 Back online - syncing latest posts', 'success');
            this.loadBlogPosts();
        });
        
        window.addEventListener('blogSync:network:offline', () => {
            this.api.showNotification('📵 You are offline - changes will sync when back online', 'info');
        });
    }
    
    /**
     * Handle optimistic post creation (immediate UI update)
     */
    handleOptimisticCreate(post) {
        console.log('Optimistic create:', post);
        this.prependOptimisticPost(post);
    }
    
    /**
     * Handle confirmed post creation
     */
    handlePostCreated(post) {
        console.log('Post created:', post);
        this.api.showNotification(`✅ Post "${post.title}" published successfully!`, 'success');
        this.replaceOptimisticPost(post);
    }
    
    /**
     * Handle create failure
     */
    handleCreateFailed(data) {
        this.api.showNotification(`❌ Failed to create post: ${data.error}`, 'error');
        this.removeOptimisticPost(data.operationId);
    }
    
    /**
     * Handle optimistic post update
     */
    handleOptimisticUpdate(post) {
        console.log('Optimistic update:', post);
        this.updatePostInUI(post);
    }
    
    /**
     * Handle confirmed post update
     */
    handlePostUpdated(post) {
        console.log('Post updated:', post);
        this.api.showNotification(`✅ Post "${post.title}" updated successfully!`, 'success');
        this.updatePostInUI(post);
    }
    
    /**
     * Handle update failure
     */
    handleUpdateFailed(data) {
        this.api.showNotification(`❌ Failed to update post: ${data.error}`, 'error');
    }
    
    /**
     * Handle update rollback
     */
    handleUpdateRollback(post) {
        console.log('Rolling back update:', post);
        this.updatePostInUI(post);
    }
    
    /**
     * Handle optimistic post deletion
     */
    handleOptimisticDelete(data) {
        console.log('Optimistic delete:', data);
        this.removePostFromUI(data.id);
    }
    
    /**
     * Handle confirmed post deletion
     */
    handlePostDeleted(data) {
        console.log('Post deleted:', data);
        this.api.showNotification('✅ Post deleted successfully!', 'success');
        this.removePostFromUI(data.id);
    }
    
    /**
     * Handle delete failure
     */
    handleDeleteFailed(data) {
        this.api.showNotification(`❌ Failed to delete post: ${data.error}`, 'error');
    }
    
    /**
     * Handle delete rollback
     */
    handleDeleteRollback(post) {
        console.log('Rolling back delete:', post);
        this.prependOptimisticPost(post);
    }
    
    /**
     * Handle bulk posts sync
     */
    handlePostsSynced(response) {
        console.log('Posts synced:', response.posts.length, 'posts');
        // Optionally reload if on first page
        if (this.currentPage === 1) {
            this.renderBlogPosts(response.posts);
            this.renderPagination(response.pagination);
        }
    }
    
    /**
     * Prepend optimistic post to UI
     */
    prependOptimisticPost(post) {
        const container = document.querySelector('#blog-posts-container, .blog-posts-container');
        if (!container) return;
        
        const postHTML = this.createPostHTML(post);
        container.insertAdjacentHTML('afterbegin', postHTML);
        
        // Add visual indicator for optimistic posts
        const postElement = container.querySelector(`[data-post-id="${post.id}"]`);
        if (postElement) {
            postElement.classList.add('optimistic-post');
            postElement.style.opacity = '0.7';
        }
    }
    
    /**
     * Replace optimistic post with real data
     */
    replaceOptimisticPost(post) {
        const container = document.querySelector('#blog-posts-container, .blog-posts-container');
        if (!container) return;
        
        // Find and remove optimistic posts (they have temporary IDs)
        const optimisticPosts = container.querySelectorAll('.optimistic-post');
        optimisticPosts.forEach(el => el.remove());
        
        // Reload to get proper data
        this.loadBlogPosts();
    }
    
    /**
     * Remove optimistic post
     */
    removeOptimisticPost(operationId) {
        const container = document.querySelector('#blog-posts-container, .blog-posts-container');
        if (!container) return;
        
        const postElement = container.querySelector(`[data-post-id="${operationId}"]`);
        if (postElement) {
            postElement.style.transition = 'opacity 0.3s';
            postElement.style.opacity = '0';
            setTimeout(() => postElement.remove(), 300);
        }
    }
    
    /**
     * Update post in UI
     */
    updatePostInUI(post) {
        const container = document.querySelector('#blog-posts-container, .blog-posts-container');
        if (!container) return;
        
        const postElement = container.querySelector(`[data-post-id="${post.id}"]`);
        if (postElement) {
            const newPostHTML = this.createPostHTML(post);
            const tempDiv = document.createElement('div');
            tempDiv.innerHTML = newPostHTML;
            postElement.replaceWith(tempDiv.firstElementChild);
        }
    }
    
    /**
     * Remove post from UI
     */
    removePostFromUI(postId) {
        const container = document.querySelector('#blog-posts-container, .blog-posts-container');
        if (!container) return;
        
        const postElement = container.querySelector(`[data-post-id="${postId}"]`);
        if (postElement) {
            postElement.style.transition = 'opacity 0.3s';
            postElement.style.opacity = '0';
            setTimeout(() => postElement.remove(), 300);
        }
    }
    
    /**
     * Create post HTML (extracted for reuse)
     */
    createPostHTML(post) {
        return `
            <article class="blog-post-card ${post._optimistic ? 'optimistic-post' : ''}" data-post-id="${post.id}">
                <div class="post-image">
                    <img src="${post.image_url || '/static/images/blog-placeholder.svg'}" 
                         alt="${post.title}" 
                         loading="lazy">
                    ${post._optimistic ? '<div class="optimistic-badge">Saving...</div>' : ''}
                </div>
                <div class="post-content">
                    <div class="post-meta">
                        <span class="post-date">${new Date(post.published_at || post.created_at).toLocaleDateString()}</span>
                        <span class="post-author">By ${post.author}</span>
                    </div>
                    <h2 class="post-title">
                        <a href="/blog-post.html?post=${post.slug || post.id}">${post.title}</a>
                    </h2>
                    <p class="post-excerpt">${post.excerpt || ''}</p>
                    <div class="post-tags">
                        ${post.tags ? post.tags.map(tag => 
                            `<span class="tag" onclick="blogPageIntegration.filterByTag('${tag}')">${tag}</span>`
                        ).join('') : ''}
                    </div>
                    <a href="/blog-post.html?post=${post.slug || post.id}" class="read-more-btn">Read More</a>
                </div>
            </article>
        `;
    }
    
    async loadBlogPosts(filters = {}) {
        try {
            const params = {
                page: this.currentPage,
                per_page: 6,
                ...this.currentFilters,
                ...filters
            };
            
            const response = await this.api.getBlogPosts(params);
            this.renderBlogPosts(response.posts);
            this.renderPagination(response.pagination);
            
        } catch (error) {
            this.api.showNotification('Failed to load blog posts', 'error');
        }
    }
    
    renderBlogPosts(posts) {
        const container = document.querySelector('#blog-posts-container, .blog-posts-container');
        if (!container) return;
        
        if (posts.length === 0) {
            container.innerHTML = `
                <div class="no-posts">
                    <h3>No blog posts found</h3>
                    <p>Try adjusting your search terms or check back later for new content.</p>
                </div>
            `;
            return;
        }
        
        const postsHTML = posts.map(post => this.createPostHTML(post)).join('');
        container.innerHTML = postsHTML;
    }
    
    renderPagination(pagination) {
        const container = document.querySelector('#blog-pagination, .blog-pagination');
        if (!container) return;
        
        let paginationHTML = '';
        
        if (pagination.has_prev) {
            paginationHTML += `<button onclick="blogPageIntegration.goToPage(${pagination.page - 1})">Previous</button>`;
        }
        
        for (let i = 1; i <= pagination.pages; i++) {
            if (i === pagination.page) {
                paginationHTML += `<button class="active">${i}</button>`;
            } else {
                paginationHTML += `<button onclick="blogPageIntegration.goToPage(${i})">${i}</button>`;
            }
        }
        
        if (pagination.has_next) {
            paginationHTML += `<button onclick="blogPageIntegration.goToPage(${pagination.page + 1})">Next</button>`;
        }
        
        container.innerHTML = paginationHTML;
    }
    
    goToPage(page) {
        this.currentPage = page;
        this.loadBlogPosts();
        
        // Scroll to top of blog posts
        const container = document.querySelector('#blog-posts-container, .blog-posts-container');
        if (container) {
            container.scrollIntoView({ behavior: 'smooth' });
        }
    }
    
    setupSearch() {
        const searchInput = document.querySelector('#blog-search, .blog-search');
        if (!searchInput) return;
        
        const searchPosts = this.api.debounce((query) => {
            this.currentFilters.search = query || undefined;
            this.currentPage = 1;
            this.loadBlogPosts();
        }, 300);
        
        searchInput.addEventListener('input', (e) => {
            searchPosts(e.target.value.trim());
        });
    }
    
    setupTagFilter() {
        const tagSelect = document.querySelector('#tag-filter');
        if (!tagSelect) return;
        
        tagSelect.addEventListener('change', (e) => {
            this.filterByTag(e.target.value);
        });
    }
    
    filterByTag(tag) {
        this.currentFilters.tag = tag || undefined;
        this.currentPage = 1;
        this.loadBlogPosts();
    }
}

// Promo Code Admin Integration
class PromoCodeAdminIntegration {
    constructor(apiClient) {
        this.api = apiClient;
        this.init();
    }
    
    init() {
        // No admin access check required for promo codes page
        // This page works with local data only, no backend API calls on init
        console.log('🎫 Promo Code Admin Page - Local Mode (No Authentication Required)');
        this.setupPromoCodeForm();
    }
    
    checkAdminAccess() {
        if (!this.api.isAuthenticated) {
            this.api.redirectToLogin(window.location.pathname);
            return;
        }
    }
    
    async loadPromoCodeData() {
        // This page uses local data only - no API calls
        // If you need backend integration, user must be authenticated first
        if (!this.api.isAuthenticated) {
            console.log('Promo code admin page running in local mode');
            return;
        }
        
        try {
            const response = await this.api.getPromoCodeStats();
            this.renderPromoCodeDashboard(response);
        } catch (error) {
            console.warn('Failed to load promo code data from API:', error);
            // Don't show error notification - page works fine without backend
        }
    }
    
    renderPromoCodeDashboard(data) {
        const container = document.querySelector('#promo-code-dashboard, .promo-code-dashboard');
        if (!container) return;
        
        const statsHTML = `
            <div class="promo-stats">
                <div class="stat-card">
                    <h3>Total Codes</h3>
                    <span class="stat-value">${data.stats.total_codes}</span>
                </div>
                <div class="stat-card">
                    <h3>Active Codes</h3>
                    <span class="stat-value">${data.stats.active_codes}</span>
                </div>
                <div class="stat-card">
                    <h3>Total Uses</h3>
                    <span class="stat-value">${data.stats.total_uses}</span>
                </div>
                <div class="stat-card">
                    <h3>Total Discount Given</h3>
                    <span class="stat-value">${this.api.formatCurrency(data.stats.total_discount_given)}</span>
                </div>
            </div>
        `;
        
        const codesListHTML = data.promo_codes.map(code => `
            <tr>
                <td>${code.code}</td>
                <td>${code.discount_type === 'percentage' ? code.discount_value + '%' : this.api.formatCurrency(code.discount_value)}</td>
                <td>${code.used_count}</td>
                <td>${code.maximum_uses || 'Unlimited'}</td>
                <td>${code.expires_at ? new Date(code.expires_at).toLocaleDateString() : 'No expiry'}</td>
                <td>${code.is_active ? '✅ Active' : '❌ Inactive'}</td>
            </tr>
        `).join('');
        
        container.innerHTML = `
            ${statsHTML}
            <div class="promo-codes-table">
                <h3>All Promo Codes</h3>
                <table>
                    <thead>
                        <tr>
                            <th>Code</th>
                            <th>Discount</th>
                            <th>Used</th>
                            <th>Max Uses</th>
                            <th>Expires</th>
                            <th>Status</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${codesListHTML}
                    </tbody>
                </table>
            </div>
        `;
    }
    
    setupPromoCodeForm() {
        const form = document.querySelector('#create-promo-form, .create-promo-form');
        if (!form) return;
        
        form.addEventListener('submit', async (e) => {
            e.preventDefault();
            
            const formData = new FormData(form);
            const promoData = {
                code: formData.get('code').toUpperCase(),
                discount_type: formData.get('discount_type'),
                discount_value: parseFloat(formData.get('discount_value')),
                minimum_order_amount: parseFloat(formData.get('minimum_order_amount')) || 0,
                maximum_uses: parseInt(formData.get('maximum_uses')) || null,
                expires_at: formData.get('expires_at') || null
            };
            
            try {
                await this.api.createPromoCode(promoData);
                this.api.showNotification('Promo code created successfully!', 'success');
                form.reset();
                this.loadPromoCodeData();
                
            } catch (error) {
                this.api.showNotification(error.message, 'error');
            }
        });
    }
}

// Initialize page-specific integrations based on current page
/**
 * Initialize page integrations using the provided API client.
 * This function is safe to call only after `window.alpineAPI` is available.
 */
function initializePageIntegrations(api) {
    // defensive: require an api instance
    if (!api) return;

    var currentPage = (typeof api.getCurrentPageName === 'function') ? api.getCurrentPageName() : window.location.pathname.split('/').pop();

    // Store integration instances globally for access from onclick handlers
    switch (currentPage) {
        case 'login.html':
            window.loginIntegration = new LoginPageIntegration(api);
            break;
        case 'admin.html':
            window.adminIntegration = new AdminDashboardIntegration(api);
            break;
        case 'honeyCart.html':
            // Disabled - honeyCart.html has its own custom cart rendering
            // window.cartIntegration = new CartPageIntegration(api);
            console.log('🛒 Cart page integration disabled - using custom rendering');
            break;
        case 'Product_Listing_Page.html':
            window.productListingIntegration = new ProductListingIntegration(api);
            break;
        case 'Product_Detail_Page.html':
            window.productDetailIntegration = new ProductDetailIntegration(api);
            break;
        case 'honeyBlog.html':
            window.blogPageIntegration = new BlogPageIntegration(api);
            break;
        case 'promocodeadmin.html':
            window.promoCodeAdminIntegration = new PromoCodeAdminIntegration(api);
            break;
    }
}

// Global function for updating order status (called from admin dashboard)
async function updateOrderStatus(orderId, status) {
    try {
        // Use safe wrapper if available
        if (window.safeAlpineCall) {
            await window.safeAlpineCall(function(api){
                return api.updateOrderStatus(orderId, status);
            });
            if (window.safeShowNotification) {
                window.safeShowNotification('Order status updated successfully', 'success');
            }
        } else if (window.alpineAPI && typeof window.alpineAPI.updateOrderStatus === 'function') {
            await window.alpineAPI.updateOrderStatus(orderId, status);
            window.alpineAPI.showNotification('Order status updated successfully', 'success');
        } else {
            throw new Error('Order API not available');
        }

        if (window.adminIntegration) {
            if (typeof window.adminIntegration.loadDashboardData === 'function') {
                window.adminIntegration.loadDashboardData();
            }
        }
    } catch (error) {
        if (window.safeShowNotification) {
            window.safeShowNotification(error.message, 'error');
        } else if (window.alpineAPI && typeof window.alpineAPI.showNotification === 'function') {
            window.alpineAPI.showNotification(error.message, 'error');
        } else {
            console.error('updateOrderStatus error:', error);
        }
    }
}

// Initialize when DOM is ready
// Initialize when DOM is ready and when alpine API is available.
function whenDomReady(callback){
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', callback);
    } else {
        callback();
    }
}

whenDomReady(function(){
    // If alpineAPI already present, initialize immediately
    if (window.alpineAPI) {
        initializePageIntegrations(window.alpineAPI);
        return;
    }

    // Otherwise wait for the cart-error-fix or alpine-api to dispatch readiness
    var onReady = function(){
        if (window.alpineAPI) {
            initializePageIntegrations(window.alpineAPI);
        }
        window.removeEventListener('alpine:api-ready', onReady);
    };

    window.addEventListener('alpine:api-ready', onReady);

    // Fallback: if alpineAPI doesn't appear after some time, poll briefly
    var pollCount = 0;
    var pollMax = 50; // ~5 seconds
    var pollInterval = setInterval(function(){
        pollCount++;
        if (window.alpineAPI) {
            clearInterval(pollInterval);
            initializePageIntegrations(window.alpineAPI);
        } else if (pollCount >= pollMax) {
            clearInterval(pollInterval);
            console.warn('initializePageIntegrations: alpineAPI not available after timeout');
        }
    }, 100);
});