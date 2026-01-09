# Tài Liệu Hệ Thống Đo Lường Hiệu Năng Giao Thức IoT trên ESP32

## Giới Thiệu

Tài liệu này mô tả chi tiết về hệ thống benchmarking được thiết kế để so sánh hiệu năng của các giao thức IoT phổ biến (MQTT và CoAP) chạy trên nền tảng ESP32. Hệ thống cho phép đo lường các chỉ số quan trọng trong networking như Packet Loss, Latency, và Jitter với khả năng cấu hình linh hoạt.

---

## Mục Đích và Phạm Vi

### Mục Đích
- So sánh hiệu năng giữa MQTT và CoAP trong điều kiện mạng thực tế
- Đánh giá impact của các QoS modes và message types
- Phân tích ảnh hưởng của payload size và sending frequency
- Thu thập dữ liệu thực nghiệm để hỗ trợ quyết định chọn giao thức cho IoT applications

### Phạm Vi
1. **Giao thức MQTT**:
   - HiveMQ Public Broker (cloud-based)
   - Mosquitto Local Broker (LAN-based)
   - QoS 0, 1, 2
   - Cả publish và subscribe modes

2. **Giao thức CoAP**:
   - NON (Non-confirmable messages)
   - CON (Confirmable messages)
   - Client và Server roles

3. **Metrics được đo**:
   - Packet Loss (%)
   - End-to-End Latency (microseconds)
   - Jitter (microseconds)

---

## Kiến Trúc Hệ Thống

### Sơ Đồ Tổng Quan

```
                    Internet
                       │
                       │ (Optional for HiveMQ)
                       │
    ┌──────────────────┼──────────────────┐
    │              PC01 (Hotspot)         │
    │  ┌────────────────────────────┐     │
    │  │  WiFi Access Point         │     │
    │  │  IP: 192.168.137.1        │     │
    │  └──────┬────────────────┬────┘     │
    │         │                │          │
    │  ┌──────▼──────┐  ┌──────▼──────┐  │
    │  │  Wireshark  │  │   Routing   │  │
    │  │  (Capture)  │  │   (NAT)     │  │
    │  └─────────────┘  └─────────────┘  │
    └─────────────────────────────────────┘
              │                │
              │ WiFi           │ WiFi
              │ 192.168.137.x  │ 192.168.137.y
    ┌─────────▼──────┐   ┌────▼──────────┐
    │     ESP32      │   │     PC02       │
    │   (Client)     │◄──┤   (Peer)       │
    │                │──►│                │
    │ MQTT/CoAP      │   │ MQTT/CoAP      │
    │ Client         │   │ Server/Broker  │
    └────────────────┘   └────────────────┘
```

### Vai Trò Từng Thành Phần

#### ESP32 Device
- **Hardware**: ESP32-WROOM-32 hoặc tương đương
- **Firmware**: ESP-IDF v5.x
- **Chức năng**:
  - Connect vào WiFi hotspot của PC01
  - Chạy MQTT client hoặc CoAP client/server
  - Embed timestamp vào messages
  - Track sequence numbers
  - Log metrics ra UART và/hoặc storage

#### PC01 (Hotspot + Capture Station)
- **OS**: Windows/Linux/macOS
- **Software**: 
  - WiFi hotspot utility
  - Wireshark
- **Chức năng**:
  - Tạo WiFi hotspot (SSID, Password, DHCP)
  - Capture tất cả packets giữa ESP32 và PC02
  - (Optional) Routing đến Internet cho HiveMQ access

#### PC02 (Peer Application)
- **OS**: Windows/Linux/macOS
- **Software**:
  - Python 3.8+
  - Mosquitto broker (cho MQTT)
  - Python scripts (MQTT client, CoAP server)
- **Chức năng**:
  - Chạy MQTT broker/client
  - Chạy CoAP server/client
  - Echo messages với timestamp
  - Log received packets

---

## Chi Tiết Giao Thức và Test Scenarios

### MQTT Testing

#### Broker Configurations

