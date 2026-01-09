#include <stdio.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <sys/time.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/event_groups.h"
#include "esp_system.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_log.h"
#include "nvs_flash.h"
#include "esp_timer.h"
#include "esp_sntp.h"

// Include component wrappers
#include "mqtt_wrapper.h"
#include "coap_wrapper.h"

// =============================================================================
// CONFIGURATION
// =============================================================================

// --- Test Mode Selection ---
typedef enum {
    TEST_MODE_MQTT,     // Chạy MQTT benchmark
    TEST_MODE_COAP,     // Chạy CoAP benchmark
    TEST_MODE_ALL       // Chạy tất cả tests
} test_mode_t;

// --- Operation Mode ---
typedef enum {
    OP_MODE_SENDER,     // ESP32 gửi data (publisher/client)
    OP_MODE_RECEIVER    // ESP32 nhận data (subscriber/server)
} operation_mode_t;

#define CURRENT_TEST_MODE   TEST_MODE_MQTT  // Thay đổi ở đây
#define CURRENT_OP_MODE     OP_MODE_RECEIVER   // SENDER hoặc RECEIVER

// --- HYPERPARAMETERS ---
#define CONFIG_PAYLOAD_SIZE     64      // Kích thước payload (Bytes)
#define CONFIG_SEND_FREQ_HZ     10      // Tần số gửi (Hz)
#define CONFIG_MQTT_QOS         0       // QoS: 0, 1, 2
#define CONFIG_COAP_MSG_TYPE    COAP_TYPE_CON  // COAP_TYPE_NON hoặc COAP_TYPE_CON
#define CONFIG_TEST_DURATION_S  60      // Thời gian chạy (giây)

// --- WIFI CONFIG ---
#define WIFI_SSID      "ESP32-Test"  // PC01 Windows Hotspot
#define WIFI_PASS      "test1234"              // Hotspot password

// --- MQTT CONFIG ---
#define BROKER_URI "mqtt://192.168.137.1:1884"
#define USERNAME   NULL
#define PASSWORD   NULL
#define CERT_PEM   NULL
#define MQTT_TOPIC_TX   "bench/esp32/data"
#define MQTT_TOPIC_RX   "bench/pc02/data"

// --- COAP CONFIG ---
#define COAP_SERVER_URI     "coap://192.168.137.247:5683/benchmark"
#define COAP_SERVER_PORT    5683
#define COAP_MODE         false  // false = Client, true = Server   

// =============================================================================
// DATA STRUCTURE
// =============================================================================

typedef struct __attribute__((packed)) {
    uint32_t seq_id;
    int64_t timestamp_us;
    uint8_t dummy_data;
} bench_payload_t;

// =============================================================================
// GLOBAL VARIABLES
// =============================================================================

static const char *TAG = "BENCH_APP";
static EventGroupHandle_t s_wifi_event_group;
static EventGroupHandle_t s_mqtt_event_group;
static EventGroupHandle_t s_coap_event_group;

const int WIFI_CONNECTED_BIT = BIT0;
const int MQTT_CONNECTED_BIT = BIT0;
const int COAP_READY_BIT = BIT0;

static bool s_benchmark_running = false;
static uint32_t s_packets_sent = 0;
static uint32_t s_packets_received = 0;
static int64_t s_total_latency_us = 0;
static uint32_t s_latency_samples = 0;

// =============================================================================
// LATENCY METRICS
// =============================================================================

void record_latency(int64_t latency_us) {
    if (latency_us > 0) {
        s_total_latency_us += latency_us;
        s_latency_samples++;
    }
}

void print_latency_stats(void) {
    if (s_latency_samples > 0) {
        int64_t avg_latency = s_total_latency_us / s_latency_samples;
        ESP_LOGI(TAG, "Average Latency: %lld us", avg_latency);
        ESP_LOGI(TAG, "Total Samples: %lu", (unsigned long)s_latency_samples);
        ESP_LOGI(TAG, "Total Latency: %lld us", s_total_latency_us);
    } else {
        ESP_LOGW(TAG, "No latency samples collected");
    }
}

void reset_latency_stats(void) {
    s_total_latency_us = 0;
    s_latency_samples = 0;
}

// =============================================================================
// WIFI FUNCTIONS
// =============================================================================

