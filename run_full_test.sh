#!/bin/bash
#
# Chạy full test với nhiều QoS levels
#

set -e

echo "======================================================================="
echo "           ESP32 MQTT Full Benchmark Suite"
echo "======================================================================="
echo ""

# Check if mosquitto is running (if using local broker)
if command -v mosquitto &> /dev/null; then
    if ! pgrep -x mosquitto > /dev/null; then
        echo "⚠ Warning: Mosquitto not running"
        echo "Start with: brew services start mosquitto"
        echo ""
    fi
fi

# Array of QoS levels to test
QOS_LEVELS=(0 1 2)

echo "This will run 3 separate tests (QoS 0, 1, 2)"
echo "Each test will take ~60 seconds"
echo ""
read -p "Continue? (y/n) " -n 1 -r
echo ""

if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Cancelled"
    exit 0
fi

# Create results directory
mkdir -p results
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

for qos in "${QOS_LEVELS[@]}"; do
    echo ""
    echo "======================================================================="
    echo "Starting QoS $qos Test..."
    echo "======================================================================="
    echo ""
    
    OUTPUT_FILE="results/results_qos${qos}_${TIMESTAMP}.csv"
    
    # Run MQTT peer in background
    python3 scripts/mqtt_peer.py \
        --broker broker.hivemq.com \
        --port 1883 \
        --qos $qos \
        --mode receive-only \
        --output "$OUTPUT_FILE" &
    
    PEER_PID=$!
    
    echo "MQTT Peer started (PID: $PEER_PID)"
    echo ""
    echo "Now flash and run ESP32 with QoS $qos configured"
    echo ""
    echo "Press ENTER when test is complete..."
    read
    
    # Kill peer
    kill $PEER_PID 2>/dev/null || true
    wait $PEER_PID 2>/dev/null || true
    
    echo ""
    echo "✓ QoS $qos test completed"
    echo ""
    
    # Quick analysis
    if [ -f "$OUTPUT_FILE" ]; then
        echo "Analyzing results..."
        python3 scripts/analyze_results.py "$OUTPUT_FILE" --plot --output "results/plot_qos${qos}_${TIMESTAMP}.png"
        echo ""
    fi
    
    sleep 2
done

echo ""
echo "======================================================================="
echo "✓ All tests completed!"
echo "======================================================================="
echo ""
echo "Results saved in: results/"
ls -lh results/*${TIMESTAMP}*
echo ""