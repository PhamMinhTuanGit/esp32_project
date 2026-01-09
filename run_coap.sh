#!/bin/bash
#
# Script chạy CoAP peer (server hoặc client)
# Usage: ./run_coap.sh [server|client] [options]
#

set -e

MODE=${1:-server}
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}=======================================${NC}"
echo -e "${BLUE}    CoAP Peer for ESP32 Benchmark${NC}"
echo -e "${BLUE}=======================================${NC}"
echo ""

# Check if in scripts directory
if [ ! -f "scripts/coap_peer.py" ]; then
    echo -e "${RED}✗ Error: coap_peer.py not found${NC}"
    echo "Please run from scripts directory:"
    echo "  cd scripts && ./run_coap.sh"
    exit 1
fi

# Activate venv if exists
if [ -d "venv" ]; then
    echo -e "${YELLOW}→ Activating virtual environment...${NC}"
    source venv/bin/activate
    echo -e "${GREEN}✓ Virtual environment activated${NC}"
    echo ""
elif [ -d "../venv" ]; then
    source ../venv/bin/activate
fi

# Check dependencies
if ! python3 -c "import aiocoap" 2>/dev/null; then
    echo -e "${RED}✗ aiocoap not installed!${NC}"
    echo ""
    echo "Install with:"
    echo "  pip install aiocoap"
    exit 1
fi

# Run based on mode
if [ "$MODE" = "server" ]; then
    # Server mode - receive from ESP32
    OUTPUT_FILE="results_coap_server_${TIMESTAMP}.csv"
    PORT=${2:-5683}
    RESOURCE=${3:-benchmark}
    
    echo -e "${GREEN}Mode: SERVER (Receive from ESP32)${NC}"
    echo "Port:     $PORT"
    echo "Resource: /$RESOURCE"
    echo "Output:   $OUTPUT_FILE"
    echo ""
    echo -e "${YELLOW}Press Ctrl+C to stop${NC}"
    echo ""
    
    python3 scripts/coap_peer.py \
        --mode server \
        --server-port $PORT \
        --resource-path $RESOURCE \
        --output "$OUTPUT_FILE"

elif [ "$MODE" = "client" ]; then
    # Client mode - send to ESP32
    OUTPUT_FILE="results_coap_client_${TIMESTAMP}.csv"
    TARGET_IP=${2:-192.168.137.198}
    PORT=${3:-5683}
    RESOURCE=${4:-benchmark}
    DURATION=${5:-60}
    MSG_TYPE=${6:-non}
    
    TARGET_URI="coap://${TARGET_IP}:${PORT}/${RESOURCE}"
    MSG_TYPE_UPPER=$(echo "$MSG_TYPE" | tr '[:lower:]' '[:upper:]')
    
    echo -e "${GREEN}Mode: CLIENT (Send to ESP32)${NC}"
    echo "Target:   $TARGET_URI"
    echo "Type:     $MSG_TYPE_UPPER"
    echo "Duration: ${DURATION}s"
    echo "Output:   $OUTPUT_FILE"
    echo ""
    echo -e "${YELLOW}Starting in 3 seconds...${NC}"
    sleep 3
    echo ""
    
    python3 scripts/coap_peer.py \
        --mode client \
        --client-uri "$TARGET_URI" \
        --msg-type $MSG_TYPE \
        --duration $DURATION \
        --frequency 10 \
        --payload-size 64 \
        --output "$OUTPUT_FILE" \
        --payload-size 64

else
    echo -e "${RED}✗ Unknown mode: $MODE${NC}"
    echo ""
    echo "Usage:"
    echo "  ./run_coap.sh server [port] [resource]"
    echo "  ./run_coap.sh client [esp_ip] [port] [resource] [duration] [msg_type]"
    echo ""
    echo "Examples:"
    echo "  ./run_coap.sh server"
    echo "  ./run_coap.sh server 5683 benchmark"
    echo "  ./run_coap.sh client 192.168.137.100"
    echo "  ./run_coap.sh client 192.168.137.100 5683 benchmark 60 non"
    exit 1
fi

echo ""
echo -e "${GREEN}✓ Done!${NC}"