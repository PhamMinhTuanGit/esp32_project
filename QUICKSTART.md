# Hướng Dẫn Chạy Bài Đo Từ Đầu Đến Cuối

## Tổng Quan Hệ Thống

- **PC01 (Windows)**: Phát WiFi hotspot, chạy Wireshark để capture packets
- **PC02 (macOS)**: Chạy Mosquitto broker và peer applications (MQTT/CoAP)
- **ESP32**: Device được test, kết nối vào hotspot của PC01

```
    [PC01 Windows - Hotspot + Wireshark]
              │
              │ WiFi
        ┌─────┴─────┐
        │           │
    [ESP32]    [PC02 macOS - Mosquitto + Peer Apps]
```

---

## Phần 1: Setup PC01 (Windows) - Hotspot và Wireshark

### Bước 1.1: Tạo Mobile Hotspot trên Windows

1. Mở **Settings** (Windows + I)
2. Chọn **Network & Internet** → **Mobile hotspot**
3. Cấu hình:
   - **Share my Internet connection from**: WiFi hoặc Ethernet (chọn connection có Internet)
   - **Share over**: Wi-Fi
   - **Network name**: `ESP32-Benchmark`
   - **Network password**: `test123456` (ít nhất 8 ký tự)
4. Bật **"Share my Internet connection with other devices"**

