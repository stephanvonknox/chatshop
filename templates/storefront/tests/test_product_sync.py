#!/usr/bin/env python3
"""
Professional Testing Suite for Product Synchronization
Tests sync between ProductsAdmin.html and Product_Listing_Page.html
"""

import pytest
import requests
import json
import time
import sys
from typing import Dict, List, Any
from datetime import datetime

# Quarantined: this is a standalone diagnostic script (hits production acme-storefront.in
# directly, expects a `result: TestResult` fixture pytest never provides) that
# happens to match pytest's test_*.py collection glob. Not a real pytest suite.
pytestmark = pytest.mark.skip(reason="standalone production diagnostic script, not a pytest suite (no 'result' fixture exists)")

# Configuration
BASE_URL = "https://acme-storefront.in"
API_BASE = f"{BASE_URL}/api"
ADMIN_API = f"{API_BASE}/admin/products"
PUBLIC_API = f"{API_BASE}/products"

class Colors:
    """ANSI color codes for terminal output"""
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

class TestResult:
    """Track test results"""
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.warnings = 0
        self.tests = []
    
    def add_pass(self, test_name: str, message: str = ""):
        self.passed += 1
        self.tests.append(("PASS", test_name, message))
        print(f"{Colors.OKGREEN}✓{Colors.ENDC} {test_name}: {message}")
    
    def add_fail(self, test_name: str, message: str = ""):
        self.failed += 1
        self.tests.append(("FAIL", test_name, message))
        print(f"{Colors.FAIL}✗{Colors.ENDC} {test_name}: {message}")
    
    def add_warning(self, test_name: str, message: str = ""):
        self.warnings += 1
        self.tests.append(("WARN", test_name, message))
        print(f"{Colors.WARNING}⚠{Colors.ENDC} {test_name}: {message}")
    
    def summary(self):
        total = self.passed + self.failed + self.warnings
        print(f"\n{Colors.BOLD}{'='*70}{Colors.ENDC}")
        print(f"{Colors.BOLD}TEST SUMMARY{Colors.ENDC}")
        print(f"{'='*70}")
        print(f"Total Tests: {total}")
        print(f"{Colors.OKGREEN}Passed: {self.passed}{Colors.ENDC}")
        print(f"{Colors.FAIL}Failed: {self.failed}{Colors.ENDC}")
        print(f"{Colors.WARNING}Warnings: {self.warnings}{Colors.ENDC}")
        
        success_rate = (self.passed / total * 100) if total > 0 else 0
        print(f"\n{Colors.BOLD}Success Rate: {success_rate:.1f}%{Colors.ENDC}")
        
        if success_rate >= 90:
            rating = 10
            status = f"{Colors.OKGREEN}EXCELLENT{Colors.ENDC}"
        elif success_rate >= 80:
            rating = 9
            status = f"{Colors.OKGREEN}VERY GOOD{Colors.ENDC}"
        elif success_rate >= 70:
            rating = 8
            status = f"{Colors.OKCYAN}GOOD{Colors.ENDC}"
        elif success_rate >= 60:
            rating = 7
            status = f"{Colors.WARNING}ACCEPTABLE{Colors.ENDC}"
        else:
            rating = 6
            status = f"{Colors.FAIL}NEEDS IMPROVEMENT{Colors.ENDC}"
        
        print(f"{Colors.BOLD}Overall Rating: {rating}/10 - {status}{Colors.ENDC}")
        print(f"{'='*70}\n")
        
        return rating, success_rate

# Test Functions

def test_api_endpoints_exist(result: TestResult):
    """Test 1: Verify both API endpoints are accessible"""
    print(f"\n{Colors.HEADER}TEST 1: API Endpoint Accessibility{Colors.ENDC}")
    
    # Test public API
    try:
        response = requests.get(PUBLIC_API, timeout=10)
        if response.status_code == 200:
            result.add_pass("Public API Accessible", f"Status: {response.status_code}")
        else:
            result.add_fail("Public API Accessible", f"Status: {response.status_code}")
    except Exception as e:
        result.add_fail("Public API Accessible", f"Error: {str(e)}")
    
    # Test admin API
    try:
        response = requests.get(ADMIN_API, timeout=10)
        if response.status_code == 200:
            result.add_pass("Admin API Accessible", f"Status: {response.status_code}")
        else:
            result.add_fail("Admin API Accessible", f"Status: {response.status_code}")
    except Exception as e:
        result.add_fail("Admin API Accessible", f"Error: {str(e)}")

