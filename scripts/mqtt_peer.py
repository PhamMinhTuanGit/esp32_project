#!/usr/bin/env python3
"""
MQTT Peer Application for PC02
Nhận messages từ ESP32, echo lại để đo RTT (Round-Trip Time)
Không cần sync clock - đo latency qua RTT
"""

import paho.mqtt.client as mqtt
import struct
import time
import argparse
import csv
import sys
from datetime import datetime
from collections import defaultdict

PAYLOAD_FORMAT = '<IQB'
PAYLOAD_SIZE_MIN = struct.calcsize(PAYLOAD_FORMAT)

class MQTTPeer:
    def __init__(self, broker_host, broker_port, subscribe_topic, publish_topic, 
                 qos, output_file, mode='rtt'):
        self.broker_host = broker_host
        self.broker_port = broker_port
        self.subscribe_topic = subscribe_topic
        self.publish_topic = publish_topic
        self.qos = qos
        self.output_file = output_file
        self.mode = mode  # 'rtt' hoặc 'one-way'
        
        # MQTT Client
        self.client = mqtt.Client(
            client_id="PC02_Peer", 
            clean_session=True,
            protocol=mqtt.MQTTv311
        )
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message
        self.client.on_disconnect = self.on_disconnect
        self.client.on_subscribe = self.on_subscribe
        
        self.stats = {
            'packets_received': 0,
            'packets_echoed': 0,
            'bytes_received': 0,
            'start_time': None,
            'last_seq': -1,
            'duplicate_count': 0,
            'out_of_order': 0,
            'clock_offset_sum': 0,
            'clock_offset_count': 0
        }
        
        # Track duplicates
        self.seen_seq_ids = set()
        self.seq_timestamps = {}  # seq_id -> receive time
        self.echo_times = {}      # seq_id -> echo send time (cho RTT)
        
        # CSV Writer
        self.csv_file = None
        self.csv_writer = None
        if self.output_file:
            self.csv_file = open(self.output_file, 'w', newline='')
            self.csv_writer = csv.writer(self.csv_file)
            
            if self.mode == 'rtt':
                # RTT mode: chờ echo lại
                self.csv_writer.writerow([
                    'timestamp_pc_unix',
                    'timestamp_pc_iso', 
                    'seq_id', 
                    'payload_size',
                    'is_duplicate',
                    'echoed'
                ])
            else:
                # One-way mode: ghi clock offset
                self.csv_writer.writerow([
                    'timestamp_pc_unix',
                    'timestamp_pc_iso', 
                    'seq_id', 
                    'timestamp_esp_us',
                    'timestamp_esp_iso',
                    'latency_us',
                    'latency_abs_us',
                    'clock_offset_us',
                    'payload_size',
                    'is_duplicate',
                    'echoed'
                ])
    
    def on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            print(f"✓ Connected to MQTT Broker: {self.broker_host}:{self.broker_port}")
            print(f"  Mode: {self.mode.upper()}")
            
            # Unsubscribe trước (clear retained)
            client.unsubscribe(self.subscribe_topic)
            time.sleep(0.1)
            
            print(f"✓ Subscribing to: {self.subscribe_topic} (QoS {self.qos})")
            client.subscribe(self.subscribe_topic, self.qos)
            
            self.stats['start_time'] = time.time()
            print(f"  PC02 Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]}")
        else:
            print(f"✗ Failed to connect, return code: {rc}")
            sys.exit(1)
    
    def on_disconnect(self, client, userdata, rc):
        if rc != 0:
            print(f"⚠ Unexpected disconnection. RC: {rc}")
    
    def on_subscribe(self, client, userdata, mid, granted_qos):
        """Callback khi subscribe thành công"""
        print(f"✓ Subscribe successful (msg_id={mid}, QoS={granted_qos})")
    
    def craft_payload(self, seq_id, timestamp_us=None, payload_size=64):
        """
        Craft payload giống với ESP32 format: <IQB> + padding
        - I (unsigned int): seq_id
        - Q (unsigned long long): timestamp_esp_us (microseconds)
        - B (unsigned char): dummy byte (0xAA)
        - padding: để đạt đến payload_size mong muốn
        
        Args:
            seq_id: sequence ID
            timestamp_us: timestamp in microseconds (default: current time)
            payload_size: desired payload size in bytes (default: 64)
        
        Returns:
            bytes: packed payload with padding
        """
        if timestamp_us is None:
            timestamp_us = int(time.time() * 1_000_000)
        
        # Pack header: seq_id (I), timestamp (Q), dummy (B)
        header = struct.pack(PAYLOAD_FORMAT, seq_id, timestamp_us, 0xAA)
        header_size = len(header)
        
        # Calculate padding needed
        if payload_size < header_size:
            payload_size = header_size
        
        padding_size = payload_size - header_size
        padding = b'\xAA' * padding_size
        
        # Combine header + padding
        payload = header + padding
        return payload
    
    def on_message(self, client, userdata, msg):
        """Callback khi nhận được message từ ESP32"""
        receive_time = time.time()
        receive_time_us = int(receive_time * 1_000_000)
        receive_time_iso = datetime.fromtimestamp(receive_time).strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
        
        payload = msg.payload
        payload_size = len(payload)
        
        try:
            if payload_size < PAYLOAD_SIZE_MIN:
                print(f"⚠ Invalid payload size: {payload_size} bytes")
                return
            
            seq_id, timestamp_esp_us, _ = struct.unpack_from(PAYLOAD_FORMAT, payload)
            
            # Convert ESP timestamp to ISO
            timestamp_esp_sec = timestamp_esp_us / 1_000_000.0
            timestamp_esp_iso = datetime.fromtimestamp(timestamp_esp_sec).strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
            
            # Check duplicate
            is_duplicate = seq_id in self.seen_seq_ids
            if is_duplicate:
                self.stats['duplicate_count'] += 1
                print(f"⚠ DUPLICATE: Seq={seq_id}")
                return
            
            self.seen_seq_ids.add(seq_id)
            self.seq_timestamps[seq_id] = receive_time
            
            self.stats['packets_received'] += 1
            self.stats['bytes_received'] += payload_size
            
            # Tính latency từ timestamp ESP32 trong payload
            latency_us = receive_time_us - timestamp_esp_us
            
            if latency_us < 0:
                # Clock offset detected (ESP nhanh hơn PC)
                clock_offset_us = abs(latency_us)
                self.stats['clock_offset_sum'] += clock_offset_us
                self.stats['clock_offset_count'] += 1
                
                if self.stats['clock_offset_count'] <= 10:  # Log đầu tiên 10
                    print(f"⚠ Clock offset: {clock_offset_us/1000:.2f}ms (ESP faster than PC)")
            
            # Check packet loss
            if self.stats['last_seq'] != -1:
                expected_seq = self.stats['last_seq'] + 1
                if seq_id < self.stats['last_seq']:
                    self.stats['out_of_order'] += 1
                    print(f"⚠ OUT-OF-ORDER: seq={seq_id}, last={self.stats['last_seq']}")
                elif seq_id != expected_seq:
                    lost = seq_id - expected_seq
                    print(f"⚠ PACKET LOSS: Expected {expected_seq}, got {seq_id} (Lost: {lost})")
            
            self.stats['last_seq'] = max(self.stats['last_seq'], seq_id)
            
            # Log mỗi 50 packets
            if self.stats['packets_received'] % 50 == 0:
                print(f"[{self.stats['packets_received']:6d}] "
                      f"Seq={seq_id:6d} | "
                      f"Size={payload_size:4d}B")
            
            # Echo lại message (cho RTT hoặc one-way)
            echoed = False
            if self.mode == 'rtt' or self.mode == 'one-way':
                try:
                    # Echo lại payload y nguyên để tính RTT
                    info = self.client.publish(
                        self.publish_topic, 
                        payload, 
                        qos=self.qos,
                        retain=False
                    )
                    self.stats['packets_echoed'] += 1
                    echoed = True
                    self.echo_times[seq_id] = time.time()  # Lưu thời gian echo
                except Exception as e:
                    print(f"✗ Failed to echo seq={seq_id}: {e}")
            
            # Ghi CSV
            if self.csv_writer:
                if self.mode == 'rtt':
                    # RTT mode: chỉ ghi basic info
                    self.csv_writer.writerow([
                        receive_time,
                        receive_time_iso,
                        seq_id,
                        payload_size,
                        is_duplicate,
                        echoed
                    ])
                else:
                    # One-way mode: ghi latency + offset
                    latency_abs_us = latency_us if latency_us >= 0 else 0
                    clock_offset_us = abs(latency_us) if latency_us < 0 else 0
                    
                    self.csv_writer.writerow([
                        receive_time,
                        receive_time_iso,
                        seq_id,
                        timestamp_esp_us,
                        timestamp_esp_iso,
                        latency_us,
                        latency_abs_us,
                        clock_offset_us,
                        payload_size,
                        is_duplicate,
                        echoed
                    ])
                
        except struct.error as e:
            print(f"✗ Failed to parse payload: {e}")
        except Exception as e:
            print(f"✗ Error: {e}")
            import traceback
            traceback.print_exc()
    
    def send_packets(self, num_packets=600, payload_size=64, frequency=10):
        """
        Gửi nhiều gói tin theo tần số định kỳ
        
        Args:
            num_packets: số gói tin cần gửi (default: 600)
            payload_size: kích thước payload (default: 64 bytes)
            frequency: tần số gửi (Hz) (default: 10 Hz)
        """
        print(f"\n[PUBLISHER] Starting to send {num_packets} packets")
        print(f"  Payload size: {payload_size} bytes")
        print(f"  Frequency: {frequency} Hz")
        print(f"  Duration: ~{num_packets/frequency:.1f} seconds\n")
        
        interval = 1.0 / frequency
        packets_sent = 0
        packets_failed = 0
        start_time = time.time()
        
        try:
            for seq_id in range(num_packets):
                # Tạo payload với timestamp hiện tại
                timestamp_us = int(time.time() * 1_000_000)
                payload = self.craft_payload(seq_id, timestamp_us, payload_size)
                
                # Gửi message
                result = self.client.publish(
                    self.publish_topic,
                    payload,
                    qos=self.qos,
                    retain=False
                )
                
                if result.rc == mqtt.MQTT_ERR_SUCCESS:
                    packets_sent += 1
                    
                    # Log mỗi 100 packets
                    if (seq_id + 1) % 100 == 0:
                        elapsed = time.time() - start_time
                        rate = packets_sent / elapsed
                        print(f"[TX] Sent {seq_id + 1:4d}/{num_packets} packets | "
                              f"Rate: {rate:.1f} pkt/s")
                else:
                    packets_failed += 1
                    print(f"✗ Failed to send seq={seq_id}, RC={result.rc}")
                
                # Delay để duy trì tần số
                time.sleep(interval)
        
        except KeyboardInterrupt:
            print(f"\n⚠ Publisher interrupted by user")
        except Exception as e:
            print(f"✗ Publisher error: {e}")
        
        # Print summary
        elapsed = time.time() - start_time
        print(f"\n[PUBLISHER SUMMARY]")
        print(f"  Packets Sent: {packets_sent}/{num_packets}")
        print(f"  Packets Failed: {packets_failed}")
        print(f"  Duration: {elapsed:.2f} seconds")
        print(f"  Actual Rate: {packets_sent/elapsed:.2f} pkt/s\n")

    def run(self):
        """Chạy MQTT peer"""
        try:
            print("=" * 70)
            print("MQTT Peer Application for PC02 (RTT/One-Way Mode)")
            print("=" * 70)
            print(f"Broker:          {self.broker_host}:{self.broker_port}")
            print(f"Subscribe Topic: {self.subscribe_topic}")
            print(f"Publish Topic:   {self.publish_topic}")
            print(f"QoS:             {self.qos}")
            print(f"Mode:            {self.mode.upper()}")
            print(f"Output File:     {self.output_file or 'None'}")
            print(f"PC Time:         {datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]}")
            print("=" * 70)
            print("Press Ctrl+C to stop\n")
            
            self.client.connect(self.broker_host, self.broker_port, keepalive=60)
            self.client.loop_forever()
            
        except KeyboardInterrupt:
            print("\n\n⚠ Interrupted by user")
            self.print_stats()
        except Exception as e:
            print(f"\n✗ Error: {e}")
            import traceback
            traceback.print_exc()
        finally:
            self.cleanup()
    
    def print_stats(self):
        """In thống kê"""
        print("\n" + "=" * 70)
        print("STATISTICS")
        print("=" * 70)
        print(f"Packets Received (unique): {self.stats['packets_received']}")
        print(f"Duplicate Packets:         {self.stats['duplicate_count']}")
        print(f"Out-of-Order Packets:      {self.stats['out_of_order']}")
        print(f"Packets Echoed:            {self.stats['packets_echoed']}")
        print(f"Bytes Received:            {self.stats['bytes_received']:,} bytes")
        
        # Clock offset analysis
        if self.stats['clock_offset_count'] > 0:
            avg_offset = self.stats['clock_offset_sum'] / self.stats['clock_offset_count']
            print(f"\n⚠ Clock Offset (ESP vs PC):")
            print(f"   Detected in {self.stats['clock_offset_count']} packets")
            print(f"   Average offset: {avg_offset/1000:.2f} ms")
            print(f"   → ESP32 is {avg_offset/1000:.2f}ms FASTER than PC02")
        
        # Packet Loss Analysis
        if self.stats['last_seq'] >= 0:
            expected = self.stats['last_seq'] + 1
            received = self.stats['packets_received']
            loss = expected - received
            loss_pct = (loss / expected) * 100 if expected > 0 else 0
            print(f"\nPacket Loss Analysis:")
            print(f"  Expected Seq Range: 0 - {self.stats['last_seq']}")
            print(f"  Expected Packets:   {expected}")
            print(f"  Received Packets:   {received}")
            print(f"  Lost Packets:       {loss} ({loss_pct:.2f}%)")
        
        if self.stats['start_time']:
            duration = time.time() - self.stats['start_time']
            print(f"\nDuration:         {duration:.2f} seconds")
            if duration > 0:
                pps = self.stats['packets_received'] / duration
                bps = (self.stats['bytes_received'] * 8) / duration
                print(f"Avg Packet Rate:  {pps:.2f} pkt/s")
                print(f"Avg Bit Rate:     {bps/1000:.2f} kbps")
        
        # Mode info
        print(f"\nMode: {self.mode.upper()}")
        if self.mode == 'rtt':
            print("Note: Use RTT measurements from Wireshark or device logs")
            print("      This script handles TX/RX for RTT calculation")
        else:
            print("Note: One-way latency with clock offset compensation")
        
        print("=" * 70)
    
    def cleanup(self):
        """Dọn dẹp"""
        print("\nCleaning up...")
        if self.csv_file:
            self.csv_file.close()
            print(f"✓ Saved results to: {self.output_file}")
        self.client.disconnect()
        print("✓ Disconnected")