**1. HiveMQ Public Broker**
- URI: `mqtt://broker.hivemq.com:1883`
- Ưu điểm: Public, không cần setup
- Nhược điểm: Latency cao hơn (qua Internet), traffic overhead

**2. Mosquitto Local Broker**
- URI: `mqtt://192.168.137.1:1883` (PC02)
- Ưu điểm: Low latency (LAN), full control
- Nhược điểm: Cần setup và maintain

#### QoS Levels Comparison

| QoS | Name | Delivery | Overhead | Use Case |
|-----|------|----------|----------|----------|
| 0 | At most once | No guarantee | Lowest | Sensor data (OK to lose) |
| 1 | At least once | Guaranteed | Medium | Important events |
| 2 | Exactly once | Exactly once | Highest | Critical commands |

#### Test Matrix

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

### CoAP Testing

#### Message Types

| Type | Name | Confirmable | Use Case |
|------|------|-------------|----------|
| NON | Non-confirmable | No | Frequent updates (sensor readings) |
| CON | Confirmable | Yes | Important state changes |

#### Test Matrix

| Test ID | Type | Direction | Method | Description |
|---------|------|-----------|--------|-------------|
| COAP-01 | NON | ESP32→PC02 | POST | ESP32 sends data, no ACK required |
| COAP-02 | NON | PC02→ESP32 | GET | PC02 requests data from ESP32 |
| COAP-03 | CON | ESP32→PC02 | POST | ESP32 sends data, requires ACK |
| COAP-04 | CON | PC02→ESP32 | GET | PC02 requests data with ACK |

---

## Metrics và Phương Pháp Đo

### 1. Packet Loss

**Định nghĩa**: Tỷ lệ phần trăm packets bị mất trong quá trình truyền.

**Công thức**:
```
Packet Loss (%) = (Packets_Sent - Packets_Received) / Packets_Sent × 100
```

**Phương pháp đo**:
1. Sender embed sequence number (1, 2, 3, ...) vào mỗi message
2. Receiver ghi nhận sequence numbers nhận được
3. So sánh gaps trong sequence để xác định lost packets

**Ví dụ**:
```
Sent: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10 (10 packets)
Received: 1, 2, 4, 5, 7, 8, 9, 10 (8 packets - missing 3, 6)
Packet Loss = (10 - 8) / 10 × 100 = 20%
```

### 2. End-to-End Latency

**Định nghĩa**: Thời gian từ khi message được gửi đến khi được nhận hoàn toàn.

**Công thức**:
```
Latency (μs) = T_receive - T_send
```

**Yêu cầu**:
- Time synchronization giữa ESP32 và PC02 (sử dụng NTP)
- High-resolution timestamps (microsecond precision)

**Phương pháp đo**:
1. ESP32 và PC02 đồng bộ clock qua NTP server
2. Sender embed `T_send` (timestamp khi gửi) vào message payload
3. Receiver ghi `T_receive` (timestamp khi nhận)
4. Calculate: `Latency = T_receive - T_send`

**Lưu ý**:
- Clock skew có thể ảnh hưởng nếu NTP sync không chính xác
- Sử dụng round-trip time (RTT) để verify one-way latency

### 3. Jitter

**Định nghĩa**: Variation (độ biến thiên) của latency giữa các packets.

**Công thức**:
```
Jitter_i (μs) = |Latency_i - Latency_(i-1)|
```

**Statistical measures**:
- Mean Jitter
- Standard Deviation of Jitter
- Maximum Jitter

**Ý nghĩa**:
- Jitter thấp → connection ổn định
- Jitter cao → connection không ổn định, có thể có congestion

**Ví dụ**:
```
Packet 1: Latency = 1000 μs
Packet 2: Latency = 1200 μs → Jitter = |1200 - 1000| = 200 μs
Packet 3: Latency = 1100 μs → Jitter = |1100 - 1200| = 100 μs
Packet 4: Latency = 1300 μs → Jitter = |1300 - 1100| = 200 μs
Mean Jitter = (200 + 100 + 200) / 3 = 166.67 μs
```

