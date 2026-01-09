#!/bin/bash
#
# Script phân tích kết quả benchmark ESP32 MQTT
# Usage: ./analyze.sh [csv_file]
#

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Default values
CSV_FILE="${1:-results_qos0.csv}"
PLOT_OUTPUT="plot_coap_esp_pub_con_64.png"
GENERATE_PLOT=true

# Banner
echo -e "${BLUE}======================================================================${NC}"
echo -e "${BLUE}           ESP32 MQTT Benchmark Results Analyzer${NC}"
echo -e "${BLUE}======================================================================${NC}"
echo ""

# Check if CSV file exists
if [ ! -f "$CSV_FILE" ]; then
    echo -e "${RED}✗ Error: CSV file not found: $CSV_FILE${NC}"
    echo ""
    echo "Usage: $0 [csv_file]"
    echo "Example: $0 results_qos0.csv"
    exit 1
fi

echo -e "${GREEN}✓ Found CSV file: $CSV_FILE${NC}"
echo ""

# Check if Python script exists
ANALYZE_SCRIPT="scripts/analyze_results.py"
if [ ! -f "$ANALYZE_SCRIPT" ]; then
    echo -e "${RED}✗ Error: Analysis script not found: $ANALYZE_SCRIPT${NC}"
    exit 1
fi

# Check if virtual environment exists and activate
if [ -d "scripts/venv" ]; then
    echo -e "${YELLOW}→ Activating virtual environment...${NC}"
    source scripts/venv/bin/activate
    echo -e "${GREEN}✓ Virtual environment activated${NC}"
    echo ""
elif [ -d "venv" ]; then
    echo -e "${YELLOW}→ Activating virtual environment...${NC}"
    source venv/bin/activate
    echo -e "${GREEN}✓ Virtual environment activated${NC}"
    echo ""
else
    echo -e "${YELLOW}⚠ Warning: No virtual environment found${NC}"
    echo -e "${YELLOW}  Consider creating one: python3 -m venv scripts/venv${NC}"
    echo ""
fi

# Check Python dependencies
echo -e "${YELLOW}→ Checking Python dependencies...${NC}"
if ! python3 -c "import pandas, numpy, matplotlib" 2>/dev/null; then
    echo -e "${RED}✗ Missing dependencies!${NC}"
    echo ""
    echo "Install with:"
    echo "  pip install -r scripts/requirements.txt"
    exit 1
fi
echo -e "${GREEN}✓ All dependencies installed${NC}"
echo ""

# Run analysis
echo -e "${BLUE}======================================================================${NC}"
echo -e "${BLUE}                     Running Analysis${NC}"
echo -e "${BLUE}======================================================================${NC}"
echo ""

if [ "$GENERATE_PLOT" = true ]; then
    python3 "$ANALYZE_SCRIPT" "$CSV_FILE" --plot --output "$PLOT_OUTPUT"
else
    python3 "$ANALYZE_SCRIPT" "$CSV_FILE"
fi

# Check if plot was generated
if [ -f "$PLOT_OUTPUT" ]; then
    echo ""
    echo -e "${GREEN}✓ Plot generated: $PLOT_OUTPUT${NC}"
    
    # Try to open plot on macOS
    if [[ "$OSTYPE" == "darwin"* ]]; then
        echo -e "${YELLOW}→ Opening plot...${NC}"
        open "$PLOT_OUTPUT" 2>/dev/null || true
    fi
fi

echo ""
echo -e "${BLUE}======================================================================${NC}"
echo -e "${GREEN}✓ Analysis completed!${NC}"
echo -e "${BLUE}======================================================================${NC}"
echo ""

# Show file info
echo "Files generated:"
echo "  - CSV data: $CSV_FILE"
if [ -f "$PLOT_OUTPUT" ]; then
    echo "  - Plot: $PLOT_OUTPUT"
fi
echo ""

# Quick summary using basic shell commands
echo -e "${BLUE}Quick Summary (from CSV):${NC}"
echo "---"

# Count lines (packets)
TOTAL_LINES=$(wc -l < "$CSV_FILE")
PACKET_COUNT=$((TOTAL_LINES - 1))  # Subtract header
echo "Total packets recorded: $PACKET_COUNT"

# Check for duplicates
if command -v awk &> /dev/null; then
    DUPLICATES=$(awk -F, 'NR>1 && $8=="True" {count++} END {print count+0}' "$CSV_FILE")
    echo "Duplicate packets: $DUPLICATES"
fi

# File size
FILE_SIZE=$(du -h "$CSV_FILE" | cut -f1)
echo "CSV file size: $FILE_SIZE"

echo ""