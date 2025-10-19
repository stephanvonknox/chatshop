# Alpine Gold Honey Backend

A comprehensive Python Flask backend for the Alpine Gold honey e-commerce website. This backend provides a complete REST API for managing products, shopping cart, orders, blog posts, and user interactions.

## Features

### 🛒 E-commerce Core
- **Product Catalog**: Full product management with categories, descriptions, pricing, and inventory
- **Shopping Cart**: Session-based cart with add, update, remove functionality
- **Order Processing**: Complete order workflow with payment integration ready
- **Inventory Management**: Stock tracking and low-stock alerts
- **Promo Codes**: Discount system with percentage and fixed amount discounts

### 📝 Content Management
- **Blog System**: Full blog functionality with posts, tags, and publishing
- **Product Reviews**: Customer review system with ratings and comments
- **Categories**: Hierarchical product categorization
- **Search**: Global search across products and blog content

### 🔧 Technical Features
- **RESTful API**: Clean, well-documented REST endpoints
- **Database**: SQLAlchemy ORM with SQLite/PostgreSQL support
- **CORS Support**: Cross-origin requests for frontend integration
- **Session Management**: Secure session handling for cart persistence
- **Error Handling**: Comprehensive error handling and logging
- **Testing**: Full test suite with pytest

## Quick Start

### 1. Installation

```bash
# Clone or navigate to the backend directory
cd backend

# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configuration

```bash
# Copy environment file
cp .env.example .env

# Edit .env file with your configuration
# The defaults work for development
```

### 3. Run the Server

```bash
# Simple start (development)
python app.py

# Or use the full startup script
python run.py

# Or with gunicorn (production)
gunicorn -w 4 -b 0.0.0.0:5000 app:app
```

The server will start on `http://localhost:5000` by default.

### 4. Test the API

```bash
# Run tests
python -m pytest test_api.py -v

# Or test with the API client
python api_client.py

# Check health endpoint
curl http://localhost:5000/api/health
```

## API Endpoints

### Core Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/health` | Health check |
| `GET` | `/api/products` | Get products with filtering |
| `GET` | `/api/products/{slug}` | Get single product |
| `GET` | `/api/categories` | Get all categories |
| `GET` | `/api/search?q={query}` | Global search |

### Shopping Cart

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/cart` | Get current cart |
| `POST` | `/api/cart/add` | Add item to cart |
| `PUT` | `/api/cart/update` | Update cart item |
| `DELETE` | `/api/cart/remove/{id}` | Remove cart item |
| `DELETE` | `/api/cart/clear` | Clear entire cart |

### Orders

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/orders` | Create new order |
| `GET` | `/api/orders/{order_number}` | Get order details |

### Blog

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/blog/posts` | Get blog posts |
| `GET` | `/api/blog/posts/{slug}` | Get single blog post |

### Reviews & Promo Codes

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/products/{id}/reviews` | Add product review |
| `POST` | `/api/promo/validate` | Validate promo code |

## Frontend Integration

### JavaScript/Fetch Example

```javascript
// Get products
const response = await fetch('http://localhost:5000/api/products');
const data = await response.json();
console.log(data.products);

// Add to cart
const cartResponse = await fetch('http://localhost:5000/api/cart/add', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
  },
  credentials: 'include', // Important for session cookies
  body: JSON.stringify({
    product_id: 1,
    quantity: 2
  })
});
```

### Python Client Example

```python
from api_client import AlpineGoldAPIClient

# Initialize client
client = AlpineGoldAPIClient('http://localhost:5000')

# Get products
products = client.get_products(featured=True)

# Add to cart
cart = client.add_to_cart(product_id=1, quantity=2)

# Create order
order = client.create_order(
    email='customer@example.com',
    shipping_address={
        'first_name': 'John',
        'last_name': 'Doe',
        'address_line_1': '123 Main St',
        'city': 'Denver',
        'state': 'CO',
        'postal_code': '80202',
        'country': 'US'
    },
    payment_method='credit_card'
)
```

## Database Schema

### Key Models

- **Product**: Product catalog with pricing, inventory, and metadata
- **Category**: Product categorization
- **Cart/CartItem**: Shopping cart functionality
- **Order/OrderItem**: Order processing and history
- **User**: Customer accounts (basic implementation)
- **BlogPost**: Blog/content management
- **Review**: Product reviews and ratings
- **PromoCode**: Discount codes and promotions

### Sample Data

The backend automatically creates sample data including:
- 5 honey products with detailed information
- 3 product categories
- 3 blog posts
- 2 promo codes (WELCOME10, FREESHIP)

## Configuration

### Environment Variables

Key environment variables (see `.env.example`):

```bash
# Flask Configuration
FLASK_ENV=development
SECRET_KEY=***REDACTED***

# Database
DATABASE_URL=sqlite:///alpine_gold.db

# Server
PORT=5000
HOST=0.0.0.0

# CORS (for frontend integration)
CORS_ORIGINS=http://localhost:5000,http://127.0.0.1:5000
```

### Production Deployment

For production deployment:

1. Set `FLASK_ENV=production`
2. Use a production database (PostgreSQL recommended)
3. Set strong `SECRET_KEY`
4. Configure proper CORS origins
5. Use gunicorn or similar WSGI server
6. Set up SSL/HTTPS
7. Configure logging and monitoring

## Testing

```bash
# Run all tests
python -m pytest test_api.py -v

# Run specific test class
python -m pytest test_api.py::TestProductEndpoints -v

# Run with coverage
pip install pytest-cov
python -m pytest test_api.py --cov=app --cov-report=html
```

## Development

### Adding New Endpoints

1. Define new model in `app.py` if needed
2. Add route handler function
3. Update database with `db.create_all()`
4. Add tests in `test_api.py`
5. Update API client in `api_client.py`

### Database Migrations

```bash
# Initialize migrations (first time)
flask db init

# Create migration
flask db migrate -m "Description of changes"

# Apply migration
flask db upgrade
```

# Database Backup

A backup script has been added to ensure regular database backups. The script is located at `scripts/backup-database.sh` and can be scheduled using `cron`.

# Database Migrations

Sequelize has been set up for managing database migrations. Use the following commands:
- Create a migration: `npx sequelize-cli migration:generate --name migration-name`
- Run migrations: `npx sequelize-cli db:migrate`

# Automated Tests

Tests for data persistence have been added. Run the tests using:
```bash
npm test
```

## Architecture

The backend follows a clean architecture pattern:

- **Models**: SQLAlchemy models define data structure
- **Routes**: Flask routes handle HTTP requests
- **Business Logic**: Utility functions handle complex operations
- **Database**: SQLAlchemy manages data persistence
- **Testing**: Comprehensive test coverage
- **Configuration**: Environment-based configuration

## Performance Considerations

- **Database Indexing**: Key fields are indexed for performance
- **Query Optimization**: Efficient database queries with proper joins
- **Pagination**: All list endpoints support pagination
- **Caching**: Ready for Redis/Memcached integration
- **CORS**: Optimized for frontend integration

## Security Features

- **Session Management**: Secure session handling
- **Input Validation**: Request validation and sanitization
- **SQL Injection Protection**: SQLAlchemy ORM prevents SQL injection
- **CORS Configuration**: Configurable cross-origin policies
- **Error Handling**: Secure error messages

## Support

This backend is designed to integrate seamlessly with the Alpine Gold honey website frontend. It provides all necessary e-commerce functionality while maintaining clean, maintainable code.

For questions or issues, refer to the test files and API client for usage examples.