static void wifi_event_handler(void* arg, esp_event_base_t event_base, 
                               int32_t event_id, void* event_data) {
    if (event_base == WIFI_EVENT && event_id == WIFI_EVENT_STA_START) {
        esp_wifi_connect();
    } else if (event_base == WIFI_EVENT && event_id == WIFI_EVENT_STA_DISCONNECTED) {
        esp_wifi_connect();
        xEventGroupClearBits(s_wifi_event_group, WIFI_CONNECTED_BIT);
        ESP_LOGI(TAG, "Retrying connect to AP");
    } else if (event_base == IP_EVENT && event_id == IP_EVENT_STA_GOT_IP) {
        ip_event_got_ip_t* event = (ip_event_got_ip_t*) event_data;
        ESP_LOGI(TAG, "Got IP:" IPSTR, IP2STR(&event->ip_info.ip));
        xEventGroupSetBits(s_wifi_event_group, WIFI_CONNECTED_BIT);
    }
}

void wifi_init_sta(void) {
    s_wifi_event_group = xEventGroupCreate();
    esp_netif_init();
    esp_event_loop_create_default();
    esp_netif_create_default_wifi_sta();
    
    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    esp_wifi_init(&cfg);
    
    esp_event_handler_instance_register(WIFI_EVENT, ESP_EVENT_ANY_ID, 
                                        &wifi_event_handler, NULL, NULL);
    esp_event_handler_instance_register(IP_EVENT, IP_EVENT_STA_GOT_IP, 
                                        &wifi_event_handler, NULL, NULL);
    
    wifi_config_t wifi_config = {
       .sta = {
           .ssid = WIFI_SSID,
           .password = WIFI_PASS,
           .threshold.authmode = WIFI_AUTH_WPA2_PSK
       },
    };
    
    esp_wifi_set_mode(WIFI_MODE_STA);
    esp_wifi_set_config(WIFI_IF_STA, &wifi_config);
    esp_wifi_start();
}

// =============================================================================
// TIME SYNC
// =============================================================================

static void time_sync_notification_cb(struct timeval *tv) {
    ESP_LOGI(TAG, "Time synchronized!");
}

void initialize_sntp(void) {
    ESP_LOGI(TAG, "Initializing SNTP (best-effort)");
    
    if (esp_sntp_enabled()) {
        esp_sntp_stop();
    }
    
    esp_sntp_setoperatingmode(SNTP_OPMODE_POLL);
    esp_sntp_setservername(0, "pool.ntp.org");
    sntp_set_time_sync_notification_cb(time_sync_notification_cb);
    esp_sntp_init();
    
    for (int i = 0; i < 5; i++) {
        if (sntp_get_sync_status() == SNTP_SYNC_STATUS_COMPLETED) {
            ESP_LOGI(TAG, "✓ Time synced");
            break;
        }
        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}

// =============================================================================
// MQTT CALLBACKS
// =============================================================================

void on_mqtt_connected(void) {
    ESP_LOGI(TAG, "MQTT Broker Connected!");
    xEventGroupSetBits(s_mqtt_event_group, MQTT_CONNECTED_BIT);
    
    // Subscribe nếu ở chế độ RECEIVER
    if (CURRENT_OP_MODE == OP_MODE_RECEIVER) {
        ESP_LOGI(TAG, "Subscribing to topic: %s", MQTT_TOPIC_RX);
        mqtt_wrapper_subscribe(MQTT_TOPIC_RX, CONFIG_MQTT_QOS);
        ESP_LOGI(TAG, "MQTT Receiver mode - waiting for messages...");
    }
}

void on_mqtt_disconnected(void) {
    ESP_LOGW(TAG, "MQTT Broker Disconnected!");
    xEventGroupClearBits(s_mqtt_event_group, MQTT_CONNECTED_BIT);
}

void on_mqtt_data_received(const char *topic, const uint8_t *data, size_t len) {
    ESP_LOGI(TAG, "MQTT data received: %zu bytes from topic: %s", len, topic);
    s_packets_received++;
    
    if (len >= sizeof(bench_payload_t)) {
        bench_payload_t *payload = (bench_payload_t *)data;
        int64_t rx_time = esp_timer_get_time();
        int64_t latency = rx_time - payload->timestamp_us;
        
        record_latency(latency);
        ESP_LOGI(TAG, "Seq=%lu, Latency=%lld us", 
                 (unsigned long)payload->seq_id, latency);
    }
}

void print_measurement_results(void) {
    // In kết quả đo lường
    ESP_LOGI(TAG, "");
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "   MEASUREMENT RESULTS");
    ESP_LOGI(TAG, "========================================");
    
    // Packet statistics
    ESP_LOGI(TAG, "[PACKETS]");
    ESP_LOGI(TAG, "  Sent:        %lu", (unsigned long)s_packets_sent);
    ESP_LOGI(TAG, "  Received:    %lu", (unsigned long)s_packets_received);
    
    // Packet loss
    if (s_packets_sent > 0) {
        uint32_t lost = s_packets_sent - s_packets_received;
        float loss_pct = (lost * 100.0) / s_packets_sent;
        ESP_LOGI(TAG, "  Lost:        %lu (%.2f%%)", (unsigned long)lost, loss_pct);
    }
    
    // Latency statistics
    if (s_latency_samples > 0) {
        int64_t avg_latency_us = s_total_latency_us / s_latency_samples;
        ESP_LOGI(TAG, "[LATENCY]");
        ESP_LOGI(TAG, "  Samples:     %lu", (unsigned long)s_latency_samples);
        ESP_LOGI(TAG, "  Avg:         %.3f ms", (float)avg_latency_us / 1000.0);
        ESP_LOGI(TAG, "  Total:       %lld us", s_total_latency_us);
    } else {
        ESP_LOGI(TAG, "[LATENCY]");
        ESP_LOGI(TAG, "  No data received");
    }
    
    ESP_LOGI(TAG, "========================================");
}

