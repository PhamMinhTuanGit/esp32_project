#include <stdio.h>
#include <string.h>
#include <netdb.h>
#include "esp_log.h"
#include "esp_event.h"
#include "coap_wrapper.h"
#include "coap3/coap.h"

static const char *TAG = "COAP_WRAPPER";

// Static variables
static coap_context_t *s_coap_ctx = NULL;
static coap_session_t *s_coap_session = NULL;
static coap_wrapper_config_t s_config = {0};
static bool s_is_ready = false;
static bool s_is_server = false;

/**
 * @brief CoAP response handler (cho client)
 */
static coap_response_t coap_response_handler(coap_session_t *session,
                                             const coap_pdu_t *sent,
                                             const coap_pdu_t *received,
                                             const coap_mid_t mid)
{
    size_t len;
    const uint8_t *data;
    
    if (received == NULL) {
        ESP_LOGW(TAG, "No response received");
        return COAP_RESPONSE_OK;
    }
    
    coap_pdu_code_t code = coap_pdu_get_code(received);
    ESP_LOGI(TAG, "Response code: %d.%02d", 
             COAP_RESPONSE_CLASS(code), code & 0x1F);
    
    // Get payload
    if (coap_get_data(received, &len, &data)) {
        ESP_LOGD(TAG, "Received %zu bytes", len);
        
        if (s_config.on_data_received) {
            s_config.on_data_received(data, len, NULL);
        }
    }
    
    return COAP_RESPONSE_OK;
}

/**
 * @brief CoAP request handler (cho server)
 */
static void coap_request_handler(coap_resource_t *resource,
                                coap_session_t *session,
                                const coap_pdu_t *request,
                                const coap_string_t *query,
                                coap_pdu_t *response)
{
    size_t len;
    const uint8_t *data;
    
    coap_pdu_code_t req_code = coap_pdu_get_code(request);
    ESP_LOGD(TAG, "Request method: %d", req_code);
    
    // Get payload from request
    if (coap_get_data(request, &len, &data)) {
        ESP_LOGI(TAG, "Received POST with %zu bytes", len);
        
        // Get remote address
        const coap_address_t *remote_addr = coap_session_get_addr_remote(session);
        char addr_str[64] = {0};
        if (remote_addr) {
            // Format address (IPv4/IPv6)
            snprintf(addr_str, sizeof(addr_str), "remote");
        }
        
        // Call callback
        if (s_config.on_data_received) {
            s_config.on_data_received(data, len, addr_str);
        }
        
        // Send response
        coap_pdu_set_code(response, COAP_RESPONSE_CODE_CONTENT);
        const char *resp_msg = "OK";
        coap_add_data(response, strlen(resp_msg), (const uint8_t *)resp_msg);
    } else {
        // No payload
        coap_pdu_set_code(response, COAP_RESPONSE_CODE_BAD_REQUEST);
    }
}



esp_err_t coap_wrapper_init(coap_wrapper_config_t *config)
{
    if (s_coap_ctx != NULL) {
        ESP_LOGW(TAG, "Already initialized");
        return ESP_FAIL;
    }
    
    if (config == NULL) {
        ESP_LOGE(TAG, "Config is NULL");
        return ESP_ERR_INVALID_ARG;
    }
    
    // Copy config
    memcpy(&s_config, config, sizeof(coap_wrapper_config_t));
    
    // Set log level
    coap_set_log_level(LOG_WARNING);
    
    ESP_LOGI(TAG, "CoAP wrapper initialized");
    return ESP_OK;
}

esp_err_t coap_wrapper_start_client(void)
{
    if (s_coap_ctx != NULL) {
        ESP_LOGW(TAG, "Already started");
        return ESP_FAIL;
    }
    
    ESP_LOGI(TAG, "Starting CoAP client...");
    
    // Create context
    s_coap_ctx = coap_new_context(NULL);
    if (!s_coap_ctx) {
        ESP_LOGE(TAG, "Failed to create CoAP context");
        return ESP_FAIL;
    }
    
    // Register response handler
    coap_register_response_handler(s_coap_ctx, coap_response_handler);
    
    s_is_ready = true;
    s_is_server = false;
    
    if (s_config.on_ready) {
        s_config.on_ready();
    }
    
    ESP_LOGI(TAG, "CoAP client started");
    return ESP_OK;
}

