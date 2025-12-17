  <script>
    // Google OAuth Client ID
    window.GOOGLE_CLIENT_ID = '***REMOVED-CLIENT-ID***';
  </script>
  <script>
    // API Configuration
    const API_BASE = '/api';
    
    // State
    let allProducts = [];
    let filteredProducts = [];
    let currentFilters = {
      search: '',
      sort: 'name-asc',
      minPrice: 0,
      maxPrice: Infinity,
      tags: [],
      availability: []
    };
    
    // Elements
    const grid = document.getElementById('productGrid');
    const searchInput = document.getElementById('searchInput');
    const productCount = document.getElementById('productCount');
    const sidebar = document.getElementById('sidebar');
    const sidebarToggle = document.getElementById('sidebarToggle');
    const sidebarOverlay = document.getElementById('sidebarOverlay');
    const activeFiltersDiv = document.getElementById('activeFilters');
    
    // Price inputs
    const minPriceInput = document.getElementById('minPrice');
    const maxPriceInput = document.getElementById('maxPrice');
    const priceRange = document.getElementById('priceRange');
    const rangeMin = document.getElementById('rangeMin');
    const rangeMax = document.getElementById('rangeMax');
    
    // Filter buttons
    const applyFiltersBtn = document.getElementById('applyFilters');
    const resetFiltersBtn = document.getElementById('resetFilters');
    
    // Fetch products from API
    async function loadProducts() {
      try {
        // Add timestamp to prevent caching
        const timestamp = new Date().getTime();
        const response = await fetch(`${API_BASE}/products?_t=${timestamp}`, {
          cache: 'no-store',
          headers: {
            'Cache-Control': 'no-cache'
          }
        });
        
        if (!response.ok) {
          throw new Error('Failed to fetch products');
        }
        
        const data = await response.json();
        allProducts = Array.isArray(data) ? data : (data.products || []);
        
        console.log(`🔍 API Response - Total: ${data.pagination?.total || 'N/A'}, Received: ${allProducts.length}`);
        
        // Filter only active products
        allProducts = allProducts.filter(p => p.is_active !== false);

        // Remove specific products as requested
        const excludedProducts = ['Wildflower Honey', 'Alpine Squeeze'];
        allProducts = allProducts.filter(p => !excludedProducts.includes(p.name));
        
        console.log(`✅ Loaded ${allProducts.length} active products from API`);
        console.log(`📦 Product IDs:`, allProducts.map(p => p.id).join(', '));
        
        // Set price range max based on actual products
        const maxProductPrice = Math.max(...allProducts.map(p => parseFloat(p.price) || 0));
        priceRange.max = Math.ceil(maxProductPrice);
        priceRange.value = Math.ceil(maxProductPrice);
        maxPriceInput.placeholder = `₹${Math.ceil(maxProductPrice)}`;
        rangeMax.textContent = Math.ceil(maxProductPrice);
        currentFilters.maxPrice = Infinity;
        
        filteredProducts = [...allProducts];
        applyFilters();
        
      } catch (error) {
        console.error('Error loading products:', error);
        showError();
      }
    }
    
    // Apply all filters
    function applyFilters() {
      filteredProducts = allProducts.filter(product => {
        // Search filter
        if (currentFilters.search) {
          const term = currentFilters.search.toLowerCase();
          const nameMatch = product.name.toLowerCase().includes(term);
          const descMatch = (product.description || '').toLowerCase().includes(term);
          const skuMatch = product.sku.toLowerCase().includes(term);
          if (!nameMatch && !descMatch && !skuMatch) return false;
        }
        
        // Price filter
        const price = parseFloat(product.price) || 0;
        if (price < currentFilters.minPrice || price > currentFilters.maxPrice) {
          return false;
        }
        
        // Tags filter (certifications)
        if (currentFilters.tags.length > 0) {
          const productCerts = product.certifications || [];
          const hasTag = currentFilters.tags.some(tag => 
            productCerts.some(cert => cert.toLowerCase() === tag.toLowerCase())
          );
          if (!hasTag) return false;
        }
        
        // Availability filters
        if (currentFilters.availability.length > 0) {
          for (const avail of currentFilters.availability) {
            if (avail === 'instock' && product.stock_quantity <= 0) return false;
            if (avail === 'featured' && !product.is_featured) return false;
            if (avail === 'sale' && !product.compare_at_price) return false;
          }
        }
        
        return true;
      });
      
      sortProducts();
      renderProducts();
      updateActiveFilters();
    }
    
    // Sort products
    function sortProducts() {
      filteredProducts.sort((a, b) => {
        switch (currentFilters.sort) {
          case 'name-asc':
            return a.name.localeCompare(b.name);
          case 'name-desc':
            return b.name.localeCompare(a.name);
          case 'price-asc':
            return parseFloat(a.price) - parseFloat(b.price);
          case 'price-desc':
            return parseFloat(b.price) - parseFloat(a.price);
          case 'newest':
            return b.id - a.id;
          default:
            return 0;
        }
      });
    }
    
    // Update active filters display
    function updateActiveFilters() {
      const chips = [];
      
      if (currentFilters.search) {
        chips.push({type: 'search', label: `Search: "${currentFilters.search}"`, value: 'search'});
      }
      
      if (currentFilters.minPrice > 0 || currentFilters.maxPrice < Infinity) {
        const max = currentFilters.maxPrice === Infinity ? '+' : currentFilters.maxPrice;
        chips.push({type: 'price', label: `₹${currentFilters.minPrice} - ₹${max}`, value: 'price'});
      }
      
      currentFilters.tags.forEach(tag => {
        chips.push({type: 'tag', label: tag, value: tag});
      });
      
      currentFilters.availability.forEach(avail => {
        const labels = {instock: 'In Stock', featured: 'Featured', sale: 'On Sale'};
        chips.push({type: 'availability', label: labels[avail], value: avail});
      });
      
      activeFiltersDiv.innerHTML = chips.map(chip => `
        <div class="filter-chip">
          <span>${chip.label}</span>
          <button onclick="removeFilter('${chip.type}', '${chip.value}')" aria-label="Remove filter">×</button>
        </div>
      `).join('');
    }
    
    // Remove individual filter
    window.removeFilter = function(type, value) {
      if (type === 'search') {
        currentFilters.search = '';
        searchInput.value = '';
      } else if (type === 'price') {
        currentFilters.minPrice = 0;
        currentFilters.maxPrice = Infinity;
        minPriceInput.value = '';
        maxPriceInput.value = '';
        const maxPrice = Math.max(...allProducts.map(p => parseFloat(p.price) || 0));
        priceRange.value = Math.ceil(maxPrice);
      } else if (type === 'tag') {
        currentFilters.tags = currentFilters.tags.filter(t => t !== value);
        document.getElementById(`tag-${value.toLowerCase()}`).checked = false;
      } else if (type === 'availability') {
        currentFilters.availability = currentFilters.availability.filter(a => a !== value);
        document.getElementById(`avail-${value}`).checked = false;
      }
      applyFilters();
    };
    
    // Render products
    function renderProducts() {
      console.log(`🎨 Rendering ${filteredProducts.length} products`);
      
      if (filteredProducts.length === 0) {
        showEmpty();
        return;
      }
      
      productCount.textContent = `${filteredProducts.length} Products`;
      
      grid.innerHTML = filteredProducts.map(product => {
        // Get variants from API (no more calculations!)
        const variants = product.variants || [];
        const defaultVariant = product.default_variant || variants[0];
        
        if (!variants.length || !defaultVariant) {
          console.warn(`Product ${product.id} has no variants`);
          return '';
        }
        
        const description = product.short_description || product.description || 'Premium quality honey';
        
        // Determine stock status from default variant
        let stockClass = 'in-stock';
        let stockText = `${defaultVariant.stock_quantity || 0} in stock`;
        
        if (defaultVariant.stock_quantity === 0) {
          stockClass = 'out-of-stock';
          stockText = 'Out of stock';
        } else if (defaultVariant.stock_quantity < 10) {
          stockClass = 'low-stock';
          stockText = `Only ${defaultVariant.stock_quantity} left`;
        }
        
        // Determine badge
        let badgeHtml = '';
        if (product.is_featured) {
          badgeHtml = '<div class="badge">Featured</div>';
        } else if (defaultVariant.compare_at_price) {
          const savings = Math.round((1 - defaultVariant.price / defaultVariant.compare_at_price) * 100);
          badgeHtml = `<div class="badge">Save ${savings}%</div>`;
        } else if (defaultVariant.stock_quantity > 0 && defaultVariant.stock_quantity < 10) {
          badgeHtml = '<div class="badge">Limited</div>';
        }
        
        // Placeholder image if no product image exists
        const placeholderImg = 'data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iNDAwIiBoZWlnaHQ9IjQwMCIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48cmVjdCB3aWR0aD0iNDAwIiBoZWlnaHQ9IjQwMCIgZmlsbD0iI2YzZTVhYiIvPjx0ZXh0IHg9IjUwJSIgeT0iNTAlIiBmb250LWZhbWlseT0iQXJpYWwiIGZvbnQtc2l6ZT0iNDgiIGZpbGw9IiNjY2E3MzUiIHRleHQtYW5jaG9yPSJtaWRkbGUiIGRvbWluYW50LWJhc2VsaW5lPSJtaWRkbGUiPvCfjr88L3RleHQ+PC9zdmc+';
        const productImage = product.image_url && product.image_url.trim() ? product.image_url : placeholderImg;
        
        return `
          <article class="product-card" data-id="${product.id}">
            <div class="product-image" onclick="viewProduct('${product.slug}')" style="cursor: pointer;">
              ${badgeHtml}
              <img src="${productImage}" 
                   alt="${product.name}" 
                   class="product-img"
                   onerror="this.src='${placeholderImg}'"
                   loading="lazy">
            </div>
            <div class="product-info">
              <h3 class="product-name">
                <span class="product-name-text">${product.name}</span>
                <span class="product-name-price" data-product-id="${product.id}">
                  ₹${defaultVariant.price.toFixed(2)}
                </span>
              </h3>
              <p class="product-desc">${description}</p>
              <div class="product-sku">SKU: ${product.sku}</div>
              
              <!-- Weight Selector with REAL API prices -->
              <div class="weight-selector">
                <label class="weight-label">Select Weight:</label>
                <div class="weight-options">
                  ${variants.map((variant, idx) => `
                    <input type="radio" 
                           name="weight-${product.id}" 
                           value="${variant.sku}"
                           id="weight-${product.id}-${idx}" 
                           class="weight-option" 
                           data-price="${variant.price}"
                           data-stock="${variant.stock_quantity}"
                           data-compare="${variant.compare_at_price || ''}"
                           ${variant.is_default || idx === 0 ? 'checked' : ''}>
                    <label for="weight-${product.id}-${idx}" class="weight-option-label">
                      ${variant.weight}
                      ${variant.compare_at_price ? 
                        `<small style="display:block;font-size:0.75rem;color:#999;text-decoration:line-through;">₹${variant.compare_at_price.toFixed(0)}</small>` 
                        : ''}
                    </label>
                  `).join('')}
                </div>
              </div>
              
              <div class="stock-info ${stockClass}" data-product-id="${product.id}">
                ${stockText}
              </div>
              
              <div class="product-actions">
                <button class="btn-add" 
                        onclick="addToCart(${product.id})" 
                        data-product-id="${product.id}"
                        ${defaultVariant.stock_quantity === 0 ? 'disabled' : ''}>
                  ${defaultVariant.stock_quantity === 0 ? 'Out of Stock' : 'Add to Cart'}
                </button>
                <button class="btn-view" onclick="viewProduct('${product.slug}')">
                  View
                </button>
              </div>
            </div>
          </article>
        `;
      }).join('');
      
      // Attach variant change listeners
      attachVariantListeners();
    }
    
    // Show empty state
    function showEmpty() {
      grid.innerHTML = `
        <div class="empty">
          <h2>No products found</h2>
          <p>Try adjusting your search or filters.</p>
        </div>
      `;
      productCount.textContent = '0 Products';
    }
    
    // Show error state
    function showError() {
      grid.innerHTML = `
        <div class="empty">
          <h2>Oops! Something went wrong</h2>
          <p>We couldn't load products. Please refresh the page or try again later.</p>
        </div>
      `;
      productCount.textContent = 'Error';
    }
    
    // Event Listeners
    
    // Search
    searchInput.addEventListener('input', (e) => {
      currentFilters.search = e.target.value.trim();
      applyFilters();
    });
    
    // Sort radio buttons
    document.querySelectorAll('input[name="sort"]').forEach(radio => {
      radio.addEventListener('change', (e) => {
        currentFilters.sort = e.target.value;
        applyFilters();
      });
    });
    
    // Price inputs
    minPriceInput.addEventListener('change', (e) => {
      currentFilters.minPrice = parseFloat(e.target.value) || 0;
    });
    
    maxPriceInput.addEventListener('change', (e) => {
      currentFilters.maxPrice = parseFloat(e.target.value) || Infinity;
    });
    
    // Price range slider
    priceRange.addEventListener('input', (e) => {
      rangeMax.textContent = e.target.value;
      maxPriceInput.value = e.target.value;
      currentFilters.maxPrice = parseFloat(e.target.value);
    });
    
    // Tag checkboxes
    document.querySelectorAll('.tag-checkbox').forEach(checkbox => {
      checkbox.addEventListener('change', (e) => {
        const value = e.target.value;
        const tagGroup = e.target.id.startsWith('tag-') ? 'tags' : 'availability';
        
        if (e.target.checked) {
          if (tagGroup === 'tags') {
            currentFilters.tags.push(value);
          } else {
            currentFilters.availability.push(value);
          }
        } else {
          if (tagGroup === 'tags') {
            currentFilters.tags = currentFilters.tags.filter(t => t !== value);
          } else {
            currentFilters.availability = currentFilters.availability.filter(a => a !== value);
          }
        }
      });
    });
    
    // Apply filters button
    applyFiltersBtn.addEventListener('click', applyFilters);
    
    // Reset filters button
    resetFiltersBtn.addEventListener('click', () => {
      currentFilters = {
        search: '',
        sort: 'name-asc',
        minPrice: 0,
        maxPrice: Infinity,
        tags: [],
        availability: []
      };
      
      searchInput.value = '';
      minPriceInput.value = '';
      maxPriceInput.value = '';
      const maxPrice = Math.max(...allProducts.map(p => parseFloat(p.price) || 0));
      priceRange.value = Math.ceil(maxPrice);
      rangeMax.textContent = Math.ceil(maxPrice);
      
      document.querySelectorAll('.tag-checkbox').forEach(cb => cb.checked = false);
      document.querySelectorAll('.sort-radio').forEach(radio => radio.checked = false);
      document.getElementById('sort-name-asc').checked = true;
      
      applyFilters();
    });
    
    // Mobile sidebar toggle
    sidebarToggle.addEventListener('click', () => {
      sidebar.classList.toggle('show');
      sidebarOverlay.classList.toggle('show');
      document.body.style.overflow = sidebar.classList.contains('show') ? 'hidden' : '';
    });
    
    sidebarOverlay.addEventListener('click', () => {
      sidebar.classList.remove('show');
      sidebarOverlay.classList.remove('show');
      document.body.style.overflow = '';
    });
    
    // New function to handle variant selection
    function attachVariantListeners() {
      document.querySelectorAll('.weight-option').forEach(radio => {
        radio.addEventListener('change', function(e) {
          const productId = this.name.replace('weight-', '');
          const price = parseFloat(this.dataset.price);
          const stock = parseInt(this.dataset.stock);
          const comparePrice = this.dataset.compare ? parseFloat(this.dataset.compare) : null;
          
          // Update price display
          const priceElement = document.querySelector(`.product-name-price[data-product-id="${productId}"]`);
          if (priceElement) {
            priceElement.textContent = `₹${price.toFixed(2)}`;
          }
          
          // Update stock display
          const stockInfo = document.querySelector(`.stock-info[data-product-id="${productId}"]`);
          const addBtn = document.querySelector(`.btn-add[data-product-id="${productId}"]`);
          
          if (stock === 0) {
            stockInfo.className = 'stock-info out-of-stock';
            stockInfo.textContent = 'Out of stock';
            addBtn.disabled = true;
            addBtn.textContent = 'Out of Stock';
          } else if (stock < 10) {
            stockInfo.className = 'stock-info low-stock';
            stockInfo.textContent = `Only ${stock} left`;
            addBtn.disabled = false;
            addBtn.textContent = 'Add to Cart';
          } else {
            stockInfo.className = 'stock-info in-stock';
            stockInfo.textContent = `${stock} in stock`;
            addBtn.disabled = false;
            addBtn.textContent = 'Add to Cart';
          }
        });
      });
    }
    
    // Add to cart with selected variant
    async function addToCart(productId) {
      const product = allProducts.find(p => p.id === productId);
      if (!product) return;
      
      const selectedVariant = document.querySelector(`input[name="weight-${productId}"]:checked`);
      
      if (!selectedVariant) {
        showToast('Please select a weight option', 'warning');
        return;
      }
      
      const variantSku = selectedVariant.value;
      const price = selectedVariant.dataset.price;
      const stock = parseInt(selectedVariant.dataset.stock);
      
      if (stock === 0) {
        showToast('This variant is out of stock', 'error');
        return;
      }
      
      // Get product name and variant weight
      const card = selectedVariant.closest('.product-card');
      const productName = card.querySelector('.product-name-text').textContent;
      const weight = selectedVariant.nextElementSibling.textContent.trim().split('\n')[0]; // Get just the weight
      
      try {
        // Wait for CartAPI to be ready
        if (!window.CartAPI) {
          await new Promise(resolve => {
            window.addEventListener('cart:api-ready', resolve, { once: true });
          });
        }

        // Get initial count to verify addition
        const initialCount = await window.CartAPI.getCartCount();
        console.log(`🛒 Adding item. Initial count: ${initialCount}`);

        // Add to cart via API with variant SKU
        let cart = await window.CartAPI.addItem({
          id: productId,
          name: productName,
          price: parseFloat(price),
          quantity: 1,
          image: product.image_url,
          variant: weight,
          variant_sku: variantSku  // CRITICAL: Pass the variant SKU
        });

        // Verify if item was actually added
        if (cart.total_items <= initialCount) {
            console.warn('⚠️ Item not added with variant SKU, retrying without SKU (backend compatibility)...');
            
            // Fallback: Try adding without variant_sku
            cart = await window.CartAPI.addItem({
                id: productId,
                name: productName,
                price: parseFloat(price),
                quantity: 1,
                image: product.image_url,
                variant: weight
                // variant_sku omitted
            });
        }

        showToast(`Added "${productName}" (${weight}) to cart!`, 'success');
        
        // Update cart count in header if exists
        updateCartCount(cart.total_items);
        
        // Explicitly open the cart drawer
        if (window.cartDrawer) {
            console.log('🛒 Opening cart drawer...');
            setTimeout(() => window.cartDrawer.open(), 100);
        } else {
            console.warn('⚠️ Cart drawer not initialized yet');
            // Fallback: try to find the drawer instance if it was attached differently
            // or wait a bit longer
            setTimeout(() => {
                if (window.cartDrawer) window.cartDrawer.open();
            }, 500);
        }
      } catch (error) {
        console.error('Failed to add to cart:', error);
        showToast('Failed to add item to cart. Please try again.', 'error');
      }
    }
    
    // Update cart count badge
    function updateCartCount(count) {
      const badge = document.querySelector('.cart-count');
      if (badge) {
        badge.textContent = count || 0;
        badge.style.display = count > 0 ? 'flex' : 'none';
      }
    }
    
    // Show toast notification
    function showToast(message, type = 'success') {
      // Create toast if doesn't exist
      let toast = document.getElementById('toast');
      if (!toast) {
        toast = document.createElement('div');
        toast.id = 'toast';
        toast.className = 'toast';
        document.body.appendChild(toast);
      }

      toast.textContent = message;
      toast.className = 'toast toast-' + type + ' toast-show';

      setTimeout(() => {
        toast.classList.remove('toast-show');
      }, 3000);
    }
    
    // Initialize cart count on page load
    async function initCartCount() {
      try {
        if (window.CartAPI) {
          const count = await window.CartAPI.getCartCount();
          updateCartCount(count);
        }
      } catch (error) {
        console.error('Failed to load cart count:', error);
      }
    }
    
    // Listen for cart updates
    window.addEventListener('cart:updated', (event) => {
      if (event.detail && event.detail.total_items !== undefined) {
        updateCartCount(event.detail.total_items);
      }
    });
    
    // View product
    function viewProduct(slug) {
      window.location.href = `Product_Detail_Page.html?slug=${slug}`;
    }
    
    // Initialize
    loadProducts();
    initCartCount();
  </script>