---

## Hyperparameters Configuration

### Payload Size (bytes)

Các kích thước test được đề xuất:

| Size | Bytes | Use Case |
|------|-------|----------|
| Tiny | 64 | Minimal sensor data (temperature, humidity) |
| Small | 128 | Single sensor with metadata |
| Medium | 256 | Multiple sensors reading |
| Large | 512 | Complex data structure |
| XLarge | 1024 | Image thumbnail, audio chunk |
| XXLarge | 2048 | Large payload testing |

**Cấu hình trong code**:
```c
#define PAYLOAD_SIZE_OPTIONS {64, 128, 256, 512, 1024, 2048}
int current_payload_size = 256; // Default
```

### Send Frequency (Hz)

Tần số gửi tin mỗi giây:

| Frequency | Hz | Interval (ms) | Use Case |
|-----------|----|--------------| ---------|
| Very Low | 1 | 1000 | Infrequent updates (battery status) |
| Low | 5 | 200 | Regular monitoring |
| Medium | 10 | 100 | Real-time monitoring |
| High | 20 | 50 | High-frequency sensing |
| Very High | 50 | 20 | Critical real-time control |

**Cấu hình trong code**:
```c
#define FREQUENCY_OPTIONS {1, 5, 10, 20, 50}
int current_frequency = 10; // Default 10 Hz
int interval_ms = 1000 / current_frequency; // 100 ms
```

### Test Duration

Mỗi test case chạy trong thời gian nhất định:
- **Minimum**: 60 seconds
- **Recommended**: 120 seconds
- **Long test**: 300 seconds (5 minutes)

**Sample size calculation**:
```
Số packets = Frequency × Duration
Ví dụ: 10 Hz × 120s = 1200 packets per test
```

---

## Message Format Specification

### Payload Structure (JSON)

```json
{
  "seq": 12345,
  "ts_send": 1704150000123456,
  "ts_recv": 0,
  "protocol": "mqtt",
  "mode": "qos1",
  "broker": "hivemq",
  "direction": "esp2pc",
  "payload_size": 256,
  "frequency": 10,
  "test_id": "MQTT-03",
  "data": "... (padding to reach payload_size) ..."
}
```

### Field Descriptions

| Field | Type | Description | Example |
|-------|------|-------------|---------|
| `seq` | int | Sequence number (incremental) | `12345` |
| `ts_send` | long | Timestamp when sent (μs since epoch) | `1704150000123456` |
| `ts_recv` | long | Timestamp when received (filled by receiver) | `1704150000124690` |
| `protocol` | string | Protocol type | `"mqtt"`, `"coap"` |
| `mode` | string | Protocol mode | `"qos0"`, `"qos1"`, `"qos2"`, `"non"`, `"con"` |
| `broker` | string | MQTT broker (if applicable) | `"hivemq"`, `"mosquitto"` |
| `direction` | string | Message direction | `"esp2pc"`, `"pc2esp"` |
| `payload_size` | int | Target payload size in bytes | `256` |
| `frequency` | int | Send frequency in Hz | `10` |
| `test_id` | string | Test scenario identifier | `"MQTT-03"` |
| `data` | string | Padding data to reach payload_size | Random or fixed pattern |

### Payload Padding Strategy

Để đảm bảo payload đạt đúng kích thước mong muốn:
```c
int json_size = strlen(json_string);
int padding_needed = target_payload_size - json_size;
if (padding_needed > 0) {
    memset(json_string + json_size, 'X', padding_needed);
}
```

---

## Implementation Details

### ESP32 Firmware Architecture

