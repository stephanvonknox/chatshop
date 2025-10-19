/**
 * Alpine Gold Honey Frontend API Integration
 * ==========================================
 * 
 * JavaScript functions to integrate the existing HTML frontend
 * with the Python Flask backend API.
 */

class AlpineGoldAPI {
    constructor(baseURL = 'http://localhost:5000/api') {
        this.baseURL = baseURL;
        this.cart = null;
    }

    /**
     * Make HTTP request to API
     */
    async request(endpoint, options = {}) {
        const url = `${this.baseURL}${endpoint}`;
        const config = {
            credentials: 'include', // Include cookies for session
            headers: {
                'Content-Type': 'application/json',
                ...options.headers
            },
            ...options
        };

        try {
            const response = await fetch(url, config);
            
            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.error || `HTTP ${response.status}`);
            }
            
            return await response.json();
        } catch (error) {
            console.error(`API Error (${endpoint}):`, error);
            throw error;
        }
    }

    // Product Methods
    async getProducts(filters = {}) {
        const params = new URLSearchParams(filters).toString();
        const endpoint = `/products${params ? `?${params}` : ''}`;
        return await this.request(endpoint);
    }

    async getProduct(slug) {
        return await this.request(`/products/${slug}`);
    }

    async addProductReview(productId, review) {
        return await this.request(`/products/${productId}/reviews`, {
            method: 'POST',
            body: JSON.stringify(review)
        });
    }

    // Category Methods
    async getCategories() {
        return await this.request('/categories');
    }

    // Cart Methods
    async getCart() {
        const response = await this.request('/cart');
        this.cart = response.cart;
        return response;
    }

    async addToCart(productId, quantity = 1) {
        const response = await this.request('/cart/add', {
            method: 'POST',
            body: JSON.stringify({ product_id: productId, quantity })
        });
        this.cart = response.cart;
        this.updateCartUI();
        return response;
    }

    async updateCartItem(itemId, quantity) {
        const response = await this.request('/cart/update', {
            method: 'PUT',
            body: JSON.stringify({ item_id: itemId, quantity })
        });
        this.cart = response.cart;
        this.updateCartUI();
        return response;
    }

    async removeFromCart(itemId) {
        const response = await this.request(`/cart/remove/${itemId}`, {
            method: 'DELETE'
        });
        this.cart = response.cart;
        this.updateCartUI();
        return response;
    }

    async clearCart() {
        const response = await this.request('/cart/clear', {
            method: 'DELETE'
        });
        this.cart = response.cart;
        this.updateCartUI();
        return response;
    }

    // Order Methods
    async createOrder(orderData) {
        return await this.request('/orders', {
            method: 'POST',
            body: JSON.stringify(orderData)
        });
    }

    async getOrder(orderNumber) {
        return await this.request(`/orders/${orderNumber}`);
    }

    // Promo Code Methods
    async validatePromoCode(code, orderAmount = 0) {
        return await this.request('/promo/validate', {
            method: 'POST',
            body: JSON.stringify({ code, order_amount: orderAmount })
        });
    }

    // Blog Methods
    async getBlogPosts(filters = {}) {
        const params = new URLSearchParams(filters).toString();
        const endpoint = `/blog/posts${params ? `?${params}` : ''}`;
        return await this.request(endpoint);
    }

    async getBlogPost(slug) {
        return await this.request(`/blog/posts/${slug}`);
    }

    // Search Methods
    async search(query) {
        return await this.request(`/search?q=${encodeURIComponent(query)}`);
    }

    // UI Update Methods
    updateCartUI() {
        if (!this.cart) return;

        // Update cart count in header
        const cartCount = document.getElementById('cartCount');
        if (cartCount) {
            cartCount.textContent = this.cart.total_items;
            cartCount.style.display = this.cart.total_items > 0 ? 'block' : 'none';
        }

        // Dispatch custom event for cart updates
        window.dispatchEvent(new CustomEvent('cartUpdated', { 
            detail: { cart: this.cart } 
        }));
    }

    // Utility Methods
    formatPrice(price) {
        return new Intl.NumberFormat('en-US', {
            style: 'currency',
            currency: 'USD'
        }).format(price);
    }

    showToast(message, type = 'success') {
        // Create toast notification
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.textContent = message;
        toast.style.cssText = `
            position: fixed;
            top: 100px;
            right: 20px;
            background: ${type === 'error' ? '#e74c3c' : '#27ae60'};
            color: white;
            padding: 1rem 1.5rem;
            border-radius: 8px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.15);
            z-index: 10000;
            opacity: 0;
            transform: translateX(100%);
            transition: all 0.3s ease;
        `;
        
        document.body.appendChild(toast);
        
        // Animate in
        setTimeout(() => {
            toast.style.opacity = '1';
            toast.style.transform = 'translateX(0)';
        }, 10);
        
        // Remove after 3 seconds
        setTimeout(() => {
            toast.style.opacity = '0';
            toast.style.transform = 'translateX(100%)';
            setTimeout(() => document.body.removeChild(toast), 300);
        }, 3000);
    }
}

