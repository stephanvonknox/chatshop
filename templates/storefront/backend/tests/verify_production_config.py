#!/usr/bin/env python3
"""
PhonePe Production Verification Script
Verifies that production credentials are correctly configured
"""

import os
import sys
from pathlib import Path

# Load environment variables
try:
    from dotenv import load_dotenv
    env_path = Path(__file__).parent / '.env'
    load_dotenv(env_path)
except ImportError:
    print("⚠️  python-dotenv not installed. Install with: pip install python-dotenv")
    sys.exit(1)

def check_config():
    """Verify PhonePe production configuration"""
    
    print("=" * 60)
    print("PhonePe Production Configuration Verification")
    print("=" * 60)
    print()
    
    # Expected production values
    EXPECTED_MERCHANT_ID = "SU2511301350443610843899"
    EXPECTED_BASE_URL = "https://api.phonepe.com/apis/pg"
    EXPECTED_ENV = "production"
    
    # Get current values
    current_merchant_id = os.getenv('PHONEPE_MERCHANT_ID')
    current_salt_key = os.getenv('PHONEPE_SALT_KEY')
    current_salt_index = os.getenv('PHONEPE_SALT_INDEX')
    current_base_url = os.getenv('PHONEPE_BASE_URL')
    current_env = os.getenv('PHONEPE_ENV')
    
    # Verification results
    checks = []
    
    # Check 1: Environment
    if current_env == EXPECTED_ENV:
        print("✅ Environment: production")
        checks.append(True)
    else:
        print(f"❌ Environment: {current_env} (Expected: {EXPECTED_ENV})")
        checks.append(False)
    
    # Check 2: Merchant ID
    if current_merchant_id == EXPECTED_MERCHANT_ID:
        print("✅ Merchant ID: SU2511301350443610843899")
        checks.append(True)
    else:
        print(f"❌ Merchant ID: {current_merchant_id}")
        print(f"   Expected: {EXPECTED_MERCHANT_ID}")
        checks.append(False)
    
    # Check 3: Base URL
    if current_base_url == EXPECTED_BASE_URL:
        print("✅ API URL: https://api.phonepe.com/apis/pg")
        checks.append(True)
    else:
        print(f"❌ API URL: {current_base_url}")
        print(f"   Expected: {EXPECTED_BASE_URL}")
        checks.append(False)
    
    # Check 4: Salt Key present
    if current_salt_key and len(current_salt_key) > 30:
        print("✅ Salt Key: Configured (hidden for security)")
        checks.append(True)
    else:
        print("❌ Salt Key: Not configured or invalid")
        checks.append(False)
    
    # Check 5: Salt Index
    if current_salt_index == "1":
        print("✅ Salt Index: 1")
        checks.append(True)
    else:
        print(f"❌ Salt Index: {current_salt_index} (Expected: 1)")
        checks.append(False)
    
    print()
    print("=" * 60)
    
    if all(checks):
        print("🎉 SUCCESS: All production credentials are correctly configured!")
        print()
        print("Next Steps:")
        print("1. Test with a ₹10 payment on your website")
        print("2. You should be redirected to PhonePe production (not sandbox)")
        print("3. If you get 404 error, contact PhonePe support for activation")
        print()
        return 0
    else:
        print("⚠️  WARNING: Some configuration issues detected!")
        print()
        print("Please review the errors above and update your .env file")
        print()
        return 1

if __name__ == "__main__":
    sys.exit(check_config())
