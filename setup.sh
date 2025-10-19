#!/bin/bash

# Alpine Gold Honey - Complete Setup Script
# =========================================
# This script sets up and runs the complete Alpine Gold honey e-commerce system

set -e  # Exit on any error

echo "🍯 Alpine Gold Honey - Complete Setup"
echo "====================================="

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${GREEN}✓${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}⚠${NC} $1"
}

print_error() {
    echo -e "${RED}✗${NC} $1"
}

print_info() {
    echo -e "${BLUE}ℹ${NC} $1"
}

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    print_error "Python 3 is required but not installed."
    exit 1
fi

print_status "Python 3 is installed"

# Create backend directory if it doesn't exist
if [ ! -d "backend" ]; then
    print_warning "Backend directory not found, creating it..."
    mkdir -p backend
fi

# Change to backend directory
cd backend

print_info "Setting up Python backend..."

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    print_info "Creating Python virtual environment..."
    python3 -m venv venv
    print_status "Virtual environment created"
fi

# Activate virtual environment
print_info "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
print_info "Upgrading pip..."
pip install --upgrade pip

# Install requirements
if [ -f "requirements.txt" ]; then
    print_info "Installing Python dependencies..."
    pip install -r requirements.txt
    print_status "Dependencies installed"
else
    print_warning "requirements.txt not found, installing basic dependencies..."
    pip install Flask Flask-CORS Flask-SQLAlchemy Flask-Migrate Werkzeug python-dotenv gunicorn
fi

# Create .env file if it doesn't exist
if [ ! -f ".env" ]; then
    if [ -f ".env.example" ]; then
        print_info "Creating .env file from example..."
        cp .env.example .env
        print_status ".env file created"
    else
        print_info "Creating basic .env file..."
        cat > .env << EOL
FLASK_APP=app.py
FLASK_ENV=development
SECRET_KEY=***REDACTED***
DATABASE_URL=sqlite:///alpine_gold.db
PORT=5000
HOST=0.0.0.0
CORS_ORIGINS=http://localhost:5000,http://127.0.0.1:5000
EOL
        print_status "Basic .env file created"
    fi
fi

# Create logs directory
mkdir -p logs

# Initialize database and start server
print_info "Starting Alpine Gold Honey backend server..."
print_info "Server will be available at: http://localhost:5000"
print_info "API base URL: http://localhost:5000/api"
print_info ""
print_info "Available endpoints:"
print_info "  • Health Check: GET /api/health"
print_info "  • Products: GET /api/products"
print_info "  • Cart: GET /api/cart"
print_info "  • Blog: GET /api/blog/posts"
print_info ""
print_warning "Press Ctrl+C to stop the server"
print_info ""

# Check if app.py exists
if [ ! -f "app.py" ]; then
    print_error "app.py not found in backend directory!"
    print_info "Please make sure all backend files are in the 'backend' directory."
    exit 1
fi

# Start the server
if [ -f "run.py" ]; then
    python run.py
else
    python app.py
fi