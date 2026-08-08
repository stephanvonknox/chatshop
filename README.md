# Chatshop - a superapp that builds other apps

`superapp/` is a local platform: give it a feature checklist or a `.md` design
brief (optionally theme-interpreted via Groq) and it spins up a fully working,
independently running, live-themeable copy of an e-commerce app under its own
`/<name>/` subpath. `templates/storefront/` is the first template it clones
from — a complete goods e-commerce site (Flask backend + HTML/CSS/JS
frontend) that doubles as both a real product on its own and the seed every
generated app starts from.

## 🏗️ System Architecture

```
Frontend (HTML/CSS/JS)          Backend (Python Flask)
├── Landing Page               ├── REST API Server
├── Product Listing            ├── Product Catalog
├── Product Detail             ├── Shopping Cart
├── Shopping Cart              ├── Order Processing
├── Blog/Journal               ├── Blog Management
└── Interactive Elements       └── Database Management
```

## 📁 Project Structure

```
chatshop/                          ← monorepo root
│
├── superapp/                      ← THE PLATFORM: generates apps from templates
│   ├── app.py                     # Web UI, /apps generation routes, reverse proxy
│   ├── app_factory.py             # Pure generation logic: catalog, theming, copy_runtime_sources()
│   ├── process_manager.py         # Subprocess lifecycle for generated apps
│   ├── llm_theme.py               # Groq-backed palette extraction
│   ├── generated_apps/            # Runtime output of every generated app
│   └── tests/                     # Platform's own tests
│
├── templates/                     ← Registry of buildable app templates
│   └── storefront/                # First template (also a real, complete app)
│       ├── backend/                # Python/Flask API server
│       │   ├── app.py              # App wiring: config, blueprint registration
│       │   ├── features/           # Business logic, one folder per feature
│       │   │   └── <name>/{domains,usecases,adapters}/
│       │   ├── run.py / wsgi.py    # Server entry points
│       │   ├── settings.py         # Centralized config
│       │   ├── requirements.txt    # Python dependencies
│       │   ├── .env.example        # Environment template
│       │   ├── instance/           # SQLite database files
│       │   ├── migrations/         # Alembic migration scripts
│       │   ├── services/           # google_auth.py etc.
│       │   └── tests/              # Backend-specific tests
│       ├── frontend/               # Admin + public HTML/CSS/JS site
│       │   ├── *.html              # 38 pages (admin, shop, blog…)
│       │   └── static/             # CSS, JS, images
│       ├── assets/                 # Shared template-level images
│       ├── feature_catalog.json    # The feature checklist the platform reads
│       └── tests/                  # Template-level integration/E2E tests
│
├── seo-toolkit/                   ← SEO automation tooling (Node.js)
│   └── server.js, *.js …
│
├── services/                      ← Standalone microservices
│   ├── goods/                     # Goods service (Python)
│   └── reel-creators/             # Reel creators service
│
├── infra/                         ← All infrastructure configuration
│   ├── docker/                    # Dockerfiles & nginx configs
│   ├── deploy/                    # Deployment scripts & nginx .conf
│   └── scripts/                   # Server setup shell scripts
│
├── docs/                          ← Documentation
│   └── archive/                   # Backup/archived files
│
├── docker-compose.yml             ← Docker orchestration (storefront template)
├── pytest.ini                     ← Test paths across superapp/ and templates/storefront/
├── .gitignore
├── robots.txt / sitemap.xml
└── README.md
```

## 🚀 Quick Start

### Option 1: Automated Setup

```bash
# Make setup script executable and run
chmod +x infra/scripts/setup.sh
./infra/scripts/setup.sh
```

### Option 2: Manual Setup

```bash
# 1. Create and activate virtual environment
cd templates/storefront/backend
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit .env file as needed

# 4. Run the server
python run.py
```

The backend will start at `http://localhost:5000`

### Option 0: Run the platform instead

```bash
# from repo root; superapp/.env holds GROQ_API_KEY for LLM-assisted theming
python -m superapp.app
```

The factory UI starts at `http://127.0.0.1:5055` — pick features (or drop a
`.md` design brief), generate, and it launches a live copy of
`templates/storefront/` under its own `/<slug>/` subpath.

### Option 3: Frontend Integration

1. Open any of the HTML files in a web browser
2. Include the frontend integration script:

```html
<script src="templates/storefront/frontend/static/js/frontend-integration.js"></script>
```

3. The frontend will automatically connect to the backend API

