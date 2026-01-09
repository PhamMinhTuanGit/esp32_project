# Plan: ESP32 Protocol Benchmarking System (MQTT vs CoAP)

Thiết kế một ESP-IDF project để đo và so sánh hiệu năng của MQTT (HiveMQ, Mosquitto) và CoAP trên ESP32, với các metric: Packet Loss, End-to-End Latency, và Jitter. Hệ thống cho phép thay đổi payload size và tần số gửi tin như hyperparameters, hỗ trợ tất cả QoS modes của MQTT và NON/CON modes của CoAP.

## Steps

1. **Thiết kế kiến trúc project với components cơ bản**: Tạo các modules riêng biệt cho WiFi manager, MQTT client wrapper (HiveMQ/Mosquitto), CoAP client/server wrapper, và measurement/metrics collector trong cấu trúc ESP-IDF components. Cập nhật CMakeLists.txt và main/CMakeLists.txt với các dependencies cần thiết (`esp_mqtt`, `coap`, `esp_wifi`, `nvs_flash`).

2. **Implement measurement framework với timestamp synchronization**: Tạo module đo lường tích hợp NTP client để đồng bộ thời gian giữa ESP32 và PC02, implement packet tracking system với sequence numbers để tính Packet Loss, Latency (sử dụng `esp_timer_get_time()` cho microsecond precision), và Jitter calculation trong main/main.c.

3. **Implement MQTT clients cho cả HiveMQ và Mosquitto**: Sử dụng `esp_mqtt` component để kết nối đến HiveMQ Public Broker (broker.hivemq.com:1883) và local Mosquitto broker trên PC, implement handlers cho QoS 0/1/2 với cả publish và subscribe modes, embed timestamp và sequence number vào message payload.

4. **Implement CoAP client/server cho NON và CON modes**: Sử dụng `coap` component để tạo CoAP endpoints, implement handlers cho NON (non-confirmable) và CON (confirmable) message types với cả client và server roles, tích hợp timestamp tracking tương tự MQTT.

5. **Tạo configuration system cho hyperparameters**: Implement Kconfig.projbuild hoặc runtime configuration để điều chỉnh payload size (ví dụ: 64B, 128B, 256B, 512B, 1KB) và send frequency (ví dụ: 1Hz, 5Hz, 10Hz, 20Hz), cho phép chọn protocol mode và test scenario qua menuconfig hoặc runtime commands.

6. **Implement data logging và export mechanism**: Tạo CSV/JSON logger để ghi metrics vào SPIFFS/SD card hoặc gửi qua UART/HTTP, format data với timestamp, sequence number, protocol type, mode, payload size, frequency, latency, và packet status để phân tích với Wireshark captures trên PC.

## Further Considerations

1. **PC02 peer application**: Bạn cần viết Python/Node.js script trên PC02 để làm MQTT subscriber/publisher và CoAP client/server đối ngẫu với ESP32. Script này cũng cần timestamp tracking để tính end-to-end latency. Sử dụng paho-mqtt cho MQTT và aiocoap/CoAPthon cho CoAP?

2. **Wireshark analysis automation**: Có cần script Python sử dụng pyshark/scapy để tự động phân tích pcap files từ Wireshark và tính metrics, hay bạn sẽ phân tích thủ công?

3. **Test orchestration và scenarios**: Bạn muốn implement test runner tự động chạy tất cả combinations (3 MQTT QoS × 2 directions + 2 CoAP modes × 2 directions) × (N payload sizes) × (M frequencies), hay chạy manual từng test case một?

4. **Hotspot configuration trên PC01**: Bạn cần hướng dẫn setup PC01 hotspot với static IP cho ESP32, và cấu hình routing để PC02 có thể communicate với ESP32 qua PC01?