```
┌─────────────────────────────────────┐
│           app_main()                │
└──────────────┬──────────────────────┘
               │
    ┌──────────┴──────────┐
    │                     │
┌───▼────────┐    ┌───────▼────────┐
│ WiFi Init  │    │  NVS Init      │
└───┬────────┘    └────────────────┘
    │
┌───▼─────────────┐
│ WiFi Connect    │
└───┬─────────────┘
    │
┌───▼─────────────┐
│  NTP Sync       │
└───┬─────────────┘
    │
┌───▼─────────────┐
│ Test Selection  │
│ (MQTT/CoAP)     │
└───┬─────────────┘
    │
    ├──────────────┬────────────────┐
    │              │                │
┌───▼────────┐ ┌──▼──────────┐ ┌───▼─────────┐
│ MQTT Test  │ │ CoAP Test   │ │ Metrics     │
│ Handler    │ │ Handler     │ │ Collector   │
└────┬───────┘ └──┬──────────┘ └───┬─────────┘
     │            │                │
     └────────────┴────────────────┘
                  │
          ┌───────▼──────────┐
          │  Logger Output   │
          │ (UART/SPIFFS)    │
          └──────────────────┘
```

### Key Components Implementation

#### 1. WiFi Manager
```c
// wifi_manager.h
void wifi_init_sta(void);
void wifi_wait_connected(void);
esp_err_t wifi_connect(const char *ssid, const char *password);
```

#### 2. NTP Synchronization
```c
// ntp_sync.h
void ntp_init(const char *server);
int64_t get_timestamp_us(void); // Microseconds since epoch
bool is_time_synced(void);
```

#### 3. MQTT Wrapper
```c
// mqtt_client.h
typedef struct {
    char *broker_uri;
    int qos;
    bool is_connected;
} mqtt_config_t;

void mqtt_init(mqtt_config_t *config);
void mqtt_publish(const char *topic, const char *data, int qos);
void mqtt_subscribe(const char *topic, int qos, mqtt_msg_callback_t cb);
```

#### 4. CoAP Wrapper
```c
// coap_client.h
typedef enum {
    COAP_TYPE_NON,  // Non-confirmable
    COAP_TYPE_CON   // Confirmable
} coap_msg_type_t;

void coap_init(const char *server_uri);
void coap_send(const char *path, const char *data, coap_msg_type_t type);
void coap_register_handler(const char *path, coap_handler_t handler);
```

#### 5. Metrics Collector
```c
// metrics.h
typedef struct {
    uint32_t seq;
    int64_t latency_us;
    int64_t jitter_us;
    bool received;
} packet_metrics_t;

void metrics_init(void);
void metrics_record_send(uint32_t seq, int64_t timestamp);
void metrics_record_receive(uint32_t seq, int64_t timestamp);
void metrics_calculate(void);
void metrics_export_csv(FILE *fp);
```

### PC02 Peer Application (Python)

#### MQTT Peer Script
```python
# mqtt_peer.py
import paho.mqtt.client as mqtt
import json
import time

class MQTTPeer:
    def __init__(self, broker, port, role='subscriber'):
        self.client = mqtt.Client()
        self.broker = broker
        self.port = port
        self.role = role
        self.metrics = []
        
    def on_message(self, client, userdata, msg):
        ts_recv = int(time.time() * 1_000_000)  # microseconds
        payload = json.loads(msg.payload)
        payload['ts_recv'] = ts_recv
        self.metrics.append(payload)
        self.log_metric(payload)
        
    def publish_loop(self, topic, qos, frequency, payload_size):
        seq = 0
        interval = 1.0 / frequency
        while True:
            ts_send = int(time.time() * 1_000_000)
            message = create_message(seq, ts_send, 'mqtt', f'qos{qos}', 
                                    'pc2esp', payload_size, frequency)
            self.client.publish(topic, json.dumps(message), qos=qos)
            seq += 1
            time.sleep(interval)
```

#### CoAP Peer Script
```python
# coap_peer.py
import aiocoap
import asyncio
import json

class CoAPPeer:
    def __init__(self, port=5683):
        self.port = port
        self.metrics = []
        
    async def handle_post(self, request):
        ts_recv = int(time.time() * 1_000_000)
        payload = json.loads(request.payload)
        payload['ts_recv'] = ts_recv
        self.metrics.append(payload)
        return aiocoap.Message(code=aiocoap.CHANGED)
        
    async def send_request(self, uri, message_type, data):
        protocol = await aiocoap.Context.create_client_context()
        request = aiocoap.Message(
            code=aiocoap.POST,
            uri=uri,
            payload=json.dumps(data).encode('utf-8')
        )
        if message_type == 'NON':
            request.mtype = aiocoap.NON
        else:
            request.mtype = aiocoap.CON
        response = await protocol.request(request).response
        return response
```

