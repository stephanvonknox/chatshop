"""Pure PhonePe HTTP transport -- OAuth token fetch (module-level cache,
mirroring the original's in-process cache), checksum generation/verification,
and the raw V1/V2 API calls. Owns no persistence (Order writes stay with
orders' usecases; see architecture-new.md SS18: clients never touch the DB).
All config (credentials, URLs) is passed in explicitly rather than read from
settings here, matching clients/messaging/smtp_email.py's shape."""
import base64
import hashlib
import json
import logging
import time
from typing import Optional

import requests

logger = logging.getLogger(__name__)

_token_cache = {'access_token': None, 'expires_at': 0}


def get_oauth_token(*, client_id: str, client_secret: str, client_version: str, auth_url: str) -> Optional[str]:
    'Get OAuth access token for PhonePe V2 API (cached until expiry).'
    if _token_cache['access_token'] and _token_cache['expires_at'] > time.time():
        return _token_cache['access_token']

    if not client_id or not client_secret:
        logger.warning("PhonePe OAuth credentials not configured")
        return None

    try:
        response = requests.post(
            auth_url,
            headers={'Content-Type': 'application/x-www-form-urlencoded'},
            data={
                'client_id': client_id,
                'client_version': client_version,
                'client_secret': client_secret,
                'grant_type': 'client_credentials',
            },
            timeout=30,
        )
        if response.status_code == 200:
            data = response.json()
            _token_cache['access_token'] = data.get('access_token')
            # Set expiry with 5-minute buffer
            _token_cache['expires_at'] = data.get('expires_at', time.time() + 3600) - 300
            logger.info("PhonePe OAuth token obtained successfully")
            return _token_cache['access_token']
        logger.error(f"Failed to get PhonePe OAuth token: {response.status_code} - {response.text}")
        return None
    except Exception as e:
        logger.error(f"Error getting PhonePe OAuth token: {str(e)}")
        return None


def generate_checksum(payload_base64: str, endpoint: str, *, salt_key: str, salt_index: str) -> str:
    'Generate X-VERIFY checksum for PhonePe V1 API calls.'
    verification_str = payload_base64 + endpoint + salt_key
    checksum = hashlib.sha256(verification_str.encode('utf-8')).hexdigest()
    return f"{checksum}###{salt_index}"


def verify_callback_checksum(response_base64: str, x_verify: str, *, salt_key: str, salt_index: str) -> bool:
    'Verify callback/webhook checksum from PhonePe.'
    if not salt_key:
        logger.warning("PHONEPE_SALT_KEY not configured, skipping verification")
        return True
    verification_str = response_base64 + salt_key
    expected_checksum = hashlib.sha256(verification_str.encode('utf-8')).hexdigest() + "###" + salt_index
    return x_verify == expected_checksum


def initiate_v2_payment(*, base_url: str, merchant_order_id: str, amount_paise: int, redirect_url: str,
                         oauth_token: str, meta_info: dict = None):
    'Call PhonePe V2 API (OAuth-based Standard Checkout). Returns (status_code, resp_data).'
    payload = {
        "merchantOrderId": merchant_order_id,
        "amount": amount_paise,
        "expireAfter": 1200,  # 20 minutes
        "paymentFlow": {
            "type": "PG_CHECKOUT",
            "message": "Payment for Acme Storefront Order",
            "merchantUrls": {"redirectUrl": redirect_url},
        },
    }
    if meta_info:
        payload["metaInfo"] = meta_info

    endpoint = "/checkout/v2/pay"
    url = f"{base_url}{endpoint}"
    headers = {'Content-Type': 'application/json', 'Authorization': f'O-Bearer {oauth_token}'}

    logger.info(f"PhonePe V2 Request - Transaction: {merchant_order_id}, Amount: {amount_paise} paise, URL: {url}")
    response = requests.post(url, json=payload, headers=headers, timeout=30)
    resp_data = response.json()
    logger.info(f"PhonePe V2 response: {resp_data}")
    return response.status_code, resp_data