def test_data_consistency(result: TestResult):
    """Test 2: Verify data consistency between endpoints"""
    print(f"\n{Colors.HEADER}TEST 2: Data Consistency{Colors.ENDC}")
    
    try:
        # Get ALL public products across all pages
        public_products = []
        page = 1
        while True:
            response = requests.get(f"{PUBLIC_API}?page={page}&per_page=50", timeout=10)
            data = response.json()
            products = data.get('products', [])
            public_products.extend(products)
            
            if not data.get('pagination', {}).get('has_next', False):
                break
            page += 1
        
        # Get admin products
        admin_response = requests.get(ADMIN_API, timeout=10)
        admin_data = admin_response.json()
        admin_products = admin_data.get('products', [])
        
        # Filter admin products to only active ones
        active_admin_products = [p for p in admin_products if p.get('is_active', True)]
        
        # Test: Public product count should match active admin products
        if len(public_products) == len(active_admin_products):
            result.add_pass("Product Count Sync", f"Both show {len(public_products)} active products")
        else:
            result.add_fail("Product Count Sync", 
                          f"Public: {len(public_products)}, Admin Active: {len(active_admin_products)}")
        
        # Test: All public products should exist in admin
        missing_in_admin = []
        for pub_product in public_products:
            if not any(a['id'] == pub_product['id'] for a in admin_products):
                missing_in_admin.append(pub_product['id'])
        
        if not missing_in_admin:
            result.add_pass("Product Existence Check", "All public products exist in admin")
        else:
            result.add_fail("Product Existence Check", 
                          f"Products missing in admin: {missing_in_admin}")
        
        # Test: Product data consistency
        if public_products and admin_products:
            sample_public = public_products[0]
            sample_admin = next((p for p in admin_products if p['id'] == sample_public['id']), None)
            
            if sample_admin:
                mismatches = []
                for key in ['name', 'price', 'sku']:
                    if key in sample_public and key in sample_admin:
                        if sample_public[key] != sample_admin[key]:
                            mismatches.append(f"{key}: public={sample_public[key]}, admin={sample_admin[key]}")
                
                if not mismatches:
                    result.add_pass("Product Data Consistency", "Sample product data matches")
                else:
                    result.add_fail("Product Data Consistency", f"Mismatches: {', '.join(mismatches)}")
        
    except Exception as e:
        result.add_fail("Data Consistency Test", f"Error: {str(e)}")

def test_attribute_mapping(result: TestResult):
    """Test 3: Verify all admin attributes are available in public API"""
    print(f"\n{Colors.HEADER}TEST 3: Attribute Mapping{Colors.ENDC}")
    
    try:
        # Get sample products from both APIs
        public_response = requests.get(PUBLIC_API, timeout=10)
        public_data = public_response.json()
        public_products = public_data.get('products', [])
        
        admin_response = requests.get(ADMIN_API, timeout=10)
        admin_data = admin_response.json()
        admin_products = admin_data.get('products', [])
        
        if not public_products or not admin_products:
            result.add_fail("Attribute Mapping", "No products found to test")
            return
        
        # Essential attributes that must be in public view
        essential_attrs = [
            'id', 'name', 'price', 'sku', 'description', 'short_description',
            'image_url', 'is_featured', 'stock_quantity', 'is_in_stock'
        ]
        
        sample_public = public_products[0]
        missing_attrs = []
        
        for attr in essential_attrs:
            if attr not in sample_public:
                missing_attrs.append(attr)
        
        if not missing_attrs:
            result.add_pass("Essential Attributes Present", 
                          f"All {len(essential_attrs)} essential attributes found")
        else:
            result.add_fail("Essential Attributes Present", 
                          f"Missing: {', '.join(missing_attrs)}")
        
        # Additional valuable attributes
        valuable_attrs = [
            'category', 'category_name', 'variants', 'floral_notes', 
            'harvest_altitude', 'harvest_location', 'certifications'
        ]
        
        present_valuable = [attr for attr in valuable_attrs if attr in sample_public]
        
        if len(present_valuable) >= len(valuable_attrs) * 0.7:  # 70% threshold
            result.add_pass("Extended Attributes", 
                          f"{len(present_valuable)}/{len(valuable_attrs)} valuable attributes present")
        else:
            result.add_warning("Extended Attributes", 
                             f"Only {len(present_valuable)}/{len(valuable_attrs)} valuable attributes present")
        
    except Exception as e:
        result.add_fail("Attribute Mapping Test", f"Error: {str(e)}")