---

## Testing Workflow

### Phase 1: Environment Setup

#### PC01 Setup (Hotspot)
```bash
# Windows: Use Mobile Hotspot
# Settings → Network & Internet → Mobile hotspot
# SSID: ESP32-Test
# Password: test1234
# IP: 192.168.137.1 (automatic)

# macOS:
# System Preferences → Sharing → Internet Sharing
# Share from: Ethernet/WiFi
# To computers using: WiFi

# Linux (using hostapd):
sudo apt install hostapd dnsmasq
# Configure /etc/hostapd/hostapd.conf
sudo systemctl start hostapd
```

#### Wireshark Setup
```bash
# Start capture on WiFi interface
# Apply display filter: (mqtt or coap) and ip.addr == 192.168.137.xxx
# Enable time display: View → Time Display Format → Seconds Since Epoch
```

#### PC02 Setup (Peer)
```bash
# Install Mosquitto broker
sudo apt install mosquitto mosquitto-clients

# Start broker
mosquitto -c /etc/mosquitto/mosquitto.conf -v

# Install Python dependencies
pip install paho-mqtt aiocoap pyshark pandas

# Run peer script
python3 mqtt_peer.py --broker localhost --role subscriber --qos 1
```

### Phase 2: ESP32 Configuration

```bash
# Build configuration
cd /Users/phamminhtuan/Desktop/esp
idf.py menuconfig

# Navigate to:
# → Example Configuration
#   → WiFi SSID: ESP32-Test
#   → WiFi Password: test1234
#   → MQTT HiveMQ URI: mqtt://broker.hivemq.com:1883
#   → MQTT Mosquitto URI: mqtt://192.168.137.1:1883
#   → CoAP Server URI: coap://192.168.137.1:5683

# Build and flash
idf.py build
idf.py flash monitor
```

### Phase 3: Test Execution

#### Manual Test Execution
```
# ESP32 Serial Monitor Commands:
> start mqtt hivemq qos0 esp2pc 256 10 120
  (protocol) (broker) (mode) (direction) (payload) (freq) (duration)

> start mqtt mosquitto qos1 pc2esp 512 5 120

> start coap non esp2pc 128 10 60

> start coap con pc2esp 1024 20 120
```

#### Automated Test Suite
```python
# test_runner.py
test_cases = [
    # MQTT tests
    {'protocol': 'mqtt', 'broker': 'hivemq', 'qos': 0, 'direction': 'esp2pc'},
    {'protocol': 'mqtt', 'broker': 'hivemq', 'qos': 0, 'direction': 'pc2esp'},
    # ... (all 16 scenarios)
]

payload_sizes = [64, 128, 256, 512, 1024, 2048]
frequencies = [1, 5, 10, 20, 50]

for test in test_cases:
    for size in payload_sizes:
        for freq in frequencies:
            run_test(test, size, freq, duration=120)
            time.sleep(30)  # Cool-down between tests
```

### Phase 4: Data Collection

#### ESP32 Output (UART)
```csv
timestamp,seq,protocol,mode,direction,payload_size,frequency,latency_us,status
1704150000123456,1,mqtt,qos0,esp2pc,256,10,0,sent
1704150000124690,1,mqtt,qos0,esp2pc,256,10,1234,received
```

#### PC02 Output
```csv
timestamp,seq,protocol,mode,direction,payload_size,frequency,latency_us,status
1704150000124690,1,mqtt,qos0,esp2pc,256,10,1234,received
```

#### Wireshark Capture
- Save as: `test_mqtt_hivemq_qos0_esp2pc_256_10.pcap`
- Export packet dissections as CSV for correlation