// Initialize API client
const api = new AlpineGoldAPI();

// Frontend Integration Functions
// ==============================

/**
 * Initialize the frontend with backend data
 */
async function initializeFrontend() {
    try {
        // Load initial cart
        await api.getCart();
        
        // Load products for product listing page
        if (document.querySelector('.products-grid')) {
            await loadProducts();
        }
        
        // Load categories for navigation
        await loadCategories();
        
        // Initialize cart page if present
        if (document.querySelector('.cart-container')) {
            await initializeCartPage();
        }
        
        // Initialize product detail page if present
        const productSlug = getProductSlugFromURL();
        if (productSlug) {
            await loadProductDetail(productSlug);
        }
        
        // Initialize blog page if present
        if (document.querySelector('.blog-posts-grid')) {
            await loadBlogPosts();
        }
        
        console.log('Frontend initialized successfully');
        
    } catch (error) {
        console.error('Frontend initialization failed:', error);
        api.showToast('Failed to load website data', 'error');
    }
}

/**
 * Load products for product listing page
 */
async function loadProducts() {
    try {
        const response = await api.getProducts({ featured: true });
        const productsGrid = document.querySelector('.products-grid');
        
        if (productsGrid && response.products) {
            productsGrid.innerHTML = response.products.map(product => `
                <div class="product-card" data-product-id="${product.id}">
                    <div class="product-image">${getProductEmoji(product.name)}</div>
                    <h3>${product.name}</h3>
                    <p class="product-description">${product.short_description}</p>
                    <div class="product-features">
                        ${product.certifications.map(cert => 
                            `<span class="feature-badge">${cert}</span>`
                        ).join('')}
                    </div>
                    <div class="product-price">${api.formatPrice(product.price)}</div>
                    <button class="add-to-cart-btn" onclick="addToCart(${product.id})">
                        Add to Cart
                    </button>
                </div>
            `).join('');
        }
    } catch (error) {
        console.error('Failed to load products:', error);
    }
}

/**
 * Load categories for navigation
 */
async function loadCategories() {
    try {
        const response = await api.getCategories();
        const categoryNav = document.querySelector('.category-nav');
        
        if (categoryNav && response.categories) {
            categoryNav.innerHTML = response.categories.map(category => `
                <a href="/products?category=${category.slug}" class="category-link">
                    ${category.name}
                </a>
            `).join('');
        }
    } catch (error) {
        console.error('Failed to load categories:', error);
    }
}

/**
 * Initialize cart page
 */
async function initializeCartPage() {
    try {
        const response = await api.getCart();
        updateCartPage(response.cart);
        
        // Listen for cart updates
        window.addEventListener('cartUpdated', (event) => {
            updateCartPage(event.detail.cart);
        });
        
    } catch (error) {
        console.error('Failed to initialize cart page:', error);
    }
}