## 🛍️ Features

### E-commerce Core
- ✅ **Product Catalog** - Goods varieties with detailed descriptions
- ✅ **Shopping Cart** - Add, update, remove items with session persistence
- ✅ **Order Processing** - Complete checkout workflow
- ✅ **Inventory Management** - Stock tracking and availability
- ✅ **Promo Codes** - Discount system (WELCOME10, FREESHIP)
- ✅ **Tax & Shipping** - Automatic calculation with free shipping over $75

### Content Management
- ✅ **Blog System** - Educational content about goods and craftsmanship
- ✅ **Product Reviews** - Customer ratings and comments
- ✅ **Search** - Global search across products and blog posts
- ✅ **Categories** - Product organization (Wildflower, Single Blossom, Raw)

### Frontend Design
- ✅ **Responsive Design** - Works on all devices
- ✅ **Interactive Elements** - Animated goods jars, floating sparkles
- ✅ **Modern UI** - Beautiful mountain goods theme
- ✅ **Performance** - Optimized animations and interactions

### Backend API
- ✅ **RESTful Design** - Clean, well-documented endpoints
- ✅ **Database Management** - SQLAlchemy ORM with sample data
- ✅ **Session Handling** - Secure cart persistence
- ✅ **Error Handling** - Comprehensive error responses
- ✅ **Testing** - Full test suite with pytest

## 📊 Sample Data

The system includes realistic sample data:

### Products
- **Wildflower Goods (500g)** - $64.99 - Premium alpine goods
- **Alpine Squeeze (12oz)** - $24.99 - Convenient squeeze bottle
- **Clover Blossom Goods (16oz)** - $34.99 - Mild, sweet goods
- **Lavender Goods (8oz)** - $42.99 - Gourmet floral goods
- **Artisan Ceramic Dish (12oz)** - $89.99 - Hand-thrown ceramic dish with matte glaze

### Blog Posts
- "The Art of Craftsmanship in Alpine Meadows"
- "Understanding Goods Crystallization" 
- "Seasonal Floral Notes in Mountain Goods"

### Promo Codes
- **WELCOME10** - 10% off first order (min $25)
- **FREESHIP** - Free shipping on orders over $50

## 🔌 API Endpoints

Full route inventory (all ~90 routes, auth requirements, response envelope): see
[`docs/API.md`](docs/API.md). Quick reference for the most common ones:

### Core Operations
```http
GET    /api/health                 # Health check
GET    /api/products               # List products (with filters)
GET    /api/products/{slug}        # Get single product
GET    /api/categories             # List categories
```

### Shopping Cart
```http
GET    /api/cart                   # Get current cart
POST   /api/cart/add               # Add item to cart
PUT    /api/cart/update            # Update cart item
DELETE /api/cart/remove/{id}       # Remove cart item
DELETE /api/cart/clear             # Clear entire cart
```

### Orders & Checkout
```http
POST   /api/orders                 # Create new order
GET    /api/orders/{order_number}  # Get order details
POST   /api/promo/validate         # Validate promo code
```

### Content
```http
GET    /api/blog/posts             # List blog posts
GET    /api/blog/posts/{slug}      # Get single blog post
POST   /api/products/{id}/reviews  # Add product review
```

## 💻 Frontend Integration

### Basic Integration

```javascript
// Initialize API client
const api = new AlpineGoldAPI('http://localhost:5000/api');

// Get products
const products = await api.getProducts({ featured: true });

// Add to cart
await api.addToCart(productId, quantity);

// Get cart
const cart = await api.getCart();
```

### Cart Management

```javascript
// Update cart item
await api.updateCartItem(itemId, newQuantity);

// Remove from cart
await api.removeFromCart(itemId);

// Clear cart
await api.clearCart();

// Listen for cart updates
window.addEventListener('cartUpdated', (event) => {
    console.log('Cart updated:', event.detail.cart);
});
```

### Order Processing

```javascript
// Create order
const order = await api.createOrder({
    email: 'customer@example.com',
    shipping_address: {
        first_name: 'John',
        last_name: 'Doe',
        address_line_1: '123 Main St',
        city: 'Denver',
        state: 'CO',
        postal_code: '80202',
        country: 'US'
    },
    payment_method: 'credit_card',
    shipping_method: 'standard'
});
```

## 🧪 Testing

### Run Backend Tests

```bash
cd templates/storefront/backend
python -m pytest test_api.py -v
```

### Test Coverage