---

## Data Analysis

### Post-Processing Script

```python
# analyze_results.py
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

def calculate_metrics(df):
    # Packet Loss
    total_sent = df[df['status'] == 'sent'].shape[0]
    total_received = df[df['status'] == 'received'].shape[0]
    packet_loss = (total_sent - total_received) / total_sent * 100
    
    # Latency Statistics
    latencies = df[df['status'] == 'received']['latency_us']
    mean_latency = latencies.mean()
    median_latency = latencies.median()
    std_latency = latencies.std()
    min_latency = latencies.min()
    max_latency = latencies.max()
    
    # Jitter
    jitter = latencies.diff().abs()
    mean_jitter = jitter.mean()
    
    return {
        'packet_loss_pct': packet_loss,
        'mean_latency_us': mean_latency,
        'median_latency_us': median_latency,
        'std_latency_us': std_latency,
        'min_latency_us': min_latency,
        'max_latency_us': max_latency,
        'mean_jitter_us': mean_jitter
    }

# Load data
df_esp = pd.read_csv('esp32_log.csv')
df_pc = pd.read_csv('pc02_log.csv')

# Merge and analyze
df_merged = pd.merge(df_esp, df_pc, on='seq', suffixes=('_esp', '_pc'))
metrics = calculate_metrics(df_merged)
```

### Visualization

```python
# Plot latency distribution
plt.figure(figsize=(12, 6))
plt.hist(df_merged['latency_us'], bins=50, alpha=0.7)
plt.xlabel('Latency (μs)')
plt.ylabel('Frequency')
plt.title('Latency Distribution - MQTT QoS0')
plt.savefig('latency_distribution.png')

# Compare protocols
results_df = pd.read_csv('all_results.csv')
results_pivot = results_df.pivot_table(
    values='mean_latency_us',
    index='payload_size',
    columns='protocol'
)
results_pivot.plot(kind='bar')
plt.ylabel('Mean Latency (μs)')
plt.title('Protocol Comparison by Payload Size')
plt.savefig('protocol_comparison.png')
```

---

## Expected Results

### Hypotheses

1. **MQTT QoS Impact**:
   - QoS 0: Lowest latency, highest packet loss
   - QoS 1: Medium latency, low packet loss
   - QoS 2: Highest latency, minimal packet loss

2. **Broker Location**:
   - Mosquitto (LAN): Lower latency than HiveMQ (Internet)
   - HiveMQ: Higher jitter due to Internet routing

3. **CoAP vs MQTT**:
   - CoAP NON: Similar to MQTT QoS 0
   - CoAP CON: Similar to MQTT QoS 1, but lighter overhead

4. **Payload Size**:
   - Larger payloads → Higher latency
   - Fragmentation may occur at MTU boundaries

5. **Frequency**:
   - Higher frequencies → More congestion → Higher packet loss

### Sample Results Table

| Protocol | Mode | Payload | Freq | Packet Loss | Mean Latency | Jitter |
|----------|------|---------|------|-------------|--------------|--------|
| MQTT | QoS0 (HiveMQ) | 256B | 10Hz | 2.5% | 45ms | 8ms |
| MQTT | QoS1 (HiveMQ) | 256B | 10Hz | 0.1% | 52ms | 6ms |
| MQTT | QoS2 (HiveMQ) | 256B | 10Hz | 0.0% | 78ms | 12ms |
| MQTT | QoS0 (Mosquitto) | 256B | 10Hz | 1.8% | 3.2ms | 0.5ms |
| MQTT | QoS1 (Mosquitto) | 256B | 10Hz | 0.0% | 4.1ms | 0.3ms |
| MQTT | QoS2 (Mosquitto) | 256B | 10Hz | 0.0% | 6.8ms | 0.8ms |
| CoAP | NON | 256B | 10Hz | 2.1% | 2.8ms | 0.4ms |
| CoAP | CON | 256B | 10Hz | 0.0% | 3.9ms | 0.6ms |

---

## Troubleshooting

### Common Issues