def test_cache_control(result: TestResult):
    """Test 4: Verify proper cache control headers"""
    print(f"\n{Colors.HEADER}TEST 4: Cache Control{Colors.ENDC}")
    
    # Test public API cache headers
    try:
        response = requests.head(PUBLIC_API, timeout=10)
        cache_header = response.headers.get('Cache-Control', '')
        
        if 'no-cache' in cache_header or 'no-store' in cache_header:
            result.add_pass("Public API Cache Control", f"Headers: {cache_header}")
        else:
            result.add_warning("Public API Cache Control", 
                             f"May allow caching. Headers: {cache_header}")
    except Exception as e:
        result.add_fail("Public API Cache Control", f"Error: {str(e)}")
    
    # Test admin API cache headers
    try:
        response = requests.head(ADMIN_API, timeout=10)
        cache_header = response.headers.get('Cache-Control', '')
        
        if 'no-cache' in cache_header or 'no-store' in cache_header:
            result.add_pass("Admin API Cache Control", f"Headers: {cache_header}")
        else:
            result.add_warning("Admin API Cache Control", 
                             f"May allow caching. Headers: {cache_header}")
    except Exception as e:
        result.add_fail("Admin API Cache Control", f"Error: {str(e)}")
    
    # Test HTML page cache headers
    try:
        response = requests.head(f"{BASE_URL}/Product_Listing_Page.html", timeout=10)
        cache_header = response.headers.get('Cache-Control', '')
        
        if 'no-cache' in cache_header or 'no-store' in cache_header:
            result.add_pass("Public Page Cache Control", f"Headers: {cache_header}")
        else:
            result.add_warning("Public Page Cache Control", 
                             f"May allow caching. Headers: {cache_header}")
    except Exception as e:
        result.add_fail("Public Page Cache Control", f"Error: {str(e)}")

def test_soft_delete_architecture(result: TestResult):
    """Test 5: Verify soft delete implementation"""
    print(f"\n{Colors.HEADER}TEST 5: Soft Delete Architecture{Colors.ENDC}")
    
    try:
        # Get admin products
        admin_response = requests.get(ADMIN_API, timeout=10)
        admin_data = admin_response.json()
        admin_products = admin_data.get('products', [])
        
        # Check if any inactive products exist
        inactive_products = [p for p in admin_products if not p.get('is_active', True)]
        active_products = [p for p in admin_products if p.get('is_active', True)]
        
        # Get ALL public products across all pages
        public_products = []
        page = 1
        while True:
            response = requests.get(f"{PUBLIC_API}?page={page}&per_page=50", timeout=10)
            data = response.json()
            products = data.get('products', [])
            public_products.extend(products)
            
            if not data.get('pagination', {}).get('has_next', False):
                break
            page += 1
        
        # Test: Admin should have is_active field
        if admin_products and 'is_active' in admin_products[0]:
            result.add_pass("Soft Delete Field Present", "is_active field exists in admin products")
        else:
            result.add_fail("Soft Delete Field Present", "is_active field missing")
        
        # Test: Public should only show active products
        inactive_in_public = []
        if inactive_products:
            for inactive in inactive_products:
                if any(p['id'] == inactive['id'] for p in public_products):
                    inactive_in_public.append(inactive['id'])
        
        if not inactive_in_public:
            result.add_pass("Inactive Products Hidden", "Inactive products not visible in public API")
        else:
            result.add_fail("Inactive Products Hidden", 
                          f"Inactive products visible: {inactive_in_public}")
        
        # Test: Active products should be in public
        active_not_in_public = []
        for active in active_products:
            if not any(p['id'] == active['id'] for p in public_products):
                active_not_in_public.append(active['id'])
        
        if not active_not_in_public:
            result.add_pass("Active Products Visible", "All active products visible in public API")
        else:
            result.add_fail("Active Products Visible", 
                          f"Active products missing: {active_not_in_public}")
        
        # Report statistics
        total_products = len(admin_products)
        print(f"  {Colors.OKCYAN}ℹ{Colors.ENDC} Total products in admin: {total_products}")
        print(f"  {Colors.OKCYAN}ℹ{Colors.ENDC} Active products: {len(active_products)}")
        print(f"  {Colors.OKCYAN}ℹ{Colors.ENDC} Inactive products: {len(inactive_products)}")
        print(f"  {Colors.OKCYAN}ℹ{Colors.ENDC} Public products: {len(public_products)}")
        
    except Exception as e:
        result.add_fail("Soft Delete Architecture", f"Error: {str(e)}")