/**
 * Update cart page with current cart data
 */
function updateCartPage(cart) {
    const cartItemsContainer = document.querySelector('.cart-items-container');
    const orderSummary = document.querySelector('.order-summary');
    
    if (!cartItemsContainer || !orderSummary) return;
    
    if (cart.items.length === 0) {
        cartItemsContainer.innerHTML = `
            <div class="empty-cart">
                <div class="empty-icon">🛒</div>
                <h2>Your cart is empty</h2>
                <p>Add some delicious honey to get started!</p>
                <a href="/products" class="continue-shopping">Continue Shopping</a>
            </div>
        `;
    } else {
        cartItemsContainer.innerHTML = cart.items.map(item => `
            <article class="cart-item" data-item-id="${item.id}">
                <div class="item-image">${getProductEmoji(item.product.name)}</div>
                <div class="item-details">
                    <h3>${item.product.name}</h3>
                    <p class="item-description">${item.product.short_description}</p>
                    <div class="item-features">
                        ${item.product.certifications.map(cert => 
                            `<span class="feature-badge">${cert}</span>`
                        ).join('')}
                    </div>
                </div>
                <div class="quantity-controls">
                    <button class="qty-btn" onclick="updateCartQuantity(${item.id}, ${item.quantity - 1})">−</button>
                    <input class="qty-input" type="number" value="${item.quantity}" 
                           onchange="updateCartQuantity(${item.id}, parseInt(this.value))">
                    <button class="qty-btn" onclick="updateCartQuantity(${item.id}, ${item.quantity + 1})">+</button>
                </div>
                <div class="item-price">${api.formatPrice(item.total_price)}</div>
                <button class="remove-item" onclick="removeCartItem(${item.id})">×</button>
            </article>
        `).join('');
    }
    
    // Update order summary
    const subtotal = cart.subtotal;
    const shipping = subtotal >= 75 ? 0 : 5.99;
    const tax = subtotal * 0.08;
    const total = subtotal + shipping + tax;
    
    const summaryHTML = `
        <div class="summary-row">
            <span>Subtotal</span>
            <span>${api.formatPrice(subtotal)}</span>
        </div>
        <div class="summary-row">
            <span>Shipping</span>
            <span>${shipping === 0 ? 'FREE' : api.formatPrice(shipping)}</span>
        </div>
        <div class="summary-row">
            <span>Tax</span>
            <span>${api.formatPrice(tax)}</span>
        </div>
        <div class="summary-row total">
            <span>Total</span>
            <span class="total-price">${api.formatPrice(total)}</span>
        </div>
    `;
    
    orderSummary.innerHTML = summaryHTML;
}

/**
 * Load product detail page
 */
async function loadProductDetail(slug) {
    try {
        const response = await api.getProduct(slug);
        const product = response.product;
        
        // Update product information
        updateProductDetail(product);
        
    } catch (error) {
        console.error('Failed to load product detail:', error);
    }
}

/**
 * Load blog posts
 */
async function loadBlogPosts() {
    try {
        const response = await api.getBlogPosts();
        const blogGrid = document.querySelector('.blog-posts-grid');
        
        if (blogGrid && response.posts) {
            blogGrid.innerHTML = response.posts.map(post => `
                <article class="blog-card">
                    <div class="blog-image">📝</div>
                    <div class="blog-content">
                        <h3>${post.title}</h3>
                        <p class="blog-excerpt">${post.excerpt}</p>
                        <div class="blog-meta">
                            <span class="author">By ${post.author}</span>
                            <span class="date">${new Date(post.published_at).toLocaleDateString()}</span>
                        </div>
                        <div class="blog-tags">
                            ${post.tags.map(tag => `<span class="tag">${tag}</span>`).join('')}
                        </div>
                    </div>
                </article>
            `).join('');
        }
    } catch (error) {
        console.error('Failed to load blog posts:', error);
    }
}