// =============================================================================
// COAP CALLBACKS
// =============================================================================

void on_coap_data_received(const uint8_t *data, size_t len, const char *remote_addr) {
    ESP_LOGI(TAG, "CoAP data received: %zu bytes from %s", len, remote_addr ? remote_addr : "unknown");
    s_packets_received++;
    
    if (len >= sizeof(bench_payload_t)) {
        bench_payload_t *payload = (bench_payload_t *)data;
        int64_t rx_time = esp_timer_get_time();
        int64_t latency = rx_time - payload->timestamp_us;
        
        record_latency(latency);
        ESP_LOGD(TAG, "Seq=%lu, Latency=%lld us", 
                 (unsigned long)payload->seq_id, latency);
    }
}

void on_coap_ready(void) {
    ESP_LOGI(TAG, "CoAP Ready!");
    xEventGroupSetBits(s_coap_event_group, COAP_READY_BIT);
}

// =============================================================================
// BENCHMARK TASKS
// =============================================================================

void coap_event_task(void *pvParameters) {
    ESP_LOGI(TAG, "CoAP event task started - processing incoming requests...");
    
    while (1) {
        // Process CoAP I/O (handle incoming packets)
        coap_wrapper_process_io(10);  // 10ms timeout
        vTaskDelay(pdMS_TO_TICKS(5));  // Yield to other tasks
    }
}

void mqtt_benchmark_task(void *pvParameters) {
    ESP_LOGI(TAG, "Waiting for MQTT connection...");
    EventBits_t bits = xEventGroupWaitBits(
        s_mqtt_event_group, MQTT_CONNECTED_BIT, pdFALSE, pdTRUE, pdMS_TO_TICKS(30000)
    );
    
    if (!(bits & MQTT_CONNECTED_BIT)) {
        ESP_LOGE(TAG, "MQTT connection timeout!");
        vTaskDelete(NULL);
        return;
    }

    ESP_LOGI(TAG, "");
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "Starting MQTT Benchmark");
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "Payload Size:  %d bytes", CONFIG_PAYLOAD_SIZE);
    ESP_LOGI(TAG, "Frequency:     %d Hz", CONFIG_SEND_FREQ_HZ);
    ESP_LOGI(TAG, "QoS:           %d", CONFIG_MQTT_QOS);
    ESP_LOGI(TAG, "Duration:      %d seconds", CONFIG_TEST_DURATION_S);
    ESP_LOGI(TAG, "========================================");

    size_t buffer_size = CONFIG_PAYLOAD_SIZE > sizeof(bench_payload_t) ? 
                         CONFIG_PAYLOAD_SIZE : sizeof(bench_payload_t);
    uint8_t *payload_buffer = malloc(buffer_size);
    if (!payload_buffer) {
        ESP_LOGE(TAG, "Failed to allocate payload buffer");
        vTaskDelete(NULL);
        return;
    }
    
    memset(payload_buffer, 0xAA, buffer_size);
    bench_payload_t *payload = (bench_payload_t *)payload_buffer;
    
    uint32_t seq_counter = 0;
    uint32_t fail_count = 0;
    TickType_t xLastWakeTime = xTaskGetTickCount();
    const TickType_t xFrequency = pdMS_TO_TICKS(1000 / CONFIG_SEND_FREQ_HZ);
    
    int64_t start_time = esp_timer_get_time();
    int64_t end_time = start_time + (CONFIG_TEST_DURATION_S * 1000000LL);

    s_benchmark_running = true;
    s_packets_sent = 0;

    while (esp_timer_get_time() < end_time && s_benchmark_running) {
        if (!mqtt_wrapper_is_connected()) {
            ESP_LOGW(TAG, "MQTT disconnected, waiting...");
            vTaskDelay(pdMS_TO_TICKS(1000));
            continue;
        }
        
        payload->seq_id = seq_counter;
        struct timeval tv_now;
        gettimeofday(&tv_now, NULL);
        payload->timestamp_us = (int64_t)tv_now.tv_sec * 1000000LL + (int64_t)tv_now.tv_usec;

        int msg_id = mqtt_wrapper_publish(MQTT_TOPIC_TX, (char*)payload_buffer, buffer_size, CONFIG_MQTT_QOS);
        
        if (msg_id == -1) {
            fail_count++;
            vTaskDelay(pdMS_TO_TICKS(50));
        } else {
            s_packets_sent++;
        }

        seq_counter++;
        if ((seq_counter % 100) == 0) {
            ESP_LOGI(TAG, "Progress: %lu packets sent", (unsigned long)s_packets_sent);
        }

        vTaskDelayUntil(&xLastWakeTime, xFrequency);
    }

    s_benchmark_running = false;
    ESP_LOGI(TAG, "");
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "MQTT Benchmark Completed!");
    ESP_LOGI(TAG, "Packets sent: %lu", (unsigned long)s_packets_sent);
    ESP_LOGI(TAG, "Failed: %lu", (unsigned long)fail_count);
    ESP_LOGI(TAG, "========================================");
    
    // Print measurement results
    print_measurement_results();
    
    free(payload_buffer);
    vTaskDelete(NULL);
}