```bash
pip install pytest-cov
python -m pytest -q --cov=templates/storefront/backend --cov-report=html
```

### Manual Testing

```bash
# Test individual endpoints
curl http://localhost:5000/api/health
curl http://localhost:5000/api/products
curl http://localhost:5000/api/cart
```

## 🔧 Configuration

### Environment Variables (.env)

```bash
# Flask Configuration
FLASK_ENV=development
SECRET_KEY=***REDACTED***
DATABASE_URL=sqlite:///acme_storefront.db

# Server Configuration  
PORT=5000
HOST=0.0.0.0

# CORS (for frontend integration)
CORS_ORIGINS=http://localhost:5000,http://127.0.0.1:5000
```

### Production Deployment

For production deployment:

1. **Environment**: Set `FLASK_ENV=production`
2. **Database**: Use PostgreSQL instead of SQLite
3. **Security**: Set strong `SECRET_KEY`
4. **HTTPS**: Configure SSL certificates
5. **Server**: Use Gunicorn or similar WSGI server
6. **Domain**: Update CORS origins for your domain

### Docker Deployment (Optional)

```dockerfile
FROM python:3.9-slim

WORKDIR /app
COPY templates/storefront/backend/requirements.txt .
RUN pip install -r requirements.txt

COPY templates/storefront/backend/ .
EXPOSE 5000

CMD ["gunicorn", "-w", "4", "-b", "0.0.0.0:5000", "app:app"]
```

## 📱 Browser Compatibility

### Frontend
- ✅ Chrome 90+
- ✅ Firefox 88+
- ✅ Safari 14+
- ✅ Edge 90+
- ✅ Mobile browsers

### API Integration
- ✅ Modern JavaScript (ES6+)
- ✅ Fetch API support
- ✅ LocalStorage for session persistence
- ✅ CSS Grid and Flexbox

## 🛡️ Security Features

### Backend Security
- ✅ SQL Injection protection via SQLAlchemy ORM
- ✅ XSS protection through input validation
- ✅ CORS configuration for frontend integration
- ✅ Secure session management
- ✅ Password hashing (for future user accounts)

### Frontend Security
- ✅ Input sanitization
- ✅ CSRF protection ready
- ✅ Secure cookie handling
- ✅ Content Security Policy ready

## 🔄 Development Workflow

### Adding New Features

1. **Backend**: business logic lives under
   `templates/storefront/backend/features/<name>/{domains,usecases,adapters}/`,
   not in `app.py` — see
   [`templates/storefront/backend/README.md`](templates/storefront/backend/README.md#adding-new-endpoints)
   for the layering rules and [`docs/API.md`](docs/API.md) for the current route inventory.
2. **Database**: generate a migration with `flask db migrate` rather than `db.create_all()`.
3. **Testing**: add tests under `templates/storefront/tests/` or
   `templates/storefront/backend/tests/` (characterization tests first if
   touching existing behavior); platform tests live under `superapp/tests/`.
4. **Frontend**: update `frontend-integration.js`.
5. **Documentation**: update `docs/API.md`.

### Database Changes

```bash
# Initialize migrations (first time)
flask db init

# Create migration
flask db migrate -m "Add new feature"

# Apply migration  
flask db upgrade
```

## 📞 Support & Troubleshooting

### Common Issues

**Backend won't start:**
- Check Python version (3.7+ required)
- Verify all dependencies installed: `pip install -r requirements.txt`
- Check `.env` file exists and is properly configured

**Frontend can't connect to backend:**
- Verify backend is running on `http://localhost:5000`
- Check CORS configuration in `.env`
- Ensure `frontend-integration.js` is included in HTML

**Database errors:**
- Delete `acme_storefront.db` to reset database
- Run `python app.py` to recreate with sample data

### Getting Help

1. Check the logs in `logs/acme_storefront.log`
2. Run tests: `python -m pytest -q`
3. Check browser console for frontend errors

## 🎯 Next Steps

### Immediate Enhancements
- [ ] User authentication and accounts
- [ ] Payment gateway integration (Stripe/PayPal)
- [ ] Email notifications for orders
- [ ] Admin dashboard for product management
- [ ] Advanced search and filtering

### Future Features
- [ ] Customer reviews and ratings
- [ ] Wishlist functionality
- [ ] Inventory alerts for low stock
- [ ] Analytics and reporting
- [ ] Mobile app integration

This complete system provides a solid foundation for a goods e-commerce business with room for future growth and customization.