// Event Handlers
// ==============

/**
 * Add product to cart
 */
async function addToCart(productId, quantity = 1) {
    try {
        await api.addToCart(productId, quantity);
        api.showToast('Added to cart!', 'success');
        
        // Add visual feedback
        const button = event.target;
        const originalText = button.textContent;
        button.textContent = 'Added!';
        button.style.background = '#27ae60';
        
        setTimeout(() => {
            button.textContent = originalText;
            button.style.background = '';
        }, 2000);
        
    } catch (error) {
        api.showToast('Failed to add to cart', 'error');
    }
}

/**
 * Update cart item quantity
 */
async function updateCartQuantity(itemId, quantity) {
    try {
        if (quantity <= 0) {
            await api.removeFromCart(itemId);
            api.showToast('Item removed from cart', 'success');
        } else {
            await api.updateCartItem(itemId, quantity);
        }
    } catch (error) {
        api.showToast('Failed to update cart', 'error');
    }
}

/**
 * Remove item from cart
 */
async function removeCartItem(itemId) {
    try {
        await api.removeFromCart(itemId);
        api.showToast('Item removed from cart', 'success');
    } catch (error) {
        api.showToast('Failed to remove item', 'error');
    }
}

/**
 * Clear entire cart
 */
async function clearCart() {
    if (confirm('Are you sure you want to clear your cart?')) {
        try {
            await api.clearCart();
            api.showToast('Cart cleared', 'success');
        } catch (error) {
            api.showToast('Failed to clear cart', 'error');
        }
    }
}

/**
 * Handle search
 */
async function handleSearch(query) {
    try {
        const response = await api.search(query);
        displaySearchResults(response.results);
    } catch (error) {
        api.showToast('Search failed', 'error');
    }
}

/**
 * Validate and apply promo code
 */
async function applyPromoCode() {
    const promoInput = document.querySelector('.promo-field');
    const code = promoInput.value.trim();
    
    if (!code) return;
    
    try {
        const cart = await api.getCart();
        const response = await api.validatePromoCode(code, cart.cart.subtotal);
        
        if (response.valid) {
            api.showToast(`Promo code applied! Saved ${api.formatPrice(response.discount_amount)}`, 'success');
            // Update UI to show discount
            updateDiscountDisplay(response.discount_amount);
        }
    } catch (error) {
        api.showToast('Invalid promo code', 'error');
    }
}

// Utility Functions
// =================

function getProductEmoji(productName) {
    const name = productName.toLowerCase();
    if (name.includes('wildflower')) return '🍯';
    if (name.includes('squeeze')) return '🍶';
    if (name.includes('clover')) return '🌸';
    if (name.includes('lavender')) return '💜';
    if (name.includes('honeycomb')) return '🏺';
    return '🍯';
}

function getProductSlugFromURL() {
    const path = window.location.pathname;
    const match = path.match(/\/products\/([^\/]+)/);
    return match ? match[1] : null;
}

function updateProductDetail(product) {
    // Update product detail page elements
    const nameElement = document.querySelector('.product-name');
    const priceElement = document.querySelector('.product-price');
    const descriptionElement = document.querySelector('.product-description');
    
    if (nameElement) nameElement.textContent = product.name;
    if (priceElement) priceElement.textContent = api.formatPrice(product.price);
    if (descriptionElement) descriptionElement.textContent = product.description;
}

function displaySearchResults(results) {
    // Display search results
    console.log('Search results:', results);
    // Implement search results display based on your UI
}

function updateDiscountDisplay(discountAmount) {
    // Update order summary to show discount
    console.log('Discount applied:', discountAmount);
    // Implement discount display in order summary
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', initializeFrontend);

// Export for use in other scripts
window.AlpineGoldAPI = api;