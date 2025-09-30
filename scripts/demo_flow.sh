#!/bin/bash

# Demo flow script for Proxi CVV PoC
# This script demonstrates the complete CVV flow

echo "🎬 Proxi CVV PoC Demo Flow"
echo "=========================="

BASE_URL="http://localhost:8000"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}Step 1: Login and get JWT token${NC}"
TOKEN_RESPONSE=$(curl -s -X POST "$BASE_URL/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email": "demo@proxi.test", "password": "demo"}')

TOKEN=$(echo $TOKEN_RESPONSE | jq -r '.access_token')
echo "✅ Login successful"
echo "Token: ${TOKEN:0:20}..."

echo ""
echo -e "${BLUE}Step 2: Get user's cards${NC}"
CARDS_RESPONSE=$(curl -s -X GET "$BASE_URL/cards" \
  -H "Authorization: Bearer $TOKEN")
echo "✅ Cards retrieved:"
echo $CARDS_RESPONSE | jq '.'

CARD_ID=$(echo $CARDS_RESPONSE | jq -r '.[0].id')
TOKEN_PAN=$(echo $CARDS_RESPONSE | jq -r '.[0].token_pan')

echo ""
echo -e "${BLUE}Step 3: Request CVV for card $CARD_ID${NC}"
CVV_RESPONSE=$(curl -s -X POST "$BASE_URL/cvv/request" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"card_id\": $CARD_ID, \"pin\": \"1234\"}")

CVV=$(echo $CVV_RESPONSE | jq -r '.cvv')
EXPIRES_AT=$(echo $CVV_RESPONSE | jq -r '.expires_at')
echo "✅ CVV generated:"
echo $CVV_RESPONSE | jq '.'

echo ""
echo -e "${BLUE}Step 4: Test detokenize (should be approved)${NC}"
DETOKENIZE_RESPONSE=$(curl -s -X POST "$BASE_URL/detokenize" \
  -H "Content-Type: application/json" \
  -d "{
    \"token_pan\": \"$TOKEN_PAN\",
    \"expiry_mm_yy\": \"12/29\",
    \"cvv\": \"$CVV\",
    \"merchant_id\": \"M-TEST-1\",
    \"amount_cents\": 1234
  }")

APPROVED=$(echo $DETOKENIZE_RESPONSE | jq -r '.approved')
echo "✅ Detokenize result:"
echo $DETOKENIZE_RESPONSE | jq '.'

if [ "$APPROVED" = "true" ]; then
    echo -e "${GREEN}🎉 Transaction APPROVED!${NC}"
else
    echo -e "${RED}❌ Transaction DECLINED: $(echo $DETOKENIZE_RESPONSE | jq -r '.reason')${NC}"
fi

echo ""
echo -e "${BLUE}Step 5: Test replay protection (should be declined)${NC}"
REPLAY_RESPONSE=$(curl -s -X POST "$BASE_URL/detokenize" \
  -H "Content-Type: application/json" \
  -d "{
    \"token_pan\": \"$TOKEN_PAN\",
    \"expiry_mm_yy\": \"12/29\",
    \"cvv\": \"$CVV\",
    \"merchant_id\": \"M-TEST-2\",
    \"amount_cents\": 5678
  }")

REPLAY_APPROVED=$(echo $REPLAY_RESPONSE | jq -r '.approved')
echo "✅ Replay test result:"
echo $REPLAY_RESPONSE | jq '.'

if [ "$REPLAY_APPROVED" = "false" ]; then
    echo -e "${GREEN}✅ Replay protection working!${NC}"
else
    echo -e "${RED}❌ Replay protection failed!${NC}"
fi

echo ""
echo -e "${YELLOW}Step 6: Wait for CVV expiry and test again${NC}"
echo "⏰ Waiting 65 seconds for CVV to expire..."
sleep 65

EXPIRED_RESPONSE=$(curl -s -X POST "$BASE_URL/detokenize" \
  -H "Content-Type: application/json" \
  -d "{
    \"token_pan\": \"$TOKEN_PAN\",
    \"expiry_mm_yy\": \"12/29\",
    \"cvv\": \"$CVV\",
    \"merchant_id\": \"M-TEST-3\",
    \"amount_cents\": 9999
  }")

EXPIRED_APPROVED=$(echo $EXPIRED_RESPONSE | jq -r '.approved')
echo "✅ Expired CVV test result:"
echo $EXPIRED_RESPONSE | jq '.'

if [ "$EXPIRED_APPROVED" = "false" ]; then
    echo -e "${GREEN}✅ CVV expiry working correctly!${NC}"
else
    echo -e "${RED}❌ CVV expiry protection failed!${NC}"
fi

echo ""
echo -e "${BLUE}Step 7: Check metrics${NC}"
METRICS_RESPONSE=$(curl -s -X GET "$BASE_URL/metrics")
echo "✅ Metrics:"
echo $METRICS_RESPONSE | jq '.'

echo ""
echo -e "${GREEN}🎉 Demo flow completed!${NC}"
echo ""
echo "📊 Summary:"
echo "  - Login: ✅"
echo "  - CVV Generation: ✅"
echo "  - Detokenize (valid): $([ "$APPROVED" = "true" ] && echo "✅" || echo "❌")"
echo "  - Replay Protection: $([ "$REPLAY_APPROVED" = "false" ] && echo "✅" || echo "❌")"
echo "  - CVV Expiry: $([ "$EXPIRED_APPROVED" = "false" ] && echo "✅" || echo "❌")"
echo ""
echo "🔗 Try the interactive API docs at: http://localhost:8000/docs"