def test_pagination_consistency(result: TestResult):
    """Test 6: Verify pagination works correctly"""
    print(f"\n{Colors.HEADER}TEST 6: Pagination Consistency{Colors.ENDC}")
    
    try:
        # Test public API pagination
        public_response = requests.get(PUBLIC_API, timeout=10)
        public_data = public_response.json()
        
        if 'pagination' in public_data:
            pagination = public_data['pagination']
            total = pagination.get('total', 0)
            per_page = pagination.get('per_page', 0)
            pages = pagination.get('pages', 0)
            
            # Verify pagination math
            expected_pages = (total + per_page - 1) // per_page if per_page > 0 else 0
            
            if pages == expected_pages:
                result.add_pass("Public Pagination Math", 
                              f"{total} products, {per_page} per page = {pages} pages")
            else:
                result.add_fail("Public Pagination Math", 
                              f"Expected {expected_pages} pages, got {pages}")
        else:
            result.add_warning("Public Pagination", "No pagination info in response")
        
        # Test admin API pagination
        admin_response = requests.get(ADMIN_API, timeout=10)
        admin_data = admin_response.json()
        
        if 'pagination' in admin_data:
            pagination = admin_data['pagination']
            total = pagination.get('total', 0)
            per_page = pagination.get('per_page', 0)
            pages = pagination.get('pages', 0)
            
            expected_pages = (total + per_page - 1) // per_page if per_page > 0 else 0
            
            if pages == expected_pages:
                result.add_pass("Admin Pagination Math", 
                              f"{total} products, {per_page} per page = {pages} pages")
            else:
                result.add_fail("Admin Pagination Math", 
                              f"Expected {expected_pages} pages, got {pages}")
        else:
            result.add_warning("Admin Pagination", "No pagination info in response")
        
    except Exception as e:
        result.add_fail("Pagination Consistency", f"Error: {str(e)}")

def test_response_time(result: TestResult):
    """Test 7: Verify acceptable response times"""
    print(f"\n{Colors.HEADER}TEST 7: Response Time Performance{Colors.ENDC}")
    
    # Test public API response time
    try:
        start = time.time()
        response = requests.get(PUBLIC_API, timeout=10)
        duration = (time.time() - start) * 1000  # Convert to ms
        
        if duration < 500:
            result.add_pass("Public API Response Time", f"{duration:.0f}ms (Excellent)")
        elif duration < 1000:
            result.add_pass("Public API Response Time", f"{duration:.0f}ms (Good)")
        elif duration < 2000:
            result.add_warning("Public API Response Time", f"{duration:.0f}ms (Acceptable)")
        else:
            result.add_fail("Public API Response Time", f"{duration:.0f}ms (Too slow)")
    except Exception as e:
        result.add_fail("Public API Response Time", f"Error: {str(e)}")
    
    # Test admin API response time
    try:
        start = time.time()
        response = requests.get(ADMIN_API, timeout=10)
        duration = (time.time() - start) * 1000
        
        if duration < 500:
            result.add_pass("Admin API Response Time", f"{duration:.0f}ms (Excellent)")
        elif duration < 1000:
            result.add_pass("Admin API Response Time", f"{duration:.0f}ms (Good)")
        elif duration < 2000:
            result.add_warning("Admin API Response Time", f"{duration:.0f}ms (Acceptable)")
        else:
            result.add_fail("Admin API Response Time", f"{duration:.0f}ms (Too slow)")
    except Exception as e:
        result.add_fail("Admin API Response Time", f"Error: {str(e)}")