void coap_benchmark_task(void *pvParameters) {
    ESP_LOGI(TAG, "Waiting for CoAP ready...");
    EventBits_t bits = xEventGroupWaitBits(
        s_coap_event_group, COAP_READY_BIT, pdFALSE, pdTRUE, pdMS_TO_TICKS(10000)
    );
    
    if (!(bits & COAP_READY_BIT)) {
        ESP_LOGE(TAG, "CoAP not ready!");
        vTaskDelete(NULL);
        return;
    }

    ESP_LOGI(TAG, "");
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "Starting CoAP Benchmark");
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "Server URI:    %s", COAP_SERVER_URI);
    ESP_LOGI(TAG, "Payload Size:  %d bytes", CONFIG_PAYLOAD_SIZE);
    ESP_LOGI(TAG, "Frequency:     %d Hz", CONFIG_SEND_FREQ_HZ);
    ESP_LOGI(TAG, "Message Type:  %s", CONFIG_COAP_MSG_TYPE == COAP_TYPE_CON ? "CON" : "NON");
    ESP_LOGI(TAG, "Duration:      %d seconds", CONFIG_TEST_DURATION_S);
    ESP_LOGI(TAG, "========================================");

    size_t buffer_size = CONFIG_PAYLOAD_SIZE > sizeof(bench_payload_t) ? 
                         CONFIG_PAYLOAD_SIZE : sizeof(bench_payload_t);
    uint8_t *payload_buffer = malloc(buffer_size);
    if (!payload_buffer) {
        ESP_LOGE(TAG, "Failed to allocate payload buffer");
        vTaskDelete(NULL);
        return;
    }
    
    memset(payload_buffer, 0xAA, buffer_size);
    bench_payload_t *payload = (bench_payload_t *)payload_buffer;
    
    uint32_t seq_counter = 0;
    uint32_t fail_count = 0;
    TickType_t xLastWakeTime = xTaskGetTickCount();
    const TickType_t xFrequency = pdMS_TO_TICKS(1000 / CONFIG_SEND_FREQ_HZ);
    
    int64_t start_time = esp_timer_get_time();
    int64_t end_time = start_time + (CONFIG_TEST_DURATION_S * 1000000LL);

    s_benchmark_running = true;
    s_packets_sent = 0;

    while (esp_timer_get_time() < end_time && s_benchmark_running) {
        payload->seq_id = seq_counter;
        struct timeval tv_now;
        gettimeofday(&tv_now, NULL);
        payload->timestamp_us = (int64_t)tv_now.tv_sec * 1000000LL + (int64_t)tv_now.tv_usec;

        esp_err_t ret = coap_wrapper_send_post(
            COAP_SERVER_URI,
            CONFIG_COAP_MSG_TYPE,
            payload_buffer,
            buffer_size
        );
        
        if (ret == ESP_OK) {
            s_packets_sent++;
        } else {
            fail_count++;
        }

        seq_counter++;
        if ((seq_counter % 100) == 0) {
            ESP_LOGI(TAG, "Progress: %lu packets sent", (unsigned long)s_packets_sent);
        }

        vTaskDelayUntil(&xLastWakeTime, xFrequency);
    }

    s_benchmark_running = false;
    ESP_LOGI(TAG, "");
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "CoAP Benchmark Completed!");
    ESP_LOGI(TAG, "Packets sent: %lu", (unsigned long)s_packets_sent);
    ESP_LOGI(TAG, "Failed: %lu", (unsigned long)fail_count);
    print_latency_stats();
    ESP_LOGI(TAG, "========================================");
    
    free(payload_buffer);
    vTaskDelete(NULL);
}

