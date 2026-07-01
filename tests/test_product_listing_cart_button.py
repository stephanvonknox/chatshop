"""
Test cases for Product Listing Page cart button functionality
Tests that the cart button correctly links to cart.html
"""

import pytest
import re
from pathlib import Path
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
PRODUCT_LISTING_PAGE = ROOT / "Product_Listing_Page.html"
CART_PAGE = ROOT / "cart.html"


def test_product_listing_page_has_cart_button():
    """Test that Product_Listing_Page.html has a cart button"""
    content = PRODUCT_LISTING_PAGE.read_text(encoding="utf-8")
    
    soup = BeautifulSoup(content, 'html.parser')
    
    # Find cart button - should be an anchor tag with cart text/icon
    cart_links = soup.find_all('a', string=re.compile(r'🛒|Cart', re.IGNORECASE))
    
    assert len(cart_links) > 0, "Cart button not found on Product Listing Page"
    print(f"✓ Found {len(cart_links)} cart button(s)")


def test_cart_button_links_to_correct_page():
    """Test that the cart button links to cart.html"""
    content = PRODUCT_LISTING_PAGE.read_text(encoding="utf-8")
    
    soup = BeautifulSoup(content, 'html.parser')
    
    # Find the main cart button in header
    cart_button = soup.find('a', string=re.compile(r'🛒.*Cart'))
    
    assert cart_button is not None, "Cart button not found"
    
    href = cart_button.get('href')
    assert href is not None, "Cart button has no href attribute"
    
    # Verify it points to cart.html
    assert href == 'cart.html', f"Cart button href is '{href}', expected 'cart.html'"
    print(f"✓ Cart button correctly links to: {href}")


def test_cart_button_is_in_header():
    """Test that the cart button is located in the header section"""
    content = PRODUCT_LISTING_PAGE.read_text(encoding="utf-8")
    
    soup = BeautifulSoup(content, 'html.parser')
    
    # Find header
    header = soup.find('header')
    assert header is not None, "Header not found on page"
    
    # Find cart button within header
    cart_button = header.find('a', string=re.compile(r'🛒.*Cart'))
    assert cart_button is not None, "Cart button not found in header"
    print("✓ Cart button is located in header")


def test_cart_button_has_proper_styling():
    """Test that the cart button has appropriate CSS classes"""
    content = PRODUCT_LISTING_PAGE.read_text(encoding="utf-8")
    
    soup = BeautifulSoup(content, 'html.parser')
    
    cart_button = soup.find('a', string=re.compile(r'🛒.*Cart'))
    assert cart_button is not None, "Cart button not found"
    
    classes = cart_button.get('class', [])
    assert 'btn' in classes, "Cart button missing 'btn' class"
    assert 'btn-primary' in classes, "Cart button missing 'btn-primary' class"
    print(f"✓ Cart button has proper classes: {' '.join(classes)}")


def test_cart_button_not_linking_to_old_page():
    """Test that cart button does NOT link to old honeyCart.html"""
    content = PRODUCT_LISTING_PAGE.read_text(encoding="utf-8")
    
    soup = BeautifulSoup(content, 'html.parser')
    
    # Find all links that might be cart-related
    all_cart_links = soup.find_all('a', href=re.compile(r'cart', re.IGNORECASE))
    
    for link in all_cart_links:
        href = link.get('href', '')
        assert 'honeyCart.html' not in href, f"Found old cart link: {href}"
    
    print("✓ No references to old honeyCart.html found")


def test_cart_page_exists():
    """Test that cart.html file exists"""
    assert CART_PAGE.exists(), "cart.html file does not exist"
    print(f"✓ cart.html file exists at {CART_PAGE}")


def test_cart_button_accessibility():
    """Test that cart button is accessible (has proper text)"""
    content = PRODUCT_LISTING_PAGE.read_text(encoding="utf-8")
    
    soup = BeautifulSoup(content, 'html.parser')
    
    cart_button = soup.find('a', string=re.compile(r'🛒.*Cart'))
    assert cart_button is not None, "Cart button not found"
    
    button_text = cart_button.get_text().strip()
    assert 'Cart' in button_text, f"Cart button text '{button_text}' should contain 'Cart'"
    print(f"✓ Cart button has accessible text: '{button_text}'")


if __name__ == '__main__':
    # Run tests with verbose output
    pytest.main([__file__, '-v', '-s'])
