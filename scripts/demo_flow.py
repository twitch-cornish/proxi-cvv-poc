#!/usr/bin/env python3
"""
Python script to demonstrate the complete CVV flow
"""

import sys
import os
import time
import requests
import json
from datetime import datetime

# Add the app directory to the Python path
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

BASE_URL = "http://localhost:8000"

class Colors:
    RED = '\033[0;31m'
    GREEN = '\033[0;32m'
    YELLOW = '\033[1;33m'
    BLUE = '\033[0;34m'
    NC = '\033[0m'  # No Color

def print_step(step_num, description):
    """Print a formatted step"""
    print(f"\n{Colors.BLUE}Step {step_num}: {description}{Colors.NC}")

def print_success(message):
    """Print success message"""
    print(f"{Colors.GREEN}✅ {message}{Colors.NC}")

def print_error(message):
    """Print error message"""
    print(f"{Colors.RED}❌ {message}{Colors.NC}")

def print_warning(message):
    """Print warning message"""
    print(f"{Colors.YELLOW}⚠️  {message}{Colors.NC}")

def make_request(method, url, headers=None, json_data=None):
    """Make HTTP request with error handling"""
    try:
        response = requests.request(method, url, headers=headers, json=json_data, timeout=10)
        return response
    except requests.exceptions.RequestException as e:
        print_error(f"Request failed: {e}")
        return None

def demo_flow():
    """Run the complete demo flow"""
    print("🎬 Proxi CVV PoC Demo Flow")
    print("=" * 50)
    
    # Step 1: Login
    print_step(1, "Login and get JWT token")
    login_response = make_request("POST", f"{BASE_URL}/auth/login", 
                                 headers={"Content-Type": "application/json"},
                                 json_data={"email": "demo@proxi.test", "password": "demo"})
    
    if not login_response or login_response.status_code != 200:
        print_error("Login failed")
        return False
    
    token = login_response.json()["access_token"]
    print_success("Login successful")
    print(f"Token: {token[:20]}...")
    
    # Step 2: Get cards
    print_step(2, "Get user's cards")
    cards_response = make_request("GET", f"{BASE_URL}/cards",
                                 headers={"Authorization": f"Bearer {token}"})
    
    if not cards_response or cards_response.status_code != 200:
        print_error("Failed to get cards")
        return False
    
    cards = cards_response.json()
    print_success("Cards retrieved:")
    print(json.dumps(cards, indent=2))
    
    if not cards:
        print_error("No cards found")
        return False
    
    card_id = cards[0]["id"]
    token_pan = cards[0]["token_pan"]
    
    # Step 3: Request CVV
    print_step(3, f"Request CVV for card {card_id}")
    cvv_response = make_request("POST", f"{BASE_URL}/cvv/request",
                               headers={"Authorization": f"Bearer {token}",
                                       "Content-Type": "application/json"},
                               json_data={"card_id": card_id, "pin": "1234"})
    
    if not cvv_response or cvv_response.status_code != 200:
        print_error("Failed to request CVV")
        return False
    
    cvv_data = cvv_response.json()
    cvv = cvv_data["cvv"]
    expires_at = cvv_data["expires_at"]
    print_success("CVV generated:")
    print(json.dumps(cvv_data, indent=2))
    
    # Step 4: Test detokenize (should be approved)
    print_step(4, "Test detokenize (should be approved)")
    detokenize_response = make_request("POST", f"{BASE_URL}/detokenize",
                                      headers={"Content-Type": "application/json"},
                                      json_data={
                                          "token_pan": token_pan,
                                          "expiry_mm_yy": "12/29",
                                          "cvv": cvv,
                                          "merchant_id": "M-TEST-1",
                                          "amount_cents": 1234
                                      })
    
    if not detokenize_response or detokenize_response.status_code != 200:
        print_error("Detokenize request failed")
        return False
    
    detokenize_data = detokenize_response.json()
    print_success("Detokenize result:")
    print(json.dumps(detokenize_data, indent=2))
    
    approved = detokenize_data["approved"]
    if approved:
        print_success("🎉 Transaction APPROVED!")
    else:
        print_error(f"❌ Transaction DECLINED: {detokenize_data.get('reason')}")
    
    # Step 5: Test replay protection
    print_step(5, "Test replay protection (should be declined)")
    replay_response = make_request("POST", f"{BASE_URL}/detokenize",
                                  headers={"Content-Type": "application/json"},
                                  json_data={
                                      "token_pan": token_pan,
                                      "expiry_mm_yy": "12/29",
                                      "cvv": cvv,
                                      "merchant_id": "M-TEST-2",
                                      "amount_cents": 5678
                                  })
    
    if not replay_response or replay_response.status_code != 200:
        print_error("Replay test request failed")
        return False
    
    replay_data = replay_response.json()
    print_success("Replay test result:")
    print(json.dumps(replay_data, indent=2))
    
    replay_approved = replay_data["approved"]
    if not replay_approved:
        print_success("✅ Replay protection working!")
    else:
        print_error("❌ Replay protection failed!")
    
    # Step 6: Wait for CVV expiry
    print_step(6, "Wait for CVV expiry and test again")
    print_warning("⏰ Waiting 65 seconds for CVV to expire...")
    time.sleep(65)
    
    expired_response = make_request("POST", f"{BASE_URL}/detokenize",
                                   headers={"Content-Type": "application/json"},
                                   json_data={
                                       "token_pan": token_pan,
                                       "expiry_mm_yy": "12/29",
                                       "cvv": cvv,
                                       "merchant_id": "M-TEST-3",
                                       "amount_cents": 9999
                                   })
    
    if not expired_response or expired_response.status_code != 200:
        print_error("Expired CVV test request failed")
        return False
    
    expired_data = expired_response.json()
    print_success("Expired CVV test result:")
    print(json.dumps(expired_data, indent=2))
    
    expired_approved = expired_data["approved"]
    if not expired_approved:
        print_success("✅ CVV expiry working correctly!")
    else:
        print_error("❌ CVV expiry protection failed!")
    
    # Step 7: Check metrics
    print_step(7, "Check metrics")
    metrics_response = make_request("GET", f"{BASE_URL}/metrics")
    
    if not metrics_response or metrics_response.status_code != 200:
        print_error("Failed to get metrics")
        return False
    
    metrics_data = metrics_response.json()
    print_success("Metrics:")
    print(json.dumps(metrics_data, indent=2))
    
    # Summary
    print(f"\n{Colors.GREEN}🎉 Demo flow completed!{Colors.NC}")
    print("\n📊 Summary:")
    print(f"  - Login: ✅")
    print(f"  - CVV Generation: ✅")
    print(f"  - Detokenize (valid): {'✅' if approved else '❌'}")
    print(f"  - Replay Protection: {'✅' if not replay_approved else '❌'}")
    print(f"  - CVV Expiry: {'✅' if not expired_approved else '❌'}")
    print(f"\n🔗 Try the interactive API docs at: {BASE_URL}/docs")
    
    return True

if __name__ == "__main__":
    try:
        demo_flow()
    except KeyboardInterrupt:
        print(f"\n{Colors.YELLOW}Demo interrupted by user{Colors.NC}")
    except Exception as e:
        print_error(f"Demo failed with error: {e}")
        sys.exit(1)

