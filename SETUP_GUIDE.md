# Hướng Dẫn Setup và Chạy Dự Án

Hướng dẫn chi tiết từng bước để thiết lập và chạy hệ thống đo lường hiệu năng giao thức IoT trên ESP32.

---

## Mục Lục

1. [Yêu Cầu Hệ Thống](#yêu-cầu-hệ-thống)
2. [Chuẩn Bị Hardware](#chuẩn-bị-hardware)
3. [Setup PC01 (Hotspot + Wireshark)](#setup-pc01-hotspot--wireshark)
4. [Setup PC02 (Peer Application)](#setup-pc02-peer-application)
5. [Setup ESP32 Firmware](#setup-esp32-firmware)
6. [Chạy Tests](#chạy-tests)
7. [Thu Thập và Phân Tích Dữ Liệu](#thu-thập-và-phân-tích-dữ-liệu)
8. [Troubleshooting](#troubleshooting)

---

## Yêu Cầu Hệ Thống

### Hardware

| Thiết Bị | Số Lượng | Mô Tả |
|----------|----------|-------|
| ESP32 Dev Board | 1 | ESP32-WROOM-32 hoặc tương đương |
| PC/Laptop (PC01) | 1 | Có khả năng tạo WiFi hotspot |
| PC/Laptop (PC02) | 1 | Chạy peer application |
| USB Cable | 1 | Để flash và monitor ESP32 |
| WiFi Adapter | 1 (tùy chọn) | Nếu PC01 cần adapter riêng cho hotspot |

### Software

#### PC01 Requirements
- **OS**: Windows 10/11, macOS 10.15+, hoặc Linux (Ubuntu 20.04+)
- **Wireshark**: Version 3.6 trở lên
- Khả năng tạo WiFi hotspot

#### PC02 Requirements
- **OS**: Windows 10/11, macOS 10.15+, hoặc Linux (Ubuntu 20.04+)
- **Python**: 3.8 hoặc cao hơn
- **Mosquitto Broker**: 2.0 trở lên
- Các Python packages: `paho-mqtt`, `aiocoap`, `pandas`, `numpy`

#### ESP32 Development
- **ESP-IDF**: Version 5.0 trở lên (khuyến nghị 5.5.1)
- **Python**: 3.8+ (cho ESP-IDF tools)
- **Git**: Để clone ESP-IDF và dependencies

---

## Chuẩn Bị Hardware

### 1. Kiểm Tra ESP32

```bash
# Kết nối ESP32 qua USB và kiểm tra port
# macOS/Linux:
ls /dev/tty.* | grep -i usb
# Hoặc
ls /dev/ttyUSB*

# Windows:
# Kiểm tra Device Manager → Ports (COM & LPT)
# Tìm "Silicon Labs CP210x" hoặc "CH340"
```

**Kết quả mong đợi**: Thấy port như `/dev/tty.SLAB_USBtoUART` hoặc `COM3`

### 2. Test Kết Nối

```bash
# Với esptool (cài qua pip)
pip install esptool
esptool.py --port /dev/tty.SLAB_USBtoUART chip_id

# Kết quả mong đợi:
# Chip is ESP32-D0WDQ6 (revision 1)
```

---

## Setup PC01 (Hotspot + Wireshark)

### Windows 10/11

#### Bước 1: Tạo Mobile Hotspot

1. Mở **Settings** → **Network & Internet** → **Mobile hotspot**
2. Cấu hình:
   - **Share my Internet connection from**: WiFi hoặc Ethernet
   - **Share over**: Wi-Fi
   - **Network name**: `ESP32-Test` (hoặc tên tùy chọn)
   - **Network password**: `test1234` (ít nhất 8 ký tự)
3. Bật **Share my Internet connection with other devices**
4. Ghi nhận IP address của PC01 (thường là `192.168.137.1`)

```powershell
# Kiểm tra IP của hotspot interface
ipconfig

# Tìm "Wireless LAN adapter Local Area Connection*"
# IPv4 Address: 192.168.137.1
```

#### Bước 2: Cài Đặt Wireshark

```powershell
# Download từ https://www.wireshark.org/download.html
# Hoặc dùng winget:
winget install WiresharkFoundation.Wireshark

# Cài đặt Npcap khi được hỏi (bắt buộc để capture)
```

#### Bước 3: Cấu Hình Wireshark

1. Mở Wireshark
2. Chọn interface: **Wi-Fi** (interface của hotspot)
3. Không cần promiscuous mode cho LAN capture
4. **Capture Filter**: Để trống (capture tất cả)
5. **Display Filter**: 
   ```
   (mqtt or coap) and (ip.addr == 192.168.137.100)
   ```
   *(thay `192.168.137.100` bằng IP của ESP32)*

### macOS

#### Bước 1: Tạo WiFi Hotspot

1. Mở **System Preferences** → **Sharing**
2. Chọn **Internet Sharing** (chưa tick)
3. **Share your connection from**: Ethernet hoặc WiFi khác
4. **To computers using**: Tick **Wi-Fi**
5. Click **Wi-Fi Options**:
   - **Network Name**: `ESP32-Test`
   - **Security**: WPA2 Personal
   - **Password**: `test1234`
6. Tick **Internet Sharing**, confirm
7. Ghi nhận IP:

```bash
ifconfig bridge100
# Tìm inet address (thường là 192.168.2.1)
```

#### Bước 2: Cài Đặt Wireshark

```bash
# Dùng Homebrew
brew install --cask wireshark

# Cài ChmodBPF để capture không cần sudo
sudo dscl . -list /Users | grep -v '^_' | while read user; do
    sudo dseditgroup -o edit -a "$user" -t user access_bpf
done
```

### Linux (Ubuntu/Debian)

#### Bước 1: Tạo WiFi Hotspot

```bash
# Cài đặt dependencies
sudo apt update
sudo apt install hostapd dnsmasq iptables

# Tắt services trước khi config
sudo systemctl stop hostapd
sudo systemctl stop dnsmasq

# Cấu hình hostapd
sudo nano /etc/hostapd/hostapd.conf
```

**Nội dung file `/etc/hostapd/hostapd.conf`**:
```ini
interface=wlan0
driver=nl80211
ssid=ESP32-Test
hw_mode=g
channel=6
wmm_enabled=0
macaddr_acl=0
auth_algs=1
ignore_broadcast_ssid=0
wpa=2
wpa_passphrase=test1234
wpa_key_mgmt=WPA-PSK
wpa_pairwise=TKIP
rsn_pairwise=CCMP
```

```bash
# Cấu hình dnsmasq
sudo nano /etc/dnsmasq.conf
```

**Thêm vào file**:
```ini
interface=wlan0
dhcp-range=192.168.4.2,192.168.4.20,255.255.255.0,24h
```

```bash
# Cấu hình static IP cho wlan0
sudo nano /etc/network/interfaces
```

**Thêm**:
```
auto wlan0
iface wlan0 inet static
    address 192.168.4.1
    netmask 255.255.255.0
```

```bash
# Enable IP forwarding
sudo nano /etc/sysctl.conf
# Uncomment: net.ipv4.ip_forward=1

# Apply
sudo sysctl -p

# Configure iptables for NAT
sudo iptables -t nat -A POSTROUTING -o eth0 -j MASQUERADE
sudo iptables -A FORWARD -i eth0 -o wlan0 -m state --state RELATED,ESTABLISHED -j ACCEPT
sudo iptables -A FORWARD -i wlan0 -o eth0 -j ACCEPT

# Save iptables rules
sudo sh -c "iptables-save > /etc/iptables.rules"

# Start services
sudo systemctl unmask hostapd
sudo systemctl enable hostapd
sudo systemctl start hostapd
sudo systemctl start dnsmasq
```

#### Bước 2: Cài Wireshark

```bash
sudo apt install wireshark
sudo dpkg-reconfigure wireshark-common  # Chọn Yes
sudo usermod -aG wireshark $USER
# Logout và login lại
```

---

## Setup PC02 (Peer Application)

### Bước 1: Cài Đặt Mosquitto Broker

#### Windows

```powershell
# Download từ https://mosquitto.org/download/
# Hoặc dùng Chocolatey:
choco install mosquitto
```

**Cấu hình**: Chỉnh sửa `C:\Program Files\mosquitto\mosquitto.conf`
```ini
listener 1883 0.0.0.0
allow_anonymous true
```

```powershell
# Khởi động service
net start mosquitto

# Hoặc chạy trực tiếp
mosquitto -c "C:\Program Files\mosquitto\mosquitto.conf" -v
```

#### macOS

```bash
brew install mosquitto

# Chỉnh sửa cấu hình
nano /opt/homebrew/etc/mosquitto/mosquitto.conf
```

**Thêm**:
```ini
listener 1883 0.0.0.0
allow_anonymous true
```

```bash
# Khởi động
brew services start mosquitto

# Hoặc chạy foreground để debug
/opt/homebrew/opt/mosquitto/sbin/mosquitto -c /opt/homebrew/etc/mosquitto/mosquitto.conf -v
```

#### Linux

```bash
sudo apt install mosquitto mosquitto-clients

# Cấu hình
sudo nano /etc/mosquitto/mosquitto.conf
```

**Thêm**:
```ini
listener 1883 0.0.0.0
allow_anonymous true
```

```bash
# Khởi động
sudo systemctl enable mosquitto
sudo systemctl start mosquitto
sudo systemctl status mosquitto
```

### Bước 2: Cài Python Dependencies

```bash
# Tạo virtual environment (khuyến nghị)
python3 -m venv esp32-test-env
source esp32-test-env/bin/activate  # macOS/Linux
# esp32-test-env\Scripts\activate   # Windows

# Cài packages
pip install --upgrade pip
pip install paho-mqtt aiocoap pandas numpy matplotlib pyshark

# Verify
pip list | grep -E "paho-mqtt|aiocoap|pandas"
```

### Bước 3: Kết Nối PC02 vào Hotspot

1. Kết nối vào WiFi `ESP32-Test` với password `test1234`
2. Kiểm tra IP đã nhận:

```bash
# macOS/Linux
ifconfig | grep inet

# Windows
ipconfig

# Ghi nhận IP của PC02 (ví dụ: 192.168.137.2)
```

### Bước 4: Test Mosquitto

```bash
# Terminal 1: Subscribe
mosquitto_sub -h localhost -t "test/topic" -v

# Terminal 2: Publish
mosquitto_pub -h localhost -t "test/topic" -m "Hello from PC02"

# Terminal 1 nên hiển thị: test/topic Hello from PC02
```

---

## Setup ESP32 Firmware

### Bước 1: Cài Đặt ESP-IDF

#### Windows

```powershell
# Download ESP-IDF installer từ:
# https://dl.espressif.com/dl/esp-idf/

# Hoặc clone repository
cd C:\
git clone --recursive https://github.com/espressif/esp-idf.git
cd esp-idf
git checkout v5.5.1  # Sử dụng stable version

# Chạy install script
.\install.ps1 esp32

# Setup environment (cần chạy mỗi lần mở terminal mới)
.\export.ps1
```

#### macOS/Linux

```bash
# Cài dependencies
# macOS:
brew install cmake ninja dfu-util python3

# Linux:
sudo apt-get install git wget flex bison gperf python3 python3-pip \
    python3-venv cmake ninja-build ccache libffi-dev libssl-dev \
    dfu-util libusb-1.0-0

# Clone ESP-IDF
cd ~
git clone --recursive https://github.com/espressif/esp-idf.git
cd esp-idf
git checkout v5.5.1

# Install tools
./install.sh esp32

# Setup environment (thêm vào ~/.bashrc hoặc ~/.zshrc)
alias get_idf='. $HOME/esp-idf/export.sh'

# Apply (hoặc restart terminal)
get_idf
```

### Bước 2: Verify ESP-IDF Installation

```bash
idf.py --version
# Output: ESP-IDF v5.5.1

# Test với hello_world example
cd ~/esp-idf/examples/get-started/hello_world
idf.py build
```

### Bước 3: Configure Project

```bash
cd /Users/phamminhtuan/Desktop/esp

# Set target
idf.py set-target esp32

# Configure
idf.py menuconfig
```

**Trong menuconfig**:

1. **Example Configuration** (nếu có):
   - WiFi SSID: `ESP32-Test`
   - WiFi Password: `test1234`

2. **Component config** → **ESP32-specific**:
   - CPU frequency: 240 MHz

3. **Component config** → **Wi-Fi**:
   - WiFi Task Core ID: Core 0
   - Max WiFi connections: 1

4. **Component config** → **LWIP**:
   - LWIP_SO_RCVBUF: Enable
   - TCP MSS: 1436

5. **Component config** → **MQTT Configuration**:
   - Default MQTT buffer size: 1024
   - Timeout: 10 seconds

6. Lưu và thoát (S → Enter → Q)

### Bước 4: Build Firmware

```bash
idf.py build
```

**Kết quả mong đợi**:
```
Project build complete. To flash, run:
idf.py -p PORT flash
```

### Bước 5: Flash và Monitor

```bash
# Flash firmware lên ESP32
idf.py -p /dev/tty.SLAB_USBtoUART flash
# Windows: idf.py -p COM3 flash

# Monitor output
idf.py -p /dev/tty.SLAB_USBtoUART monitor
# Hoặc flash và monitor cùng lúc:
idf.py -p /dev/tty.SLAB_USBtoUART flash monitor

# Để thoát monitor: Ctrl + ]
```

**ESP32 boot log mong đợi**:
```
I (100) cpu_start: Starting scheduler on APP CPU.
I (200) wifi:wifi driver task: 3ffc8000, prio:23, stack:6656, core=0
I (300) wifi_manager: WiFi initialized
I (400) wifi_manager: Connecting to ESP32-Test...
I (1500) wifi_manager: Connected! IP: 192.168.137.100
```

**Ghi nhận IP của ESP32** (ví dụ: `192.168.137.100`)

---

## Chạy Tests

### Pre-Test Checklist

- [ ] PC01 hotspot đang chạy
- [ ] Wireshark đang capture trên PC01
- [ ] PC02 đã kết nối vào hotspot
- [ ] Mosquitto broker đang chạy trên PC02
- [ ] ESP32 đã connect và có IP
- [ ] NTP sync thành công trên ESP32

### Bước 1: Khởi Động Wireshark Capture (PC01)

```bash
# Wireshark UI:
# 1. Chọn WiFi interface (hotspot)
# 2. Start capture
# 3. Áp dụng display filter:
(mqtt or coap) and (ip.addr == 192.168.137.100)
```

### Bước 2: Khởi Động Peer Application (PC02)

#### MQTT Subscriber Mode

```bash
cd /Users/phamminhtuan/Desktop/esp/scripts
python3 mqtt_peer.py \
    --broker localhost \
    --port 1883 \
    --role subscriber \
    --topic "esp32/test" \
    --qos 1
```

#### CoAP Server Mode

```bash
python3 coap_peer.py \
    --mode server \
    --port 5683
```

### Bước 3: Chạy Test Từ ESP32

#### Test MQTT (via Serial Monitor)

```
# Trong idf.py monitor:
> help
Available commands:
  help          - Show this help
  wifi status   - Show WiFi status
  ntp sync      - Sync time with NTP
  test mqtt     - Run MQTT test
  test coap     - Run CoAP test
  config show   - Show current config

> test mqtt --broker hivemq --qos 0 --direction pub --payload 256 --freq 10 --duration 60
```

**Giải thích parameters**:
- `--broker`: `hivemq` hoặc `mosquitto`
- `--qos`: `0`, `1`, hoặc `2`
- `--direction`: `pub` (publish) hoặc `sub` (subscribe)
- `--payload`: Payload size in bytes (64, 128, 256, 512, 1024, 2048)
- `--freq`: Frequency in Hz (1, 5, 10, 20, 50)
- `--duration`: Test duration in seconds

#### Test CoAP

```
> test coap --type non --direction client --payload 256 --freq 10 --duration 60
```

**Parameters**:
- `--type`: `non` (non-confirmable) hoặc `con` (confirmable)
- `--direction`: `client` (ESP32 sends) hoặc `server` (ESP32 receives)

### Bước 4: Monitor Test Progress

**ESP32 Output (Serial)**:
```
I (1000) mqtt_test: Starting test MQTT-01
I (1000) mqtt_test: Config: QoS=0, Payload=256B, Freq=10Hz
I (1100) mqtt_test: [SEQ 1] Published at 1704150000123456
I (1200) mqtt_test: [SEQ 2] Published at 1704150000223456
I (1300) mqtt_test: [SEQ 3] Published at 1704150000323456
...
I (61000) mqtt_test: Test complete
I (61000) mqtt_test: Sent: 600, Received ACK: 598
I (61000) mqtt_test: Packet Loss: 0.33%
```

**PC02 Output**:
```
[2026-01-02 10:30:01.123] Received message #1: latency=1234μs
[2026-01-02 10:30:01.223] Received message #2: latency=1189μs
[2026-01-02 10:30:01.323] Received message #3: latency=1256μs
```

**Wireshark Capture**:
- Packets xuất hiện real-time
- Verify protocol (MQTT/CoAP) đúng
- Check sequence numbers trong payload

### Bước 5: Complete Test Matrix

**Chạy tất cả test scenarios**:

```bash
# Script tự động (nếu đã implement)
python3 test_runner.py --run-all --output results/

# Hoặc manual cho từng test:
# MQTT Tests
test mqtt --broker hivemq --qos 0 --direction pub --payload 256 --freq 10 --duration 120
test mqtt --broker hivemq --qos 0 --direction sub --payload 256 --freq 10 --duration 120
test mqtt --broker hivemq --qos 1 --direction pub --payload 256 --freq 10 --duration 120
# ... (16 scenarios total)

# CoAP Tests
test coap --type non --direction client --payload 256 --freq 10 --duration 120
test coap --type non --direction server --payload 256 --freq 10 --duration 120
test coap --type con --direction client --payload 256 --freq 10 --duration 120
test coap --type con --direction server --payload 256 --freq 10 --duration 120
```

**Lưu ý**: Wait 30-60 giây giữa các tests để:
- ESP32 cool down
- WiFi stabilize
- Clear buffers

---

## Thu Thập và Phân Tích Dữ Liệu

### Bước 1: Export Data từ ESP32

```bash
# Trong serial monitor, sau mỗi test:
> metrics export
Exporting to /spiffs/results_mqtt_hivemq_qos0_pub_256_10.csv...
Done. 600 records exported.

# Hoặc lấy qua UART:
> metrics dump
# Copy output và save thành CSV
```

### Bước 2: Lưu Wireshark Capture

```
File → Export Specified Packets...
Name: test_mqtt_hivemq_qos0_pub_256_10.pcapng
Save
```

### Bước 3: PC02 Data

PC02 script tự động save vào:
```
results/pc02_mqtt_hivemq_qos0_pub_256_10.csv
```

### Bước 4: Analysis Script

```bash
cd /Users/phamminhtuan/Desktop/esp/scripts

python3 analyze_results.py \
    --esp32-log results/esp32_mqtt_hivemq_qos0_pub_256_10.csv \
    --pc02-log results/pc02_mqtt_hivemq_qos0_pub_256_10.csv \
    --pcap results/test_mqtt_hivemq_qos0_pub_256_10.pcapng \
    --output results/analysis_mqtt_hivemq_qos0_pub_256_10.json

# Tạo report
python3 generate_report.py \
    --results-dir results/ \
    --output report.html
```

### Bước 5: Verify Results

**Check for anomalies**:
```python
# Quick check script
import pandas as pd

df = pd.read_csv('results/esp32_log.csv')
print(f"Total packets: {len(df)}")
print(f"Packet loss: {(600 - len(df[df['status']=='received'])) / 600 * 100:.2f}%")
print(f"Mean latency: {df['latency_us'].mean():.2f} μs")
print(f"Max latency: {df['latency_us'].max():.2f} μs")
print(f"Mean jitter: {df['latency_us'].diff().abs().mean():.2f} μs")
```

---

## Troubleshooting

### ESP32 Không Connect WiFi

**Triệu chứng**:
```
E (1500) wifi_manager: Failed to connect to ESP32-Test
E (1500) wifi_manager: Retrying...
```

**Giải pháp**:
1. Verify SSID và password trong menuconfig
2. Check hotspot đang chạy trên PC01
3. ESP32 chỉ support 2.4GHz, không support 5GHz
4. Thử channel khác (channel 1, 6, hoặc 11)
5. Giảm encryption xuống WPA2 (không dùng WPA3)

```bash
# Debug WiFi
idf.py menuconfig
# Component config → Wi-Fi → WiFi debug log level → Verbose
```

### Mosquitto Connection Refused

**Triệu chứng**:
```
E (2000) mqtt_client: Connection refused by broker
```

**Giải pháp**:
1. Verify Mosquitto đang chạy trên PC02:
   ```bash
   netstat -an | grep 1883
   # Nên thấy: LISTEN on 0.0.0.0:1883
   ```
2. Check firewall không block port 1883
3. Ping PC02 từ ESP32:
   ```
   > ping 192.168.137.2
   ```
4. Test MQTT từ PC01:
   ```bash
   mosquitto_pub -h 192.168.137.2 -t test -m "hello"
   ```

### High Packet Loss (>10%)

**Nguyên nhân có thể**:
- WiFi signal yếu (RSSI < -70 dBm)
- Tần số gửi quá cao cho payload size lớn
- Network congestion
- Buffer overflow trên receiver

**Giải pháp**:
```bash
# Check RSSI
> wifi status
WiFi Status: Connected
SSID: ESP32-Test
RSSI: -45 dBm  # Tốt: >-50, Khá: -50 to -70, Yếu: <-70

# Giảm tần số hoặc payload
> config set freq 5    # Từ 10Hz xuống 5Hz
> config set payload 128  # Từ 256B xuống 128B
```

### Time Sync Failed

**Triệu chứng**:
```
W (3000) ntp_sync: Failed to sync time
```

**Giải pháp**:
1. Check Internet connection trên PC01
2. Dùng local NTP server:
   ```bash
   # PC02 làm NTP server
   sudo apt install ntp
   sudo systemctl start ntp
   
   # ESP32 config
   > config set ntp-server 192.168.137.2
   ```
3. Manual time set (less accurate):
   ```
   > time set 1704150000
   ```

### Wireshark Không Thấy Traffic

**Giải pháp**:
1. Capture đúng interface (WiFi hotspot)
2. Check promiscuous mode: Capture → Options → Enable
3. Verify ESP32 IP trong filter
4. Remove filter tạm thời để xem tất cả traffic
5. Dùng tcpdump thay thế:
   ```bash
   sudo tcpdump -i wlan0 -w capture.pcap 'port 1883 or port 5683'
   ```

### ESP32 Crash/Reboot

**Triệu chứng**:
```
Guru Meditation Error: Core 0 panic'ed (LoadProhibited)
```

**Giải pháp**:
1. Check memory leaks:
   ```
   > heap
   Free heap: 245678 bytes
   ```
2. Giảm buffer sizes trong menuconfig
3. Enable stack overflow detection:
   ```
   Component config → FreeRTOS → 
   Check for stack overflow → Method 2
   ```
4. Xem backtrace để debug:
   ```bash
   idf.py monitor
   # Khi crash, nó sẽ hiển thị backtrace
   ```

---

## Quick Start Checklist

### Setup (One Time)

- [ ] Install ESP-IDF
- [ ] Install Wireshark
- [ ] Install Mosquitto on PC02
- [ ] Install Python packages
- [ ] Build and flash firmware

### Before Each Test Session

- [ ] Start PC01 hotspot
- [ ] Start Wireshark capture
- [ ] Start Mosquitto on PC02
- [ ] Start PC02 peer script
- [ ] Power on ESP32
- [ ] Wait for ESP32 to connect and sync time
- [ ] Verify all devices can ping each other

### Running Tests

- [ ] Start Wireshark capture
- [ ] Start peer application
- [ ] Run test command on ESP32
- [ ] Monitor progress
- [ ] Save Wireshark capture
- [ ] Export metrics from ESP32
- [ ] Wait cooldown period (30s)
- [ ] Repeat for next test

### After Tests

- [ ] Stop Wireshark
- [ ] Stop peer application
- [ ] Collect all log files
- [ ] Run analysis scripts
- [ ] Generate reports
- [ ] Backup data

---

## Tips và Best Practices

### 1. Network Optimization

- Đặt PC01, PC02, và ESP32 gần nhau (< 2 meters)
- Tránh vật cản kim loại
- Test vào thời điểm ít WiFi interference (sáng sớm)
- Tắt các WiFi devices khác gần đó
- Dùng WiFi analyzer để chọn channel ít congestion

### 2. Data Collection

- Đặt tên file có hệ thống:
  ```
  YYYY-MM-DD_HHmm_protocol_broker_mode_direction_payload_freq.csv
  2026-01-02_1030_mqtt_hivemq_qos0_pub_256_10.csv
  ```
- Backup ngay sau mỗi test
- Ghi chú bất kỳ anomalies nào trong log file

### 3. Testing Strategy

- Chạy baseline tests trước (QoS 0, 256B, 10Hz)
- Tăng complexity dần dần
- Repeat tests ít nhất 3 lần
- Randomize test order để tránh systematic bias

### 4. Debugging

- Giữ serial monitor luôn mở
- Enable verbose logging khi debug
- Capture pcap cho mọi test để verify
- Cross-check metrics giữa ESP32, PC02, và Wireshark

---

## Next Steps

Sau khi setup xong:

1. **Run baseline test**: MQTT QoS 0, 256B payload, 10Hz
2. **Verify data collection**: Check tất cả 3 sources (ESP32, PC02, Wireshark)
3. **Run full test matrix**: Theo thứ tự từ đơn giản đến phức tạp
4. **Analyze results**: Dùng analysis scripts
5. **Generate report**: Tạo visualizations và comparisons

---

## Support và Resources

- **ESP-IDF Documentation**: https://docs.espressif.com/projects/esp-idf/
- **Mosquitto Documentation**: https://mosquitto.org/documentation/
- **Wireshark User Guide**: https://www.wireshark.org/docs/
- **Project GitHub**: [Link to your repository]

---

**Version**: 1.0  
**Last Updated**: January 2, 2026  
**Author**: Phạm Minh Tuấn
