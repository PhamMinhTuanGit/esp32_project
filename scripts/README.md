# PC02 Peer Scripts - ESP32 Protocol Benchmarking

This directory contains Python scripts for running peer applications on PC02 that communicate with the ESP32 device for protocol benchmarking.

## Overview

The scripts in this directory enable:
- **MQTT peer** (subscriber/publisher) for testing MQTT protocol
- **CoAP peer** (server/client) for testing CoAP protocol
- **Results analysis** with metrics calculation and visualization
- **Automated test runner** for running multiple test scenarios

## Files

| File | Description |
|------|-------------|
| `mqtt_peer.py` | MQTT client for subscribing/publishing messages |
| `coap_peer.py` | CoAP server/client for handling messages |
| `analyze_results.py` | Analyze collected data and generate reports |
| `test_runner.py` | Automate running multiple test scenarios |
| `requirements.txt` | Python package dependencies |
| `README.md` | This file |

## Installation

### Prerequisites

- Python 3.8 or higher
- pip (Python package manager)

### Install Dependencies

```bash
# Navigate to scripts directory
cd /Users/phamminhtuan/Desktop/esp/scripts

# Create virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate  # On macOS/Linux
# venv\Scripts\activate   # On Windows

# Install required packages
pip install -r requirements.txt
```

## Usage

### 1. MQTT Peer (`mqtt_peer.py`)

#### Subscriber Mode (Receive from ESP32)

```bash
python3 mqtt_peer.py \
    --broker localhost \
    --port 1883 \
    --role subscriber \
    --topic esp32/test \
    --qos 1 \
    --output results/pc02_mqtt_subscriber.csv
```

#### Publisher Mode (Send to ESP32)

```bash
python3 mqtt_peer.py \
    --broker localhost \
    --port 1883 \
    --role publisher \
    --topic esp32/test \
    --qos 1 \
    --payload-size 256 \
    --frequency 10 \
    --duration 60 \
    --output results/pc02_mqtt_publisher.csv
```

#### Options

| Option | Description | Default |
|--------|-------------|---------|
| `--broker` | MQTT broker address | `localhost` |
| `--port` | MQTT broker port | `1883` |
| `--role` | Role: `subscriber` or `publisher` | Required |
| `--topic` | MQTT topic | `esp32/test` |
| `--qos` | QoS level: 0, 1, or 2 | `0` |
| `--payload-size` | Payload size in bytes (publisher only) | `256` |
| `--frequency` | Publishing frequency in Hz (publisher only) | `10` |
| `--duration` | Test duration in seconds (publisher only) | `60` |
| `--output` | Output CSV file path | Auto-generated |

### 2. CoAP Peer (`coap_peer.py`)

#### Server Mode (Receive from ESP32)

```bash
python3 coap_peer.py \
    --mode server \
    --port 5683 \
    --resource test \
    --output results/pc02_coap_server.csv
```

#### Client Mode NON (Send to ESP32, non-confirmable)

```bash
python3 coap_peer.py \
    --mode client \
    --server coap://192.168.137.100:5683 \
    --resource test \
    --type NON \
    --payload-size 256 \
    --frequency 10 \
    --duration 60 \
    --output results/pc02_coap_client_non.csv
```

#### Client Mode CON (Send to ESP32, confirmable)

```bash
python3 coap_peer.py \
    --mode client \
    --server coap://192.168.137.100:5683 \
    --resource test \
    --type CON \
    --payload-size 256 \
    --frequency 10 \
    --duration 60 \
    --output results/pc02_coap_client_con.csv
```

#### Options

| Option | Description | Default |
|--------|-------------|---------|
| `--mode` | Mode: `server` or `client` | Required |
| `--port` | CoAP server port | `5683` |
| `--resource` | CoAP resource path | `test` |
| `--server` | CoAP server URI (client only) | Required for client |
| `--type` | Message type: `NON` or `CON` (client only) | `NON` |
| `--payload-size` | Payload size in bytes (client only) | `256` |
| `--frequency` | Sending frequency in Hz (client only) | `10` |
| `--duration` | Test duration in seconds (client only) | `60` |
| `--output` | Output CSV file path | Auto-generated |

