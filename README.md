# ESP32 Protocol Benchmarking System

A comprehensive ESP-IDF project for measuring and comparing the performance of MQTT (HiveMQ, Mosquitto) and CoAP protocols on ESP32.

## Features

- **Protocol Support**: MQTT (QoS 0/1/2) and CoAP (NON/CON)
- **Metrics**: Packet Loss, End-to-End Latency, Jitter
- **Configurable Parameters**: Payload size and send frequency
- **Time Synchronization**: NTP-based timestamp sync
- **Data Export**: CSV format for analysis

## Project Structure

```
esp/
├── components/
│   ├── wifi_manager/       # WiFi connection management
│   ├── mqtt_wrapper/       # MQTT client wrapper (HiveMQ/Mosquitto)
│   ├── coap_wrapper/       # CoAP client/server wrapper
│   └── metrics_collector/  # Measurement and metrics collection
├── main/
│   ├── main.c             # Main benchmark application
│   └── Kconfig.projbuild  # Configuration options
└── CMakeLists.txt
```

## Prerequisites

- ESP-IDF v5.0 or later
- ESP32 development board
- PC01: WiFi hotspot (for ESP32 connection)
- PC02: MQTT broker (Mosquitto) and CoAP server

## Configuration

Use `idf.py menuconfig` to configure:

### WiFi Settings
- SSID and Password
- Maximum retry attempts

### MQTT Settings
- HiveMQ broker URI (default: mqtt://broker.hivemq.com:1883)
- Mosquitto broker URI (default: mqtt://192.168.137.1:1883)
- Publish/Subscribe topics

### CoAP Settings
- Server URI (default: coap://192.168.137.1:5683)
- Resource path

### Benchmark Parameters
- Payload size: 64B - 4KB (default: 256B)
- Send frequency: 1-100 Hz (default: 10Hz)
- Test duration: 10-3600 seconds (default: 60s)
- NTP server for time sync

## Building and Flashing

```bash
# Configure the project
idf.py menuconfig

# Build
idf.py build

# Flash to ESP32
idf.py flash

# Monitor output
idf.py monitor
```

## PC02 Setup Requirements

### 1. Mosquitto MQTT Broker

Install and run Mosquitto:

```bash
# Ubuntu/Debian
sudo apt-get install mosquitto mosquitto-clients
sudo systemctl start mosquitto

# Windows
# Download from https://mosquitto.org/download/
```

Configuration (`/etc/mosquitto/mosquitto.conf`):
```
listener 1883
allow_anonymous true
```

### 2. Python Peer Application

See `pc_peer/` directory for Python scripts that act as:
- MQTT publisher/subscriber
- CoAP client/server

```bash
pip install paho-mqtt aiocoap
python3 mqtt_peer.py
python3 coap_peer.py
```

## Test Scenarios

The system automatically runs through:

1. **MQTT QoS 0** - Publish & Subscribe
2. **MQTT QoS 1** - Publish & Subscribe
3. **MQTT QoS 2** - Publish & Subscribe
4. **CoAP NON** - Client & Server
5. **CoAP CON** - Client & Server

Each test runs for the configured duration with specified payload size and frequency.

## Metrics Collected

For each protocol/mode combination:

- **Packet Loss**: Count and percentage of lost packets
- **Latency**: Minimum, Maximum, Average (microseconds)
- **Jitter**: Average variation in latency
- **Sequence numbers**: For packet tracking
- **Timestamps**: TX/RX times for E2E latency

## Output Format

Results are printed to console and exported as CSV:

```csv
Protocol,Sequence,TX_Timestamp_us,RX_Timestamp_us,Payload_Size,Received,Latency_us
MQTT_QOS0,1,1234567890,1234568000,256,1,110
MQTT_QOS1,2,1234570000,1234570150,256,1,150
...
```

## Wireshark Analysis

Capture network traffic on PC01 or PC02:

```bash
# Capture on WiFi interface
sudo tcpdump -i wlan0 -w benchmark.pcap

# Or use Wireshark GUI
# Filters:
# - MQTT: mqtt
# - CoAP: coap
```

## Network Topology

```
[ESP32] <--WiFi--> [PC01 Hotspot] <--Ethernet--> [PC02 Server]
                    192.168.137.1              192.168.137.x
```

### PC01 Hotspot Setup (Windows)

1. Settings → Network & Internet → Mobile hotspot
2. Share Internet connection
3. Configure SSID/Password
4. Note IP address (usually 192.168.137.1)

### PC01 Hotspot Setup (Linux)

```bash
# Using nmcli
nmcli device wifi hotspot ssid ESP32_Hotspot password mypassword

# Or using create_ap
sudo create_ap wlan0 eth0 ESP32_Hotspot mypassword
```

## Troubleshooting

### WiFi Connection Issues
- Verify SSID/Password in menuconfig
- Check signal strength
- Ensure PC01 hotspot is active

### MQTT Connection Failed
- Verify Mosquitto is running: `sudo systemctl status mosquitto`
- Check firewall: `sudo ufw allow 1883`
- Test with: `mosquitto_pub -h localhost -t test -m "hello"`

### CoAP Issues
- Verify CoAP server is running on PC02
- Check port 5683 is open
- Test with: `coap-client -m get coap://localhost/benchmark`

### Time Sync Failed
- Check NTP server accessibility
- Verify internet connection from ESP32
- Try alternative NTP server (time.google.com)

## Advanced Configuration

### Custom Payload Sizes

Test multiple payload sizes sequentially by modifying `main.c`:

```c
uint16_t payload_sizes[] = {64, 128, 256, 512, 1024};
for (int i = 0; i < 5; i++) {
    s_config.payload_size = payload_sizes[i];
    run_mqtt_benchmark(MQTT_QOS_0, MQTT_BROKER_MOSQUITTO);
}
```

### Custom Frequencies

```c
uint8_t frequencies[] = {1, 5, 10, 20, 50};
for (int i = 0; i < 5; i++) {
    s_config.frequency_hz = frequencies[i];
    run_mqtt_benchmark(MQTT_QOS_0, MQTT_BROKER_MOSQUITTO);
}
```

## Performance Expectations

Typical results (may vary):

| Protocol | Latency (avg) | Packet Loss | Jitter |
|----------|---------------|-------------|--------|
| MQTT QoS0 | 5-15 ms | 0-1% | 2-5 ms |
| MQTT QoS1 | 10-25 ms | 0% | 3-8 ms |
| MQTT QoS2 | 20-40 ms | 0% | 5-12 ms |
| CoAP NON | 3-10 ms | 0-2% | 1-4 ms |
| CoAP CON | 8-20 ms | 0% | 2-6 ms |

## License

MIT License

## Further Development

1. **Storage**: Add SPIFFS/SD card support for persistent CSV storage
2. **Web Interface**: Add HTTP server for real-time monitoring
3. **Auto-test**: Implement full matrix testing automation
4. **Analysis**: Add Python scripts for pcap analysis with pyshark
5. **Bidirectional**: Implement simultaneous publish/subscribe tests