esp_err_t coap_wrapper_start_server(uint16_t port)
{
    if (s_coap_ctx != NULL) {
        ESP_LOGW(TAG, "Already started");
        return ESP_FAIL;
    }
    
    ESP_LOGI(TAG, "Starting CoAP server on port %d...", port);
    
    // Create address
    coap_address_t server_addr;
    coap_address_init(&server_addr);
    server_addr.addr.sin.sin_family = AF_INET;
    server_addr.addr.sin.sin_port = htons(port);
    server_addr.addr.sin.sin_addr.s_addr = INADDR_ANY;
    
    // Create context
    s_coap_ctx = coap_new_context(NULL);
    if (!s_coap_ctx) {
        ESP_LOGE(TAG, "Failed to create CoAP context");
        return ESP_FAIL;
    }
    
    // Create endpoint
    coap_endpoint_t *endpoint = coap_new_endpoint(s_coap_ctx, &server_addr, COAP_PROTO_UDP);
    if (!endpoint) {
        ESP_LOGE(TAG, "Failed to create endpoint");
        coap_free_context(s_coap_ctx);
        s_coap_ctx = NULL;
        return ESP_FAIL;
    }
    
    // Create resource
    coap_str_const_t *resource_name = coap_make_str_const(
        s_config.resource_path ? s_config.resource_path : "benchmark"
    );
    
    coap_resource_t *resource = coap_resource_init(resource_name, 0);
    if (!resource) {
        ESP_LOGE(TAG, "Failed to create resource");
        coap_free_context(s_coap_ctx);
        s_coap_ctx = NULL;
        return ESP_FAIL;
    }
    
    // Register handlers
    coap_register_request_handler(resource, COAP_REQUEST_POST, coap_request_handler);
    coap_register_request_handler(resource, COAP_REQUEST_GET, coap_request_handler);
    
    coap_add_resource(s_coap_ctx, resource);
    
    s_is_ready = true;
    s_is_server = true;
    
    if (s_config.on_ready) {
        s_config.on_ready();
    }
    
    ESP_LOGI(TAG, "CoAP server started on port %d", port);
    return ESP_OK;
}