def main():
    parser = argparse.ArgumentParser(
        description='MQTT Peer Application for ESP32 Benchmarking',
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    
    parser.add_argument('--broker', type=str, default='localhost',
                        help='MQTT broker hostname or IP')
    parser.add_argument('--port', type=int, default=1883,
                        help='MQTT broker port')
    parser.add_argument('--subscribe-topic', type=str, default='bench/esp32/data',
                        help='Topic to subscribe')
    parser.add_argument('--publish-topic', type=str, default='bench/pc02/echo',
                        help='Topic to publish (echo back)')
    parser.add_argument('--qos', type=int, choices=[0, 1, 2], default=0,
                        help='MQTT QoS level')
    parser.add_argument('--mode', type=str, choices=['rtt', 'one-way'], 
                        default='rtt',
                        help='Measurement mode: rtt (echo for RTT) or one-way (with offset)')
    parser.add_argument('--output', type=str, default='pc02_mqtt_results.csv',
                        help='Output CSV file')
    
    args = parser.parse_args()
    
    peer = MQTTPeer(
        broker_host=args.broker,
        broker_port=args.port,
        subscribe_topic=args.subscribe_topic,
        publish_topic=args.publish_topic,
        qos=args.qos,
        output_file=args.output,
        mode=args.mode
    )
    
    peer.run()


if __name__ == '__main__':
    main()