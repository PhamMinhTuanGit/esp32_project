#pragma once

#include "esp_err.h"
#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/**
 * @brief CoAP message types
 */
typedef enum {
    COAP_TYPE_CON = 0,  // Confirmable (yêu cầu ACK)
    COAP_TYPE_NON = 1,  // Non-confirmable (fire-and-forget)
    COAP_TYPE_ACK = 2,  // Acknowledgement
    COAP_TYPE_RST = 3   // Reset
} coap_msg_type_t;

/**
 * @brief CoAP methods
 */
typedef enum {
    COAP_METHOD_GET = 1,
    COAP_METHOD_POST = 2,
    COAP_METHOD_PUT = 3,
    COAP_METHOD_DELETE = 4
} coap_method_t;

/**
 * @brief Callback khi nhận được CoAP message
 * 
 * @param data Payload data
 * @param len Payload length
 * @param remote_addr Remote address (optional, can be NULL)
 */
typedef void (*coap_data_callback_t)(const uint8_t *data, size_t len, const char *remote_addr);

/**
 * @brief Callback khi CoAP client kết nối/sẵn sàng
 */
typedef void (*coap_ready_callback_t)(void);

/**
 * @brief Cấu trúc cấu hình cho CoAP Wrapper
 */
typedef struct {
    const char *server_uri;                 // URI server (coap://ip:port hoặc coaps://...)
    uint16_t server_port;                   // Port (mặc định 5683 cho CoAP, 5684 cho CoAPS)
    const char *resource_path;              // Resource path (vd: "benchmark", "test")
    coap_data_callback_t on_data_received;  // Callback khi nhận data
    coap_ready_callback_t on_ready;         // Callback khi ready
    bool enable_dtls;                       // Enable DTLS (CoAPS)
    const char *psk_key;                    // Pre-shared key (cho DTLS)
    const char *psk_identity;               // PSK identity
} coap_wrapper_config_t;

/**
 * @brief Khởi tạo CoAP Client/Server
 * 
 * @param config Con trỏ đến cấu trúc cấu hình
 * @return esp_err_t ESP_OK nếu thành công
 */
esp_err_t coap_wrapper_init(coap_wrapper_config_t *config);

/**
 * @brief Bắt đầu CoAP Client (kết nối)
 * 
 * @return esp_err_t ESP_OK nếu thành công
 */
esp_err_t coap_wrapper_start_client(void);

/**
 * @brief Bắt đầu CoAP Server (lắng nghe)
 * 
 * @param port Port để lắng nghe (mặc định 5683)
 * @return esp_err_t ESP_OK nếu thành công
 */
esp_err_t coap_wrapper_start_server(uint16_t port);

/**
 * @brief Dừng CoAP Client/Server
 * 
 * @return esp_err_t ESP_OK nếu thành công
 */
esp_err_t coap_wrapper_stop(void);

/**
 * @brief Gửi CoAP request (POST)
 * 
 * @param uri URI đích (coap://ip:port/path)
 * @param msg_type Message type (CON hoặc NON)
 * @param data Payload data
 * @param len Payload length
 * @return esp_err_t ESP_OK nếu thành công
 */
esp_err_t coap_wrapper_send_post(const char *uri, coap_msg_type_t msg_type, 
                                   const uint8_t *data, size_t len);

/**
 * @brief Gửi CoAP request (GET)
 * 
 * @param uri URI đích
 * @param msg_type Message type
 * @return esp_err_t ESP_OK nếu thành công
 */
esp_err_t coap_wrapper_send_get(const char *uri, coap_msg_type_t msg_type);

/**
 * @brief Xử lý CoAP I/O events (non-blocking)
 * Gọi function này trong event loop để xử lý incoming packets
 * 
 * @param timeout_ms Timeout trong milliseconds (mặc định 10ms)
 * @return esp_err_t ESP_OK nếu thành công
 */
esp_err_t coap_wrapper_process_io(uint32_t timeout_ms);

/**
 * @brief Kiểm tra trạng thái kết nối/ready
 * 
 * @return true nếu ready, false nếu không
 */
bool coap_wrapper_is_ready(void);

/**
 * @brief Hủy và giải phóng tài nguyên
 * 
 * @return esp_err_t ESP_OK nếu thành công
 */
esp_err_t coap_wrapper_destroy(void);

#ifdef __cplusplus
}
#endif