def test_data_integrity(result: TestResult):
    """Test 8: Verify data types and structure integrity"""
    print(f"\n{Colors.HEADER}TEST 8: Data Integrity{Colors.ENDC}")
    
    try:
        public_response = requests.get(PUBLIC_API, timeout=10)
        public_data = public_response.json()
        public_products = public_data.get('products', [])
        
        if not public_products:
            result.add_warning("Data Integrity", "No products to test")
            return
        
        sample = public_products[0]
        integrity_issues = []
        
        # Check numeric fields are actually numeric
        if 'price' in sample:
            if not isinstance(sample['price'], (int, float)):
                integrity_issues.append(f"price is {type(sample['price'])}, expected number")
        
        if 'stock_quantity' in sample:
            if not isinstance(sample['stock_quantity'], int):
                integrity_issues.append(f"stock_quantity is {type(sample['stock_quantity'])}, expected int")
        
        # Check string fields
        if 'name' in sample:
            if not isinstance(sample['name'], str):
                integrity_issues.append(f"name is {type(sample['name'])}, expected string")
        
        # Check boolean fields
        if 'is_active' in sample:
            if not isinstance(sample['is_active'], bool):
                integrity_issues.append(f"is_active is {type(sample['is_active'])}, expected boolean")
        
        if 'is_featured' in sample:
            if not isinstance(sample['is_featured'], bool):
                integrity_issues.append(f"is_featured is {type(sample['is_featured'])}, expected boolean")
        
        if not integrity_issues:
            result.add_pass("Data Type Integrity", "All field types are correct")
        else:
            result.add_fail("Data Type Integrity", f"Issues: {'; '.join(integrity_issues)}")
        
        # Check for required fields
        required_fields = ['id', 'name', 'price']
        missing_fields = [f for f in required_fields if f not in sample]
        
        if not missing_fields:
            result.add_pass("Required Fields Present", "All required fields exist")
        else:
            result.add_fail("Required Fields Present", f"Missing: {', '.join(missing_fields)}")
        
    except Exception as e:
        result.add_fail("Data Integrity Test", f"Error: {str(e)}")

def main():
    """Run all tests"""
    print(f"\n{Colors.BOLD}{Colors.HEADER}")
    print("=" * 70)
    print("PROFESSIONAL PRODUCT SYNCHRONIZATION TEST SUITE")
    print("Testing: ProductsAdmin.html ↔ Product_Listing_Page.html")
    print("=" * 70)
    print(f"{Colors.ENDC}\n")
    print(f"Base URL: {BASE_URL}")
    print(f"Test Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    result = TestResult()
    
    # Run all tests
    test_api_endpoints_exist(result)
    test_data_consistency(result)
    test_attribute_mapping(result)
    test_cache_control(result)
    test_soft_delete_architecture(result)
    test_pagination_consistency(result)
    test_response_time(result)
    test_data_integrity(result)
    
    # Print summary
    rating, success_rate = result.summary()
    
    # Detailed recommendations
    print(f"{Colors.BOLD}RECOMMENDATIONS:{Colors.ENDC}")
    if result.failed > 0:
        print(f"{Colors.FAIL}• Fix {result.failed} failed test(s) immediately{Colors.ENDC}")
    if result.warnings > 0:
        print(f"{Colors.WARNING}• Address {result.warnings} warning(s) for optimization{Colors.ENDC}")
    if success_rate >= 90:
        print(f"{Colors.OKGREEN}• Excellent sync implementation!{Colors.ENDC}")
        print(f"{Colors.OKGREEN}• Consider adding automated CI/CD testing{Colors.ENDC}")
    
    print(f"\n{Colors.BOLD}Test Completed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}{Colors.ENDC}\n")
    
    return 0 if result.failed == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