// =============================================================================
// MAIN
// =============================================================================

void app_main(void) {
    ESP_LOGI(TAG, "");
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "  ESP32 IoT Protocol Benchmark");
    ESP_LOGI(TAG, "  Mode: %s | Operation: %s", 
             CURRENT_TEST_MODE == TEST_MODE_MQTT ? "MQTT" : "CoAP",
             CURRENT_OP_MODE == OP_MODE_SENDER ? "SENDER" : "RECEIVER");
    ESP_LOGI(TAG, "========================================");

    // Init NVS
    esp_err_t ret = nvs_flash_init();
    if (ret == ESP_ERR_NVS_NO_FREE_PAGES || ret == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ret = nvs_flash_init();
    }
    ESP_ERROR_CHECK(ret);

    // Connect WiFi
    ESP_LOGI(TAG, "Connecting to WiFi: %s", WIFI_SSID);
    wifi_init_sta();
    xEventGroupWaitBits(s_wifi_event_group, WIFI_CONNECTED_BIT, pdFALSE, pdTRUE, portMAX_DELAY);
    ESP_LOGI(TAG, "✓ WiFi connected!");

    // Time sync
    initialize_sntp();
    vTaskDelay(pdMS_TO_TICKS(2000));

    // Run benchmark based on test mode and operation mode
    switch (CURRENT_TEST_MODE) {
        case TEST_MODE_MQTT: {
            ESP_LOGI(TAG, "Test Mode: MQTT");
            
            s_mqtt_event_group = xEventGroupCreate();
            mqtt_wrapper_config_t mqtt_config = {
               .uri = BROKER_URI,
               .username = USERNAME,
               .password = PASSWORD,
               .client_id = "ESP32_Bench",
               .cert_pem = CERT_PEM,
               .on_connected = on_mqtt_connected,
               .on_disconnected = on_mqtt_disconnected
            };

            ESP_ERROR_CHECK(mqtt_wrapper_init(&mqtt_config));
            ESP_ERROR_CHECK(mqtt_wrapper_start());
            
            if (CURRENT_OP_MODE == OP_MODE_SENDER) {
                // ESP32 gửi data (publisher)
                xTaskCreatePinnedToCore(mqtt_benchmark_task, "mqtt_bench", 8192, NULL, 5, NULL, 1);
            }
            // Receiver mode: subscription sẽ được thực hiện trong on_mqtt_connected callback
            break;
        }

        case TEST_MODE_COAP: {
            ESP_LOGI(TAG, "Test Mode: CoAP");
            
            s_coap_event_group = xEventGroupCreate();
            coap_wrapper_config_t coap_config = {
                .server_uri = COAP_SERVER_URI,
                .server_port = COAP_SERVER_PORT,
                .resource_path = "benchmark",
                .on_data_received = on_coap_data_received,
                .on_ready = on_coap_ready,
                .enable_dtls = false,
                .psk_key = NULL,
                .psk_identity = NULL
            };

            ESP_ERROR_CHECK(coap_wrapper_init(&coap_config));
            
            if (CURRENT_OP_MODE == OP_MODE_SENDER) {
                // ESP32 gửi data (client)
                ESP_ERROR_CHECK(coap_wrapper_start_client());
                xTaskCreatePinnedToCore(coap_benchmark_task, "coap_bench", 8192, NULL, 5, NULL, 1);
            } else {
                // ESP32 nhận data (server)
                ESP_LOGI(TAG, "Starting CoAP server on port %d", COAP_SERVER_PORT);
                ESP_ERROR_CHECK(coap_wrapper_start_server(COAP_SERVER_PORT));
                xTaskCreatePinnedToCore(coap_event_task, "coap_event", 4096, NULL, 5, NULL, 1);
                ESP_LOGI(TAG, "CoAP Server mode - waiting for requests...");
            }
            break;
        }

        case TEST_MODE_ALL:
            ESP_LOGW(TAG, "Test ALL not implemented yet!");
            break;

        default:
            ESP_LOGE(TAG, "Unknown test mode!");
            break;
    }
}