esp_err_t coap_wrapper_send_post(const char *uri, coap_msg_type_t msg_type,
                                   const uint8_t *data, size_t len)
{
    if (!s_is_ready || s_coap_ctx == NULL) {
        ESP_LOGE(TAG, "CoAP not ready");
        return ESP_FAIL;
    }
    
    if (s_is_server) {
        ESP_LOGE(TAG, "Cannot send from server mode");
        return ESP_FAIL;
    }
    
    ESP_LOGI(TAG, "Sending POST to %s (len=%zu)", uri, len);
    
    // Parse URI
    coap_uri_t coap_uri;
    if (coap_split_uri((const uint8_t *)uri, strlen(uri), &coap_uri) < 0) {
        ESP_LOGE(TAG, "Invalid URI: %s", uri);
        return ESP_FAIL;
    }
    
    // Extract host string (null-terminated)
    char host_str[64] = {0};
    size_t host_len = coap_uri.host.length < (sizeof(host_str) - 1) ? 
                      coap_uri.host.length : (sizeof(host_str) - 1);
    memcpy(host_str, coap_uri.host.s, host_len);
    host_str[host_len] = '\0';
    
    ESP_LOGI(TAG, "Parsed: host=%s, port=%d", host_str, coap_uri.port);
    
    // Resolve address
    coap_address_t dst_addr;
    coap_address_init(&dst_addr);
    dst_addr.addr.sin.sin_family = AF_INET;
    dst_addr.addr.sin.sin_port = htons(coap_uri.port);
    
    // Convert IP string to binary
    if (inet_pton(AF_INET, host_str, &dst_addr.addr.sin.sin_addr) != 1) {
        ESP_LOGE(TAG, "Failed to parse IP address: %s", host_str);
        
        // Try resolve hostname (DNS lookup)
        struct addrinfo hints, *res;
        memset(&hints, 0, sizeof(hints));
        hints.ai_family = AF_INET;
        hints.ai_socktype = SOCK_DGRAM;
        
        int ret = getaddrinfo(host_str, NULL, &hints, &res);
        if (ret != 0) {
            ESP_LOGE(TAG, "DNS lookup failed for %s: %d", host_str, ret);
            return ESP_FAIL;
        }
        
        struct sockaddr_in *ipv4 = (struct sockaddr_in *)res->ai_addr;
        memcpy(&dst_addr.addr.sin.sin_addr, &ipv4->sin_addr, sizeof(struct in_addr));
        freeaddrinfo(res);
    }
    
    // Log resolved address
    char addr_str[INET_ADDRSTRLEN];
    inet_ntop(AF_INET, &dst_addr.addr.sin.sin_addr, addr_str, sizeof(addr_str));
    ESP_LOGI(TAG, "Resolved address: %s:%d", addr_str, ntohs(dst_addr.addr.sin.sin_port));
    
    // Create session if not exists OR if address changed
    if (s_coap_session == NULL) {
        ESP_LOGI(TAG, "Creating CoAP session...");
        s_coap_session = coap_new_client_session(s_coap_ctx, NULL, &dst_addr, COAP_PROTO_UDP);
        if (!s_coap_session) {
            ESP_LOGE(TAG, "Failed to create session");
            return ESP_FAIL;
        }
        ESP_LOGI(TAG, "✓ Session created");
    }
    
    // Create PDU
    coap_pdu_t *pdu = coap_new_pdu(
        msg_type == COAP_TYPE_CON ? COAP_MESSAGE_CON : COAP_MESSAGE_NON,
        COAP_REQUEST_CODE_POST,
        s_coap_session
    );
    
    if (!pdu) {
        ESP_LOGE(TAG, "Failed to create PDU");
        return ESP_FAIL;
    }
    
    // Add URI path option
    if (coap_uri.path.length > 0) {
        coap_add_option(pdu, COAP_OPTION_URI_PATH, coap_uri.path.length, coap_uri.path.s);
    }
    
    // Add payload
    if (!coap_add_data(pdu, len, data)) {
        ESP_LOGE(TAG, "Failed to add payload");
        coap_delete_pdu(pdu);
        return ESP_FAIL;
    }
    
    // Send
    coap_mid_t mid = coap_send(s_coap_session, pdu);
    if (mid == COAP_INVALID_MID) {
        ESP_LOGE(TAG, "Failed to send PDU");
        return ESP_FAIL;
    }
    
    ESP_LOGD(TAG, "✓ Sent (mid=%d)", mid);
    
    // Process I/O (non-blocking)
    coap_io_process(s_coap_ctx, 10);
    
    return ESP_OK;
}

esp_err_t coap_wrapper_send_get(const char *uri, coap_msg_type_t msg_type)
{
    // Similar to send_post but with GET method
    ESP_LOGW(TAG, "GET not implemented yet");
    return ESP_ERR_NOT_SUPPORTED;
}

bool coap_wrapper_is_ready(void)
{
    return s_is_ready;
}

esp_err_t coap_wrapper_stop(void)
{
    if (s_coap_ctx == NULL) {
        return ESP_OK;
    }
    
    ESP_LOGI(TAG, "Stopping CoAP...");
    
    if (s_coap_session) {
        coap_session_release(s_coap_session);
        s_coap_session = NULL;
    }
    
    coap_free_context(s_coap_ctx);
    s_coap_ctx = NULL;
    s_is_ready = false;
    
    ESP_LOGI(TAG, "CoAP stopped");
    return ESP_OK;
}

esp_err_t coap_wrapper_process_io(uint32_t timeout_ms)
{
    if (s_coap_ctx == NULL) {
        return ESP_FAIL;
    }
    
    coap_io_process(s_coap_ctx, timeout_ms);
    return ESP_OK;
}

esp_err_t coap_wrapper_destroy(void)
{
    return coap_wrapper_stop();
}