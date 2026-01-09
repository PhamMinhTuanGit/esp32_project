idf_component_register(
    SRCS "mqtt_wrapper.c"
    INCLUDE_DIRS "include"
    REQUIRES esp_event mqtt lwip
)