def initiate_v1_payment(*, base_url: str, merchant_id: str, merchant_transaction_id: str, merchant_user_id: str,
                         amount_paise: int, redirect_url: str, callback_url: str, mobile: str,
                         salt_key: str, salt_index: str) -> dict:
    'Call PhonePe V1 API (checksum-based). Returns the parsed JSON response.'
    logger.info(f"PhonePe V1 Config - Merchant ID: {merchant_id}, Base URL: {base_url}")

    payload = {
        "merchantId": merchant_id,
        "merchantTransactionId": merchant_transaction_id,
        "merchantUserId": str(merchant_user_id)[:36],  # Max 36 chars
        "amount": amount_paise,
        "redirectUrl": redirect_url,
        "redirectMode": "POST",
        "callbackUrl": callback_url,
        "paymentInstrument": {"type": "PAY_PAGE"},
    }
    if mobile and len(mobile) >= 10:
        payload["mobileNumber"] = mobile[-10:]  # Last 10 digits

    payload_json = json.dumps(payload)
    base64_payload = base64.b64encode(payload_json.encode('utf-8')).decode('utf-8')

    endpoint = "/pg/v1/pay"
    x_verify = generate_checksum(base64_payload, endpoint, salt_key=salt_key, salt_index=salt_index)

    logger.info(f"PhonePe V1 Request - Transaction: {merchant_transaction_id}, "
                f"Amount: {amount_paise} paise, URL: {base_url}{endpoint}")

    headers = {'Content-Type': 'application/json', 'X-VERIFY': x_verify}
    response = requests.post(f"{base_url}{endpoint}", json={'request': base64_payload}, headers=headers, timeout=30)
    resp_data = response.json()
    logger.info(f"PhonePe V1 response: {resp_data}")
    return resp_data


def check_v2_status(*, base_url: str, merchant_order_id: str, oauth_token: str) -> dict:
    'Call PhonePe V2 status-check API. Returns the parsed JSON response.'
    endpoint = f"/checkout/v2/order/{merchant_order_id}/status"
    url = f"{base_url}{endpoint}"
    headers = {'Content-Type': 'application/json', 'Authorization': f'O-Bearer {oauth_token}'}
    response = requests.get(url, headers=headers, timeout=30)
    resp_data = response.json()
    logger.info(f"PhonePe V2 status check response for {merchant_order_id}: {resp_data}")
    return resp_data


def check_v1_status(*, base_url: str, merchant_id: str, merchant_transaction_id: str,
                     salt_key: str, salt_index: str) -> dict:
    'Call PhonePe V1 status-check API. Returns the parsed JSON response.'
    endpoint = f"/pg/v1/status/{merchant_id}/{merchant_transaction_id}"
    verification_str = endpoint + salt_key
    checksum = hashlib.sha256(verification_str.encode('utf-8')).hexdigest()
    x_verify = f"{checksum}###{salt_index}"

    headers = {'Content-Type': 'application/json', 'X-VERIFY': x_verify, 'X-MERCHANT-ID': merchant_id}
    response = requests.get(f"{base_url}{endpoint}", headers=headers, timeout=30)
    resp_data = response.json()
    logger.info(f"PhonePe V1 status check response for {merchant_transaction_id}: {resp_data}")
    return resp_data


def request_refund(*, base_url: str, refund_id: str, original_order_id: str, amount_paise: int, oauth_token: str):
    'Call PhonePe V2 refund API. Returns the raw requests.Response (caller inspects status_code).'
    payload = {
        'merchantRefundId': refund_id,
        'originalMerchantOrderId': original_order_id,
        'amount': amount_paise,
    }
    headers = {'Content-Type': 'application/json', 'Authorization': f'O-Bearer {oauth_token}'}
    url = f"{base_url}/payments/v2/refund"
    return requests.post(url, json=payload, headers=headers, timeout=30)