### 3. Results Analyzer (`analyze_results.py`)

Analyze collected data and generate metrics report.

```bash
# Analyze single log file
python3 analyze_results.py \
    --pc02-log results/pc02_mqtt_subscriber.csv \
    --output results/analysis_mqtt.json \
    --visualize results/plots

# Analyze both ESP32 and PC02 logs
python3 analyze_results.py \
    --esp32-log results/esp32_log.csv \
    --pc02-log results/pc02_log.csv \
    --output results/analysis_report.json \
    --visualize results/plots
```

#### Options

| Option | Description |
|--------|-------------|
| `--esp32-log` | Path to ESP32 log CSV file |
| `--pc02-log` | Path to PC02 log CSV file |
| `--output` | Output JSON report file path (required) |
| `--visualize` | Directory to save visualization plots |
| `--quiet` | Suppress console output |

#### Output

The analyzer generates:
- **JSON report** with calculated metrics:
  - Packet loss (total sent, received, lost, percentage)
  - Latency statistics (mean, median, min, max, std, percentiles)
  - Jitter statistics (mean, median, min, max, std)
- **Visualizations** (if `--visualize` specified):
  - Latency distribution histogram
  - Latency over time plot
  - Jitter over time plot
  - Latency box plot

### 4. Test Runner (`test_runner.py`)

Automate running multiple test scenarios.

#### Create Default Configuration

```bash
python3 test_runner.py --create-config
```

This creates `test_config.json`:

```json
{
  "esp32_ip": "192.168.137.100",
  "mqtt_topic": "esp32/test",
  "coap_resource": "test",
  "test_configs": {
    "small_low": {
      "payload_size": 128,
      "frequency": 5,
      "duration": 60,
      "cooldown": 30
    },
    "medium_medium": {
      "payload_size": 256,
      "frequency": 10,
      "duration": 120,
      "cooldown": 30
    }
  }
}
```

#### List Available Tests

```bash
python3 test_runner.py --list-tests
```

#### Run All Tests

```bash
python3 test_runner.py \
    --config test_config.json \
    --output-dir results/batch_2026_01_02
```

#### Run Specific Tests

```bash
python3 test_runner.py \
    --config test_config.json \
    --output-dir results/mqtt_tests \
    --tests MQTT-01,MQTT-03,MQTT-05
```

#### Specify ESP32 Port

```bash
python3 test_runner.py \
    --config test_config.json \
    --output-dir results/batch1 \
    --esp32-port /dev/tty.SLAB_USBtoUART
```

## Test Scenarios

The test runner supports these predefined scenarios:

### MQTT Tests

| Test ID | Broker | QoS | Direction | Description |
|---------|--------|-----|-----------|-------------|
| MQTT-01 | HiveMQ | 0 | ESP32→PC02 | ESP32 publishes, PC02 subscribes |
| MQTT-02 | HiveMQ | 0 | PC02→ESP32 | PC02 publishes, ESP32 subscribes |
| MQTT-03 | HiveMQ | 1 | ESP32→PC02 | ESP32 publishes with ACK |
| MQTT-04 | HiveMQ | 1 | PC02→ESP32 | PC02 publishes with ACK |
| MQTT-05 | HiveMQ | 2 | ESP32→PC02 | ESP32 publishes exactly once |
| MQTT-06 | HiveMQ | 2 | PC02→ESP32 | PC02 publishes exactly once |
| MQTT-07 | Mosquitto | 0 | ESP32→PC02 | Local broker, no ACK |
| MQTT-08 | Mosquitto | 0 | PC02→ESP32 | Local broker, no ACK |
| MQTT-09 | Mosquitto | 1 | ESP32→PC02 | Local broker with ACK |
| MQTT-10 | Mosquitto | 1 | PC02→ESP32 | Local broker with ACK |
| MQTT-11 | Mosquitto | 2 | ESP32→PC02 | Local broker exactly once |
| MQTT-12 | Mosquitto | 2 | PC02→ESP32 | Local broker exactly once |