![Windows Hotspot Settings](https://i.imgur.com/example.png)

5. Ghi nhận thông tin:
   - Hotspot SSID: `ESP32-Benchmark`
   - Password: `test123456`
   - IP của PC01: thường là `192.168.137.1`

**Kiểm tra IP của PC01:**
```powershell
# Mở PowerShell hoặc Command Prompt
ipconfig

# Tìm "Wireless LAN adapter Local Area Connection*" hoặc "Mobile Hotspot"
# IPv4 Address sẽ hiển thị (thường là 192.168.137.1)
```

### Bước 1.2: Cài Đặt và Cấu Hình Wireshark

**Download và cài đặt:**
```powershell
# Option 1: Download từ website
# Truy cập: https://www.wireshark.org/download.html
# Download "Windows Installer (64-bit)"

# Option 2: Dùng winget (nếu có)
winget install WiresharkFoundation.Wireshark
```

**Quan trọng**: Khi cài đặt, chọn **Install Npcap** (bắt buộc để capture packets)

**Khởi động Wireshark:**
1. Mở Wireshark
2. Chọn interface: **Wi-Fi** hoặc **Local Area Connection*** (interface của hotspot)
3. Click **Start capturing packets** (biểu tượng cá mập màu xanh)

**Thiết lập Display Filter:**
- Trong Wireshark, ở thanh filter phía trên, nhập:
```
(mqtt or coap) and (ip.addr == 192.168.137.100 or ip.addr == 192.168.137.101)
```
*(Thay đổi IP nếu ESP32 và PC02 nhận IP khác)*

**Lưu ý**: Giữ Wireshark chạy suốt quá trình test!

---

## Phần 2: Setup PC02 (macOS) - Mosquitto và Peer Apps

### Bước 2.1: Kết Nối PC02 vào Hotspot

1. Click biểu tượng WiFi trên menu bar (góc phải trên)
2. Chọn mạng **ESP32-Benchmark**
3. Nhập password: `test123456`
4. Đợi kết nối thành công

**Kiểm tra IP của PC02:**
```bash
ifconfig en0 | grep inet

# Output mẫu:
# inet 192.168.137.101 netmask 0xffffff00 broadcast 192.168.137.255
# Ghi nhận IP: 192.168.137.101
```

**Test ping đến PC01:**
```bash
ping 192.168.137.1

# Nên thấy reply:
# 64 bytes from 192.168.137.1: icmp_seq=0 ttl=128 time=2.123 ms
```

### Bước 2.2: Cài Đặt Homebrew (nếu chưa có)

```bash
# Kiểm tra đã có Homebrew chưa
brew --version

# Nếu chưa có, cài đặt:
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

### Bước 2.3: Cài Đặt Mosquitto Broker

```bash
# Cài Mosquitto
brew install mosquitto

# Tạo file cấu hình
mkdir -p ~/mosquitto
nano ~/mosquitto/mosquitto.conf
```

**Nội dung file `mosquitto.conf`:**
```ini
# Allow connections from any host
listener 1883 0.0.0.0
allow_anonymous true

# Enable logging
log_type all
log_dest stdout

# Persistence
persistence true
persistence_location /usr/local/var/mosquitto/
```

Lưu file: `Ctrl + X`, sau đó `Y`, sau đó `Enter`

**Khởi động Mosquitto:**
```bash
# Option 1: Chạy foreground để xem logs
mosquitto -c ~/mosquitto/mosquitto.conf -v

# Option 2: Chạy background (service)
brew services start mosquitto
```

**Test Mosquitto:**

Mở Terminal mới:
```bash
# Terminal 1: Subscribe
mosquitto_sub -h localhost -t "test/topic" -v

# Terminal 2: Publish
mosquitto_pub -h localhost -t "test/topic" -m "Hello ESP32"

# Terminal 1 sẽ hiển thị: test/topic Hello ESP32
```

Nếu thấy message, Mosquitto đang hoạt động! Ctrl + C để thoát.

### Bước 2.4: Setup Python Environment và Scripts

```bash
# Di chuyển đến thư mục scripts
cd /Users/phamminhtuan/Desktop/esp/scripts

# Tạo Python virtual environment
python3 -m venv venv

# Kích hoạt virtual environment
source venv/bin/activate

# Cập nhật pip
pip install --upgrade pip

# Cài đặt dependencies
pip install -r requirements.txt

# Verify cài đặt thành công
pip list | grep -E "paho-mqtt|aiocoap|pandas|numpy|matplotlib|pyserial"
```

**Output mong đợi:**
```
aiocoap                 0.4.5
matplotlib              3.8.2
numpy                   1.26.2
paho-mqtt               1.6.1
pandas                  2.1.4
pyserial                3.5
```

---

## Phần 3: Setup ESP32 Device

### Bước 3.1: Kết Nối ESP32 qua USB

1. Kết nối ESP32 vào Mac qua USB cable
2. Kiểm tra port:

```bash
ls /dev/tty.* | grep -i usb

# Output mẫu:
# /dev/tty.usbserial-0001
# /dev/tty.SLAB_USBtoUART
```

Ghi nhận port (ví dụ: `/dev/tty.SLAB_USBtoUART`)

### Bước 3.2: Cấu Hình và Build Firmware

```bash
# Di chuyển đến thư mục project
cd /Users/phamminhtuan/Desktop/esp

# Activate ESP-IDF environment (nếu chưa)
source ~/esp-idf/export.sh
# Hoặc alias get_idf nếu đã setup

# Set target
idf.py set-target esp32

# Mở menuconfig
idf.py menuconfig
```

**Trong menuconfig, cấu hình:**

1. Navigate đến **Example Configuration** (hoặc tạo trong `main/Kconfig.projbuild`):
   - WiFi SSID: `ESP32-Benchmark`
   - WiFi Password: `test123456`
   - MQTT HiveMQ URI: `mqtt://broker.hivemq.com:1883`
   - MQTT Mosquitto URI: `mqtt://192.168.137.101:1883` (IP của PC02)
   - CoAP Server URI: `coap://192.168.137.101:5683`

2. **Component config** → **Wi-Fi**:
   - WiFi Task Core ID: 0
   - Maximum retry: 5

3. Save: `S` → `Enter`, Exit: `Q`

**Build firmware:**
```bash
idf.py build
```

Đợi build hoàn tất (2-5 phút lần đầu).

### Bước 3.3: Flash Firmware lên ESP32

```bash
# Flash và monitor
idf.py -p /dev/tty.SLAB_USBtoUART flash monitor

# Nếu chỉ flash:
# idf.py -p /dev/tty.SLAB_USBtoUART flash
```

**ESP32 boot log mong đợi:**
```
I (100) cpu_start: Starting scheduler on APP CPU.
I (200) wifi:wifi driver task: 3ffc8000, prio:23, stack:6656, core=0
I (300) wifi_manager: WiFi initialized
I (400) wifi_manager: Connecting to ESP32-Benchmark...
I (1500) wifi_manager: Connected! IP: 192.168.137.100
I (2000) ntp_sync: Time synchronized via NTP
```

**Ghi nhận IP của ESP32**: `192.168.137.100` (hoặc IP khác được cấp)

**Test kết nối từ PC02:**
```bash
# Ping ESP32 từ PC02
ping 192.168.137.100

# Nên thấy reply
```

---

## Phần 4: Chạy Test Scenarios

### Test 1: MQTT QoS 0 - ESP32 Publish → PC02 Subscribe

#### Bước 4.1: Chuẩn bị

**PC01 (Windows):**
- Wireshark đang capture
- Apply filter: `(mqtt) and (ip.addr == 192.168.137.100)`

**PC02 (macOS) - Terminal 1:**
```bash
cd /Users/phamminhtuan/Desktop/esp/scripts
source venv/bin/activate

# Khởi động Mosquitto nếu chưa chạy
mosquitto -c ~/mosquitto/mosquitto.conf -v
```

**PC02 - Terminal 2 (MQTT Subscriber):**
```bash
cd /Users/phamminhtuan/Desktop/esp/scripts
source venv/bin/activate

python3 mqtt_peer.py \
    --broker localhost \
    --port 1883 \
    --role subscriber \
    --topic esp32/benchmark \
    --qos 0 \
    --output ../results/pc02_mqtt_qos0_sub.csv
```

Output:
```
[INFO] Connected to MQTT broker at localhost:1883
[INFO] Subscribed to topic: esp32/benchmark (QoS 0)
[INFO] Starting subscriber mode on topic: esp32/benchmark
```

#### Bước 4.2: Chạy Test từ ESP32

**PC02 - Terminal 3 (ESP32 Monitor):**
```bash
# Nếu đã thoát monitor, connect lại:
cd /Users/phamminhtuan/Desktop/esp
source ~/esp-idf/export.sh
idf.py -p /dev/tty.SLAB_USBtoUART monitor
```

**Trong ESP32 serial monitor, gõ lệnh:**
```
test mqtt --broker mosquitto --qos 0 --direction pub --payload 256 --freq 10 --duration 60
```

**Giải thích:**
- `test mqtt`: Chạy MQTT test
- `--broker mosquitto`: Sử dụng Mosquitto local broker
- `--qos 0`: QoS level 0
- `--direction pub`: ESP32 publish messages
- `--payload 256`: 256 bytes per message
- `--freq 10`: 10 messages/second (10 Hz)
- `--duration 60`: Chạy 60 giây

#### Bước 4.3: Quan Sát Kết Quả

**ESP32 Output:**
```
I (1000) mqtt_test: Starting test MQTT-07
I (1000) mqtt_test: Config: QoS=0, Payload=256B, Freq=10Hz
I (1100) mqtt_test: [SEQ 1] Published at 1704150000123456
I (1200) mqtt_test: [SEQ 2] Published at 1704150000223456
...
I (61000) mqtt_test: Test complete
I (61000) mqtt_test: Sent: 600 messages
```

**PC02 Terminal 2 (Subscriber) Output:**
```
[10:30:01.123] Received message #1: latency=1234μs
[10:30:01.223] Received message #2: latency=1189μs
[10:30:01.323] Received message #3: latency=1256μs
...
[10:31:01.123] Received message #600: latency=1201μs
```

**Wireshark trên PC01:**
- Thấy MQTT packets đi từ `192.168.137.100` → `192.168.137.101`
- Protocol column hiển thị: `MQTT`

#### Bước 4.4: Kết Thúc Test

Sau 60 giây, test tự động dừng.

**PC02 Terminal 2:**
- Nhấn `Ctrl + C` để dừng subscriber
- File output đã được lưu: `results/pc02_mqtt_qos0_sub.csv`

```
[INFO] Results saved to: ../results/pc02_mqtt_qos0_sub.csv

[SUMMARY]
  Messages received: 598
  Mean latency: 1234.56 μs
  Min latency: 800 μs
  Max latency: 5000 μs
```

**Wireshark:**
- Dừng capture: Capture → Stop
- Lưu file: File → Save As → `mqtt_qos0_esp2pc_256_10.pcapng`

---

### Test 2: MQTT QoS 1 - PC02 Publish → ESP32 Subscribe

#### Bước 4.5: Chuẩn bị

**PC02 - Terminal 2 (MQTT Publisher):**
```bash
python3 mqtt_peer.py \
    --broker localhost \
    --role publisher \
    --topic esp32/benchmark \
    --qos 1 \
    --payload-size 256 \
    --frequency 10 \
    --duration 60 \
    --output ../results/pc02_mqtt_qos1_pub.csv
```

#### Bước 4.6: Chạy Test từ ESP32

**ESP32 Monitor:**
```
test mqtt --broker mosquitto --qos 1 --direction sub --payload 256 --freq 10 --duration 60
```

Test sẽ chạy 60 giây, ESP32 nhận messages từ PC02.

#### Bước 4.7: Lưu Kết Quả

- Wireshark: Save capture as `mqtt_qos1_pc2esp_256_10.pcapng`
- PC02 output: `results/pc02_mqtt_qos1_pub.csv`

---

### Test 3: CoAP NON - ESP32 Client → PC02 Server

#### Bước 4.8: Khởi động CoAP Server trên PC02

**PC02 - Terminal 2:**
```bash
python3 coap_peer.py \
    --mode server \
    --port 5683 \
    --resource benchmark \
    --output ../results/pc02_coap_non_server.csv
```

Output:
```
[INFO] Starting CoAP server on port 5683
[INFO] Resource path: /benchmark
[INFO] CoAP server running. Press Ctrl+C to stop.
```

#### Bước 4.9: Chạy Test từ ESP32

**ESP32 Monitor:**
```
test coap --type non --direction client --payload 256 --freq 10 --duration 60
```

ESP32 sẽ gửi NON (non-confirmable) messages đến PC02 CoAP server.

**PC02 Terminal 2 Output:**
```
[10:35:01.123] Received NON message #1: latency=892μs
[10:35:01.223] Received NON message #2: latency=845μs
...
```

#### Bước 4.10: Lưu Kết Quả

- Wireshark: Save as `coap_non_esp2pc_256_10.pcapng`
- Apply filter: `coap`

---

### Test 4: CoAP CON - PC02 Client → ESP32 Server

#### Bước 4.11: ESP32 Start Server Mode

**ESP32 Monitor:**
```
test coap --type con --direction server --payload 256 --freq 10 --duration 60
```

ESP32 đã sẵn sàng nhận CoAP requests.

#### Bước 4.12: PC02 Start CoAP Client

**PC02 - Terminal 2:**
```bash
python3 coap_peer.py \
    --mode client \
    --server coap://192.168.137.100:5683 \
    --resource benchmark \
    --type CON \
    --payload-size 256 \
    --frequency 10 \
    --duration 60 \
    --output ../results/pc02_coap_con_client.csv
```

PC02 gửi CON (confirmable) messages, ESP32 phải gửi ACK.

**PC02 Output:**
```
[10:40:01.123] Sent CON message #1 - Response: 2.04
[10:40:01.223] Sent CON message #2 - Response: 2.04
...
```

---

## Phần 5: Phân Tích Kết Quả

### Bước 5.1: Thu Thập Tất Cả Files

**Trên PC02:**
```bash
cd /Users/phamminhtuan/Desktop/esp/results
ls -lh

# Nên thấy:
# pc02_mqtt_qos0_sub.csv
# pc02_mqtt_qos1_pub.csv
# pc02_coap_non_server.csv
# pc02_coap_con_client.csv
```

**Trên PC01:**
- Copy các `.pcapng` files từ Wireshark
- Transfer sang PC02 (qua USB, email, hoặc shared folder)

### Bước 5.2: Chạy Analysis Script

```bash
cd /Users/phamminhtuan/Desktop/esp/scripts
source venv/bin/activate

# Analyze MQTT QoS 0 test
python3 analyze_results.py \
    --pc02-log ../results/pc02_mqtt_qos0_sub.csv \
    --output ../results/analysis_mqtt_qos0.json \
    --visualize ../results/plots/mqtt_qos0

# Analyze MQTT QoS 1 test
python3 analyze_results.py \
    --pc02-log ../results/pc02_mqtt_qos1_pub.csv \
    --output ../results/analysis_mqtt_qos1.json \
    --visualize ../results/plots/mqtt_qos1

# Analyze CoAP NON test
python3 analyze_results.py \
    --pc02-log ../results/pc02_coap_non_server.csv \
    --output ../results/analysis_coap_non.json \
    --visualize ../results/plots/coap_non

# Analyze CoAP CON test
python3 analyze_results.py \
    --pc02-log ../results/pc02_coap_con_client.csv \
    --output ../results/analysis_coap_con.json \
    --visualize ../results/plots/coap_con
```

### Bước 5.3: Xem Kết Quả

**Console output mẫu:**
```
============================================================
BENCHMARK RESULTS SUMMARY
============================================================

Test Configuration:
  Protocol: mqtt
  Mode: qos0
  Payload Size: 256 bytes
  Frequency: 10 Hz

Packet Loss:
  Total Sent: 600
  Total Received: 598
  Lost: 2
  Loss Percentage: 0.33%

Latency (microseconds):
  Mean: 1234.56 μs
  Median: 1200.00 μs
  Min: 800.00 μs
  Max: 5000.00 μs
  Std Dev: 234.56 μs
  95th percentile: 2000.00 μs
  99th percentile: 3500.00 μs

Jitter (microseconds):
  Mean: 123.45 μs
  Median: 100.00 μs
  Min: 10.00 μs
  Max: 1500.00 μs
  Std Dev: 89.12 μs
============================================================
```

**Generated files:**
```
results/
├── analysis_mqtt_qos0.json
├── analysis_mqtt_qos1.json
├── analysis_coap_non.json
├── analysis_coap_con.json
└── plots/
    ├── mqtt_qos0/
    │   ├── latency_distribution.png
    │   ├── latency_over_time.png
    │   ├── jitter_over_time.png
    │   └── latency_boxplot.png
    ├── mqtt_qos1/...
    ├── coap_non/...
    └── coap_con/...
```

### Bước 5.4: Mở Plots

```bash
# macOS: Mở folder chứa plots
open ../results/plots

# Xem từng plot
open ../results/plots/mqtt_qos0/latency_distribution.png
```

---

## Phần 6: Chạy Full Test Suite (Tùy Chọn)

Nếu muốn chạy tất cả tests tự động:

### Bước 6.1: Tạo Test Config

```bash
cd /Users/phamminhtuan/Desktop/esp/scripts
python3 test_runner.py --create-config
```

Edit `test_config.json`:
```json
{
  "esp32_ip": "192.168.137.100",
  "mqtt_topic": "esp32/benchmark",
  "coap_resource": "benchmark",
  "test_configs": {
    "baseline": {
      "payload_size": 256,
      "frequency": 10,
      "duration": 120,
      "cooldown": 30
    }
  }
}
```

### Bước 6.2: Chạy Test Suite

```bash
python3 test_runner.py \
    --config test_config.json \
    --output-dir ../results/batch_$(date +%Y%m%d_%H%M) \
    --esp32-port /dev/tty.SLAB_USBtoUART
```

Script sẽ tự động:
1. Kết nối ESP32
2. Khởi động peer applications
3. Chạy tất cả 16 test scenarios
4. Lưu kết quả

---

## Troubleshooting

### Issue 1: ESP32 không kết nối WiFi

**Triệu chứng:**
```
E (1500) wifi_manager: Failed to connect to ESP32-Benchmark
```

**Giải pháp:**
1. Verify hotspot đang chạy trên PC01
2. Check SSID và password trong ESP32 code
3. ESP32 chỉ hỗ trợ 2.4GHz, không hỗ trợ 5GHz
4. Thử tắt/bật lại hotspot

### Issue 2: Mosquitto connection refused

**Triệu chứng:**
```
[ERROR] Connection refused by broker
```

**Giải pháp:**
```bash
# Check Mosquitto đang chạy
ps aux | grep mosquitto

# Check port 1883
lsof -i :1883

# Restart Mosquitto
brew services restart mosquitto

# Test connection
mosquitto_pub -h localhost -t test -m "hello"
```

### Issue 3: PC02 không ping được ESP32

**Giải pháp:**
1. Check cả PC02 và ESP32 đều kết nối vào cùng hotspot
2. Kiểm tra Windows Firewall không block traffic
3. Thử ping từ PC01 đến ESP32
4. Reset hotspot trên PC01

### Issue 4: Wireshark không thấy packets

**Giải pháp:**
1. Chọn đúng interface (WiFi/Hotspot adapter)
2. Tắt filter tạm thời để xem tất cả traffic
3. Check promiscuous mode: Capture → Options → Enable
4. Restart Wireshark

---

## Checklist Trước Mỗi Test

- [ ] PC01 hotspot đang chạy
- [ ] PC02 đã kết nối vào hotspot
- [ ] ESP32 đã kết nối và có IP
- [ ] Mosquitto đang chạy trên PC02
- [ ] Wireshark đang capture
- [ ] Python virtual environment activated
- [ ] ESP32 monitor đang mở
- [ ] Tất cả devices có thể ping nhau

---

## Lưu Ý Quan Trọng

1. **Cool-down**: Đợi 30-60 giây giữa các tests
2. **Naming**: Đặt tên file có hệ thống: `protocol_mode_direction_payload_freq_YYYYMMDD.csv`
3. **Backup**: Backup results ngay sau mỗi test
4. **Logs**: Giữ tất cả terminal outputs
5. **Time**: Mỗi test mất ~2-3 phút (setup + run + save)
6. **Battery**: ESP32 nên cấp nguồn ổn định (USB tốt)

---

## Kết Luận

Sau khi hoàn thành tất cả tests, bạn sẽ có:
- ✅ CSV logs từ tất cả test scenarios
- ✅ Wireshark captures (.pcapng files)
- ✅ JSON analysis reports
- ✅ Visualization plots (PNG images)
- ✅ Statistical metrics (packet loss, latency, jitter)

Data này có thể dùng để:
- So sánh MQTT vs CoAP
- So sánh QoS levels
- Analyze impact của payload size và frequency
- Viết báo cáo khoa học
- Publish results

---

**Good luck with your benchmarking! 🚀**

*Nếu gặp vấn đề, tham khảo SETUP_GUIDE.md hoặc scripts/README.md*
