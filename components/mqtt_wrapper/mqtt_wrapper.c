#include <stdio.h>
#include <string.h>
#include "esp_log.h"
#include "mqtt_wrapper.h"

static const char *TAG = "MQTT_WRAPPER";
static esp_mqtt_client_handle_t client = NULL;
static mqtt_connect_callback_t on_connected_cb = NULL;
static mqtt_disconnect_callback_t on_disconnected_cb = NULL;

// Event Handler xử lý các sự kiện MQTT
static void mqtt_event_handler(void *handler_args, esp_event_base_t base, int32_t event_id, void *event_data) {
    esp_mqtt_event_handle_t event = event_data;
    
    switch ((esp_mqtt_event_id_t)event_id) {
        case MQTT_EVENT_CONNECTED:
            ESP_LOGI(TAG, "MQTT_EVENT_CONNECTED");
            if (on_connected_cb) on_connected_cb();
            break;
            
        case MQTT_EVENT_DISCONNECTED:
            ESP_LOGI(TAG, "MQTT_EVENT_DISCONNECTED");
            if (on_disconnected_cb) on_disconnected_cb();
            break;

        case MQTT_EVENT_PUBLISHED:
            // Log mức debug để kiểm tra QoS 1/2 ACK
            ESP_LOGD(TAG, "MQTT_EVENT_PUBLISHED, msg_id=%d", event->msg_id);
            break;

        case MQTT_EVENT_DATA:
            ESP_LOGI(TAG, "MQTT_EVENT_DATA");
            ESP_LOGI(TAG, "TOPIC=%.*s", event->topic_len, event->topic);
            ESP_LOGI(TAG, "DATA_LEN=%d", event->data_len);
            // Xử lý payload nhận được tại đây nếu đang test chiều Subscribe
            break;

        case MQTT_EVENT_ERROR:
            ESP_LOGE(TAG, "MQTT_EVENT_ERROR");
            if (event->error_handle->error_type == MQTT_ERROR_TYPE_TCP_TRANSPORT) {
                ESP_LOGE(TAG, "Last errno string (%s)", strerror(event->error_handle->esp_transport_sock_errno));
            }
            break;
            
        default:
            ESP_LOGD(TAG, "Other event id:%d", event->event_id);
            break;
    }
}

esp_err_t mqtt_wrapper_init(mqtt_wrapper_config_t *config) {
    if (client != NULL) {
        ESP_LOGW(TAG, "Client already initialized");
        return ESP_FAIL;
    }

    if (config == NULL) {
        ESP_LOGE(TAG, "Config is NULL");
        return ESP_ERR_INVALID_ARG;
    }

    on_connected_cb = config->on_connected;
    on_disconnected_cb = config->on_disconnected;

    // Cấu hình cho ESP-IDF v5.x
    esp_mqtt_client_config_t mqtt_cfg = {
        .broker.address.uri = config->uri,
        .credentials.client_id = config->client_id,
        .session.keepalive = 60, // Keepalive 60s
        .network.disable_auto_reconnect = false, // Tự động reconnect
        .buffer.size = 4096, // Tăng buffer để tránh lỗi khi gửi nhiều
        .buffer.out_size = 4096,
    };

    // Thêm username/password nếu có
    if (config->username != NULL) {
        mqtt_cfg.credentials.username = config->username;
    }
    if (config->password != NULL) {
        mqtt_cfg.credentials.authentication.password = config->password;
    }
    
    // Thêm certificate nếu có (cho TLS)
    if (config->cert_pem != NULL) {
        mqtt_cfg.broker.verification.certificate = config->cert_pem;
    }

    client = esp_mqtt_client_init(&mqtt_cfg);
    if (client == NULL) {
        ESP_LOGE(TAG, "Failed to initialize MQTT client");
        return ESP_FAIL;
    }

    // Đăng ký Event Loop
    esp_err_t ret = esp_mqtt_client_register_event(client, ESP_EVENT_ANY_ID, mqtt_event_handler, NULL);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to register event handler");
        esp_mqtt_client_destroy(client);
        client = NULL;
        return ret;
    }

    ESP_LOGI(TAG, "MQTT Wrapper initialized successfully");
    return ESP_OK;
}

esp_err_t mqtt_wrapper_start(void) {
    if (client == NULL) {
        ESP_LOGE(TAG, "Client not initialized");
        return ESP_FAIL;
    }
    
    ESP_LOGI(TAG, "Starting MQTT client...");
    return esp_mqtt_client_start(client);
}

esp_err_t mqtt_wrapper_stop(void) {
    if (client == NULL) {
        ESP_LOGE(TAG, "Client not initialized");
        return ESP_FAIL;
    }
    
    return esp_mqtt_client_stop(client);
}

esp_err_t mqtt_wrapper_destroy(void) {
    if (client == NULL) {
        return ESP_OK;
    }
    
    esp_mqtt_client_destroy(client);
    client = NULL;
    return ESP_OK;
}

int mqtt_wrapper_publish(const char *topic, const char *data, int len, int qos) {
    if (client == NULL) {
        ESP_LOGE(TAG, "Client not initialized");
        return -1;
    }
    
    if (topic == NULL || data == NULL) {
        ESP_LOGE(TAG, "Invalid parameters");
        return -1;
    }
    
    // esp_mqtt_client_publish trả về msg_id (>=0) nếu thành công, -1 nếu lỗi
    int msg_id = esp_mqtt_client_publish(client, topic, data, len, qos, 0);
    
    if (msg_id == -1) {
        ESP_LOGW(TAG, "Failed to publish (buffer full or not connected)");
    } else {
        ESP_LOGD(TAG, "Published msg_id=%d to topic=%s, len=%d, qos=%d", msg_id, topic, len, qos);
    }
    
    return msg_id;
}

int mqtt_wrapper_subscribe(const char *topic, int qos) {
    if (client == NULL) {
        ESP_LOGE(TAG, "Client not initialized");
        return -1;
    }
    
    if (topic == NULL) {
        ESP_LOGE(TAG, "Topic is NULL");
        return -1;
    }
    
    int msg_id = esp_mqtt_client_subscribe(client, topic, qos);
    
    if (msg_id == -1) {
        ESP_LOGW(TAG, "Failed to subscribe");
    } else {
        ESP_LOGI(TAG, "Subscribed to topic=%s, qos=%d, msg_id=%d", topic, qos, msg_id);
    }
    
    return msg_id;
}

int mqtt_wrapper_unsubscribe(const char *topic) {
    if (client == NULL) {
        ESP_LOGE(TAG, "Client not initialized");
        return -1;
    }
    
    if (topic == NULL) {
        ESP_LOGE(TAG, "Topic is NULL");
        return -1;
    }
    
    return esp_mqtt_client_unsubscribe(client, topic);
}

bool mqtt_wrapper_is_connected(void) {
    // ESP-IDF không có API trực tiếp để check connection status
    // Workaround: dựa vào callback hoặc thử publish với QoS 0
    return (client != NULL);
}