#### ESP32 Not Connecting to WiFi
```
- Check SSID and password in menuconfig
- Verify hotspot is running on PC01
- Check WiFi channel compatibility (ESP32 supports 2.4GHz only)
- Try fixed IP instead of DHCP
```

#### Time Sync Fails
```
- Ensure PC01 has Internet access for NTP
- Configure local NTP server on PC01
- Manually set time if NTP unavailable (less accurate)
```

#### High Packet Loss
```
- Check WiFi signal strength (RSSI)
- Reduce sending frequency
- Check for interference on WiFi channel
- Verify PC02 application is running and receiving
```

#### Wireshark Not Capturing ESP32 Traffic
```
- Ensure capturing on correct WiFi interface
- Check if WiFi adapter supports monitor mode
- Try using USB WiFi adapter with better support
- Verify ESP32 IP address in filters
```

---

## Recommendations

### Best Practices

1. **Run multiple iterations**: At least 3 runs per test case for statistical significance
2. **Control environment**: Minimize WiFi interference during testing
3. **Document deviations**: Note any anomalies or special conditions
4. **Verify with Wireshark**: Cross-check metrics with captured packets
5. **Cool-down periods**: Wait 30s between tests to avoid thermal throttling

### Future Enhancements

1. **Add more protocols**: MQTT-SN, HTTP/REST, WebSockets
2. **Security testing**: TLS/DTLS overhead analysis
3. **Mobility tests**: Moving ESP32 to simulate weak signal
4. **Multiple clients**: Scale testing with multiple ESP32 devices
5. **Power consumption**: Measure current draw for each protocol/mode

---

## References

### Documentation
- [ESP-IDF Programming Guide](https://docs.espressif.com/projects/esp-idf/en/latest/)
- [MQTT v3.1.1 Specification](http://docs.oasis-open.org/mqtt/mqtt/v3.1.1/mqtt-v3.1.1.html)
- [CoAP RFC 7252](https://tools.ietf.org/html/rfc7252)
- [Wireshark User Guide](https://www.wireshark.org/docs/wsug_html/)

### Libraries
- [ESP-MQTT Component](https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/protocols/mqtt.html)
- [ESP-CoAP Component](https://github.com/obgm/libcoap)
- [Paho MQTT Python](https://github.com/eclipse/paho.mqtt.python)
- [aiocoap Python](https://github.com/chrysn/aiocoap)

### Tools
- [Mosquitto Broker](https://mosquitto.org/)
- [HiveMQ](https://www.hivemq.com/)
- [Wireshark](https://www.wireshark.org/)

---

## Appendix

### A. Command Reference

#### ESP32 Serial Commands
```
help                     - Show all commands
wifi connect <ssid> <pass> - Connect to WiFi
ntp sync                 - Synchronize time
test list                - List available tests
test run <id>            - Run specific test
config set payload <size> - Set payload size
config set freq <hz>     - Set frequency
metrics show             - Display current metrics
metrics export           - Export to CSV
```

### B. Configuration Examples

#### sdkconfig.defaults
```ini
CONFIG_ESP_WIFI_SSID="ESP32-Test"
CONFIG_ESP_WIFI_PASSWORD="test1234"
CONFIG_MQTT_HIVEMQ_URI="mqtt://broker.hivemq.com:1883"
CONFIG_MQTT_MOSQUITTO_URI="mqtt://192.168.137.1:1883"
CONFIG_COAP_SERVER_URI="coap://192.168.137.1:5683"
CONFIG_DEFAULT_PAYLOAD_SIZE=256
CONFIG_DEFAULT_FREQUENCY=10
CONFIG_TEST_DURATION=120
```

### C. Sample Datasets

Test data examples available at:
- `data/sample_mqtt_qos0.csv`
- `data/sample_mqtt_qos1.csv`
- `data/sample_coap_non.csv`
- `data/wireshark_capture.pcapng`

---

**Document Version**: 1.0  
**Last Updated**: January 2, 2026  
**Author**: Phạm Minh Tuấn
