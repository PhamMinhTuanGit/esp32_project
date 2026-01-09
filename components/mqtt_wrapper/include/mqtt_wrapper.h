#pragma once

#include "esp_err.h"
#include "mqtt_client.h"
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

/**
 * @brief Callback khi MQTT kết nối thành công
 */
typedef void (*mqtt_connect_callback_t)(void);

/**
 * @brief Callback khi MQTT mất kết nối
 */
typedef void (*mqtt_disconnect_callback_t)(void);

/**
 * @brief Cấu trúc cấu hình cho MQTT Wrapper
 */
typedef struct {
    const char *uri;                                    // URI broker (mqtt://ip:port hoặc mqtts://...)
    const char *username;                               // Username (NULL nếu không cần)
    const char *password;                               // Password (NULL nếu không cần)
    const char *client_id;                              // Client ID định danh thiết bị
    const char *cert_pem;                               // Certificate PEM cho TLS (NULL nếu TCP)
    mqtt_connect_callback_t on_connected;               // Callback khi kết nối
    mqtt_disconnect_callback_t on_disconnected;         // Callback khi mất kết nối
} mqtt_wrapper_config_t;

/**
 * @brief Khởi tạo MQTT Client với cấu hình
 * 
 * @param config Con trỏ đến cấu trúc cấu hình
 * @return esp_err_t ESP_OK nếu thành công
 */
esp_err_t mqtt_wrapper_init(mqtt_wrapper_config_t *config);

/**
 * @brief Bắt đầu MQTT Client (kết nối đến broker)
 * 
 * @return esp_err_t ESP_OK nếu thành công
 */
esp_err_t mqtt_wrapper_start(void);

/**
 * @brief Dừng MQTT Client
 * 
 * @return esp_err_t ESP_OK nếu thành công
 */
esp_err_t mqtt_wrapper_stop(void);

/**
 * @brief Hủy MQTT Client và giải phóng tài nguyên
 * 
 * @return esp_err_t ESP_OK nếu thành công
 */
esp_err_t mqtt_wrapper_destroy(void);

/**
 * @brief Gửi dữ liệu (Publish) lên MQTT broker
 * 
 * @param topic Topic để gửi
 * @param data Con trỏ tới dữ liệu payload
 * @param len Độ dài dữ liệu (bytes)
 * @param qos Mức QoS (0, 1, 2)
 * @return int Message ID (>=0) nếu thành công, -1 nếu thất bại
 */
int mqtt_wrapper_publish(const char *topic, const char *data, int len, int qos);

/**
 * @brief Đăng ký nhận tin từ topic (Subscribe)
 * 
 * @param topic Topic để subscribe
 * @param qos Mức QoS (0, 1, 2)
 * @return int Message ID (>=0) nếu thành công, -1 nếu thất bại
 */
int mqtt_wrapper_subscribe(const char *topic, int qos);

/**
 * @brief Hủy đăng ký nhận tin từ topic (Unsubscribe)
 * 
 * @param topic Topic để unsubscribe
 * @return int Message ID (>=0) nếu thành công, -1 nếu thất bại
 */
int mqtt_wrapper_unsubscribe(const char *topic);

/**
 * @brief Kiểm tra trạng thái kết nối
 * 
 * @return true nếu đang kết nối, false nếu không
 */
bool mqtt_wrapper_is_connected(void);

#ifdef __cplusplus
}
#endif