### CoAP Tests

| Test ID | Type | Direction | Description |
|---------|------|-----------|-------------|
| COAP-01 | NON | ESP32→PC02 | ESP32 sends, no ACK required |
| COAP-02 | NON | PC02→ESP32 | PC02 requests, no ACK |
| COAP-03 | CON | ESP32→PC02 | ESP32 sends, requires ACK |
| COAP-04 | CON | PC02→ESP32 | PC02 requests with ACK |

## Workflow Example

### Complete Test Sequence

1. **Setup Mosquitto broker** (Terminal 1):
   ```bash
   mosquitto -c /etc/mosquitto/mosquitto.conf -v
   ```

2. **Run MQTT subscriber** (Terminal 2):
   ```bash
   python3 mqtt_peer.py --role subscriber --topic esp32/test --qos 1
   ```

3. **Flash and monitor ESP32** (Terminal 3):
   ```bash
   cd /Users/phamminhtuan/Desktop/esp
   idf.py -p /dev/tty.SLAB_USBtoUART flash monitor
   ```

4. **In ESP32 monitor, run test**:
   ```
   test mqtt --broker mosquitto --qos 1 --direction pub --payload 256 --freq 10 --duration 60
   ```

5. **After test completes, analyze results**:
   ```bash
   python3 analyze_results.py \
       --pc02-log results/pc02_mqtt_subscriber_*.csv \
       --output results/analysis.json \
       --visualize results/plots
   ```

## Output Files

### CSV Log Format

All peer applications output CSV files with this structure:

```csv
timestamp,seq,protocol,mode,direction,payload_size,frequency,latency_us,ts_send,status
1704150000123456,1,mqtt,qos1,esp2pc,256,10,1234,1704150000122222,received
1704150000223456,2,mqtt,qos1,esp2pc,256,10,1189,1704150000222267,received
```

### JSON Report Format

The analyzer outputs JSON reports:

```json
{
  "timestamp": "2026-01-02T10:30:00",
  "metrics": {
    "packet_loss": {
      "total_sent": 600,
      "total_received": 598,
      "lost": 2,
      "loss_percentage": 0.33
    },
    "latency": {
      "mean_us": 1234.56,
      "median_us": 1200.00,
      "min_us": 800.00,
      "max_us": 5000.00,
      "std_us": 234.56,
      "p95_us": 2000.00,
      "p99_us": 3500.00
    },
    "jitter": {
      "mean_us": 123.45,
      "median_us": 100.00
    }
  }
}
```

## Troubleshooting

### Import Errors

```bash
# If you get "ModuleNotFoundError"
pip install -r requirements.txt

# Or install specific package
pip install paho-mqtt aiocoap pandas numpy matplotlib pyserial
```

### Connection Refused (MQTT)

```bash
# Check if Mosquitto is running
netstat -an | grep 1883

# Check Mosquitto logs
tail -f /var/log/mosquitto/mosquitto.log

# Test connection
mosquitto_pub -h localhost -t test -m "hello"
```

### CoAP Server Not Responding

```bash
# Check if port 5683 is available
sudo lsof -i :5683

# Test with coap-client
coap-client -m get coap://localhost:5683/test
```

### Serial Port Access Denied

```bash
# macOS/Linux: Add user to dialout group
sudo usermod -aG dialout $USER

# macOS: Grant permission
sudo dtruss -f /dev/tty.SLAB_USBtoUART
```

## Tips

1. **Virtual Environment**: Always use a virtual environment to avoid package conflicts
2. **Log Files**: Keep organized with descriptive filenames including timestamps
3. **Data Backup**: Backup CSV files after each test session
4. **Cool-down**: Wait 30-60s between tests to let ESP32 stabilize
5. **Monitoring**: Keep terminal windows open to monitor peer applications

## License

Part of ESP32 Protocol Benchmarking System.

## Author

Phạm Minh Tuấn - January 2026
