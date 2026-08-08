#!/usr/bin/env python3
"""
Acme Storefront Backend Server Startup Script
==============================================

Production-ready startup script with proper configuration and logging.
"""

import os
import sys
import logging
from datetime import datetime
from sqlalchemy import text
from app import create_app, db, init_sample_data
from sqlalchemy import text
from app import create_app, db, init_sample_data

# Phase A: this script used to be the entry point for ``python run.py``.
# The storefront template is no longer a runnable app on its own; the
# superapp clones this directory per generated bundle. Rejecting direct
# invocation here keeps the previous behaviour discoverable but explicit.
sys.stderr.write(
    "\n[run.py] templates/storefront/backend/ is a template bundle, not\n"
    "a deployable target. Use the superapp instead:\n\n"
    "    python -m superapp.app\n"
    "\nSee PRODUCTION_READINESS.md (\"Phase A: runtime boundary\") for\n"
    "the rationale.\n"
)
sys.exit(2)

app = create_app()

# Configure logging
def setup_logging():
    """Configure application logging"""
    log_level = os.environ.get('LOG_LEVEL', 'INFO').upper()
    log_file = os.environ.get('LOG_FILE', 'logs/acme_storefront.log')
    
    # Create logs directory if it doesn't exist
    os.makedirs(os.path.dirname(log_file), exist_ok=True)
    
    # Configure logging format
    logging.basicConfig(
        level=getattr(logging, log_level),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler(sys.stdout)
        ]
    )
    
    # Log startup information
    logger = logging.getLogger(__name__)
    logger.info("=" * 60)
    logger.info("Acme Storefront Backend Starting Up")
    logger.info("=" * 60)
    logger.info(f"Environment: {os.environ.get('FLASK_ENV', 'production')}")
    logger.info(f"Log Level: {log_level}")
    logger.info(f"Log File: {log_file}")
    logger.info(f"Database: {app.config['SQLALCHEMY_DATABASE_URI']}")
    logger.info(f"Debug Mode: {app.debug}")
    
    return logger

def initialize_database():
    """Initialize database with tables and sample data"""
    logger = logging.getLogger(__name__)
    
    try:
        with app.app_context():
            # Create tables
            db.create_all()
            logger.info("Database tables created successfully")
            
            # Initialize sample data
            init_sample_data()
            logger.info("Sample data initialized successfully")
            
    except Exception as e:
        logger.error(f"Database initialization failed: {str(e)}")
        sys.exit(1)

def check_environment():
    """Check environment variables and dependencies"""
    logger = logging.getLogger(__name__)
    
    # Check required environment variables
    required_vars = ['SECRET_KEY']
    missing_vars = [var for var in required_vars if not os.environ.get(var)]
    
    if missing_vars:
        logger.warning(f"Missing environment variables: {', '.join(missing_vars)}")
        logger.warning("Using default values - not recommended for production")
    
    # Check database connectivity
    try:
        with app.app_context():
            db.session.execute(db.text('SELECT 1'))
        logger.info("Database connection test successful")
    except Exception as e:
        logger.error(f"Database connection failed: {str(e)}")
        sys.exit(1)

def print_startup_banner():
    """Print startup banner with useful information"""
    logger = logging.getLogger(__name__)
    
    port = int(os.environ.get('PORT', 5000))
    host = os.environ.get('HOST', '0.0.0.0')
    
    banner = f"""
    
    🛍️ Acme Storefront Backend API 🛍️
    
    Server Information:
    ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    • Server URL: http://{host}:{port}
    • API Base: http://{host}:{port}/api
    • Environment: {os.environ.get('FLASK_ENV', 'production')}
    • Debug Mode: {app.debug}
    • Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
    
    Available Endpoints:
    ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    • Health Check: GET /api/health
    • Products: GET /api/products
    • Categories: GET /api/categories
    • Cart: GET /api/cart
    • Orders: POST /api/orders
    • Blog: GET /api/blog/posts

    Frontend Integration:
    ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    Configure your frontend to use this API base URL:
    http://{host}:{port}/api

    Documentation:
    ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    See docs/API.md for the full route inventory
    Run `pytest -q` for the test suite

    """
    
    print(banner)
    logger.info("Acme Storefront Backend started successfully")

def main():
    """Main application entry point"""
    # Windows consoles default to a codepage (e.g. cp1252) that can't encode
    # the emoji in print_startup_banner()'s banner, crashing startup before
    # app.run() is ever reached. Force UTF-8 stdout so it works regardless of
    # the host console's codepage.
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')

    # Setup logging
    logger = setup_logging()
    
    try:
        # Check environment
        check_environment()
        
        # Initialize database
        initialize_database()
        
        # Print startup information
        print_startup_banner()
        
        # Get server configuration
        port = int(os.environ.get('PORT', 5000))
        host = os.environ.get('HOST', '0.0.0.0')
        debug = os.environ.get('FLASK_ENV') == 'development'
        
        # Start the server
        app.run(
            host=host,
            port=port,
            debug=debug,
            threaded=True
        )
        
    except KeyboardInterrupt:
        logger.info("Server shutdown requested by user")
    except Exception as e:
        logger.error(f"Server startup failed: {str(e)}")
        sys.exit(1)

if __name__ == '__main__':
    main()