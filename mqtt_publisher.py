#!/usr/bin/env python3
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scripts'))

from mqtt_peer import MQTTPeer
import time

if __name__ == '__main__':
    peer = MQTTPeer(
        broker_host='192.168.137.1',
        broker_port=1884,
        subscribe_topic='bench/esp32/data',
        publish_topic='bench/pc02/data',  # ✅ ESP32 nghe topic này
        qos=0,
        output_file=None
    )
    
    # Connect
    peer.client.connect(peer.broker_host, peer.broker_port, keepalive=60)
    peer.client.loop_start()
    time.sleep(1)
    
    # Gửi 600 packets @ 10 Hz
    print("\n" + "="*70)
    print("MQTT PUBLISHER TEST")
    print("="*70)
    print(f"Broker:   localhost:1884")
    print(f"Topic:    bench/pc02/data")
    print(f"Packets:  600 @ 10 Hz")
    print("="*70 + "\n")
    
    peer.send_packets(num_packets=600, payload_size=64, frequency=10)
    
    print("\n" + "="*70)
    print("Waiting 5 seconds before disconnect...")
    print("="*70)
    time.sleep(5)
    
    peer.client.loop_stop()
    peer.client.disconnect()
    print("✓ Disconnected\n")