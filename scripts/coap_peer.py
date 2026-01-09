#!/usr/bin/env python3
"""
CoAP Peer Application for PC02
Chạy CoAP server để nhận từ ESP32, hoặc client để gửi đến ESP32
"""

import asyncio
import argparse
import csv
import sys
from datetime import datetime
import struct
from pathlib import Path
import time
try:
    import aiocoap
    import aiocoap.resource as resource
except ImportError:
    print("✗ aiocoap not installed!")
    print("Install with: pip install aiocoap")
    sys.exit(1)

PAYLOAD_FORMAT = '<IQB'
PAYLOAD_SIZE_MIN = struct.calcsize(PAYLOAD_FORMAT)

class CoAPPeer:
    def __init__(self, mode='server', server_port=5683, client_uri=None, 
                 resource_path='benchmark', output_file=None, msg_type='non'):
        self.mode = mode
        self.server_port = server_port
        self.client_uri = client_uri
        self.resource_path = resource_path
        self.output_file = output_file
        self.msg_type = msg_type
        
        self.stats = {
            'packets_received': 0,
            'packets_sent': 0,
            'bytes_received': 0,
            'bytes_sent': 0,
            'start_time': None,
            'last_seq': -1,
            'duplicate_count': 0,
        }
        
        self.seen_seq_ids = set()
        
        # CSV Writer
        self.csv_file = None
        self.csv_writer = None
        if self.output_file:
            self.csv_file = open(self.output_file, 'w', newline='')
            self.csv_writer = csv.writer(self.csv_file)
            self.csv_writer.writerow([
                'timestamp_pc_unix',
                'timestamp_pc_iso',
                'seq_id',
                'timestamp_esp_us',
                'timestamp_esp_iso',
                'latency_us',
                'payload_size',
                'is_duplicate',
                'direction'
            ])
    
    async def handle_post(self, request):
        """Handle CoAP POST request từ ESP32"""
        payload = request.payload
        payload_size = len(payload)
        
        # Record receive time
        receive_time = time.time()
        receive_time_iso = datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
        
        try:
            if payload_size < PAYLOAD_SIZE_MIN:
                print(f"⚠ Invalid payload size: {payload_size}")
                return aiocoap.Message(code=aiocoap.BAD_REQUEST)
            
            # Parse payload
            seq_id, timestamp_esp_us, dummy = struct.unpack_from(PAYLOAD_FORMAT, payload)
            
            # NOTE: timestamp_esp_us is esp_timer_get_time() from ESP32 (microseconds since boot)
            # NOT Unix timestamp, so cannot calculate one-way latency
            # Only use for packet loss detection and ordering
            timestamp_esp_iso = f"ESP_TIME:{timestamp_esp_us}us"
            
            # Check duplicate
            is_duplicate = seq_id in self.seen_seq_ids
            if is_duplicate:
                self.stats['duplicate_count'] += 1
                print(f"⚠ DUPLICATE: Seq={seq_id}")
            else:
                self.seen_seq_ids.add(seq_id)
                self.stats['packets_received'] += 1
                self.stats['bytes_received'] += payload_size
            
            # Calculate server processing latency (time to generate response)
            # This measures response time from receiving request to sending response
            response_time = time.time()
            latency_us = int((response_time - receive_time) * 1_000_000)
            
            # Check packet loss
            if self.stats['last_seq'] != -1:
                expected_seq = self.stats['last_seq'] + 1
                if seq_id != expected_seq and not is_duplicate:
                    lost = seq_id - expected_seq
                    print(f"⚠ PACKET LOSS: Expected {expected_seq}, got {seq_id} (Lost: {lost})")
            
            self.stats['last_seq'] = max(self.stats['last_seq'], seq_id)
            
            # Log server processing latency
            if self.stats['packets_received'] % 50 == 0:
                print(f"[{self.stats['packets_received']:6d}] "
                      f"Seq={seq_id:6d} | "
                      f"Latency={latency_us:6.2f}us | "
                      f"Size={payload_size:4d}B")
            
            # Ghi CSV
            if self.csv_writer and not is_duplicate:
                self.csv_writer.writerow([
                    receive_time,
                    receive_time_iso,
                    seq_id,
                    timestamp_esp_us,
                    timestamp_esp_iso,
                    latency_us,  # Server processing latency
                    payload_size,
                    is_duplicate,
                    'RX'
                ])
            
            # Respond
            return aiocoap.Message(code=aiocoap.CONTENT, payload=b"OK")
            
        except struct.error as e:
            print(f"✗ Failed to parse payload: {e}")
            return aiocoap.Message(code=aiocoap.BAD_REQUEST)
        except Exception as e:
            print(f"✗ Error: {e}")
            import traceback
            traceback.print_exc()
            return aiocoap.Message(code=aiocoap.INTERNAL_SERVER_ERROR)
    
    async def run_server(self):
        """Chạy CoAP server"""
        print(f"\n{'='*70}")
        print(f"CoAP Server (Receiver)")
        print(f"{'='*70}")
        print(f"Listening on: coap://[::]:{self.server_port}/{self.resource_path}")
        print(f"Output File:  {self.output_file or 'None'}")
        print(f"PC Time:      {datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]}")
        print(f"{'='*70}")
        print("Press Ctrl+C to stop\n")
        
        try:
            self.stats['start_time'] = datetime.now().timestamp()
            
            # Tạo root resource
            root = resource.Site()
            
            # Tạo custom resource handler
            class BenchmarkResource(resource.Resource):
                def __init__(self, handler):
                    super().__init__()
                    self.handler = handler
                
                async def render_post(self, request):
                    return await self.handler(request)
            
            # Add resource
            root.add_resource([self.resource_path], BenchmarkResource(self.handle_post))
            
            # Bind to specific IP address (Mac's IP in hotspot network)
            import socket
            local_ip = "192.168.137.247"  # Mac's IP in Windows hotspot network
            
            print(f"Binding to {local_ip}:{self.server_port}")
            
            # Create context with specific IP address
            protocol = await aiocoap.Context.create_server_context(root, bind=(local_ip, self.server_port))
            
            # Chạy forever
            await asyncio.get_running_loop().create_future()
            
        except KeyboardInterrupt:
            print("\n\n⚠ Interrupted by user")
            self.print_stats()
        except Exception as e:
            print(f"\n✗ Error: {e}")
            import traceback
            traceback.print_exc()
        finally:
            self.cleanup()
    
    async def run_client(self, duration_sec=60, freq_hz=10, payload_size=64):
        """Chạy CoAP client - gửi đến ESP32"""
        print(f"\n{'='*70}")
        print(f"CoAP Client (Sender)")
        print(f"{'='*70}")
        print(f"Target URI:   {self.client_uri}")
        print(f"Message Type: {self.msg_type.upper()}")
        print(f"Payload Size: {payload_size} bytes")
        print(f"Frequency:    {freq_hz} Hz")
        print(f"Duration:     {duration_sec} s")
        print(f"Output File:  {self.output_file or 'None'}")
        print(f"PC Time:      {datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]}")
        print(f"{'='*70}")
        print("Press Ctrl+C to stop\n")
        
        try:
            self.stats['start_time'] = datetime.now().timestamp()
            
            # Tạo context
            protocol = await aiocoap.Context.create_client_context()
            
            # Tạo payload buffer
            payload_buffer = bytearray(payload_size)
            payload_buffer[:] = b'\xAA' * payload_size
            
            # Gửi packets
            seq_id = 0
            interval = 1.0 / freq_hz
            end_time = datetime.now().timestamp() + duration_sec
            
            while datetime.now().timestamp() < end_time:
                tx_time = datetime.now().timestamp()
                tx_time_iso = datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
                
                # Update seq_id và timestamp
                timestamp_us = int(tx_time * 1_000_000)
                struct.pack_into('<IQ', payload_buffer, 0, seq_id, timestamp_us)
                
                # Tạo request
                request = aiocoap.Message(
                    code=aiocoap.POST,
                    payload=bytes(payload_buffer),
                    uri=self.client_uri
                )
                
                # Set message type
                if self.msg_type.lower() == 'con':
                    request.mtype = aiocoap.CON
                else:
                    request.mtype = aiocoap.NON
                
                try:
                    # Record send time
                    send_time = time.time()
                    
                    # Send request and wait for response
                    response = await asyncio.wait_for(
                        protocol.request(request).response,
                        timeout=2.0
                    )
                    
                    # Calculate RTT
                    rtt_us = int((time.time() - send_time) * 1_000_000)
                    
                    self.stats['packets_sent'] += 1
                    self.stats['bytes_sent'] += payload_size
                    
                    if seq_id % 50 == 0:
                        print(f"[{seq_id:6d}] RTT={rtt_us/1000:7.2f}ms | Sent {payload_size} bytes")
                    
                    # Write to CSV with RTT
                    if self.csv_writer:
                        self.csv_writer.writerow([
                            tx_time,
                            tx_time_iso,
                            seq_id,
                            timestamp_us,
                            datetime.fromtimestamp(timestamp_us/1_000_000).strftime('%Y-%m-%d %H:%M:%S.%f')[:-3],
                            rtt_us,  # RTT instead of 0
                            payload_size,
                            False,
                            'TX'
                        ])
                    
                except asyncio.TimeoutError:
                    print(f"✗ Timeout sending seq={seq_id}")
                except Exception as e:
                    print(f"✗ Error sending seq={seq_id}: {e}")
                
                seq_id += 1
                await asyncio.sleep(interval)
            
            print(f"\n✓ Sent {seq_id} packets")
            self.print_stats()
            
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
        
        if self.mode == 'server':
            print(f"Packets Received: {self.stats['packets_received']}")
            print(f"Duplicate Packets: {self.stats['duplicate_count']}")
            print(f"Bytes Received: {self.stats['bytes_received']:,} bytes")
            
            if self.stats['last_seq'] >= 0:
                expected = self.stats['last_seq'] + 1
                received = self.stats['packets_received'] - self.stats['duplicate_count']
                loss = expected - received
                loss_pct = (loss / expected) * 100 if expected > 0 else 0
                print(f"\nPacket Loss:")
                print(f"  Expected: {expected}")
                print(f"  Received: {received}")
                print(f"  Lost: {loss} ({loss_pct:.2f}%)")
        else:
            print(f"Packets Sent: {self.stats['packets_sent']}")
            print(f"Bytes Sent: {self.stats['bytes_sent']:,} bytes")
        
        if self.stats['start_time']:
            duration = datetime.now().timestamp() - self.stats['start_time']
            print(f"\nDuration: {duration:.2f} seconds")
            if duration > 0:
                if self.mode == 'server':
                    pps = self.stats['packets_received'] / duration
                    bps = (self.stats['bytes_received'] * 8) / duration
                else:
                    pps = self.stats['packets_sent'] / duration
                    bps = (self.stats['bytes_sent'] * 8) / duration
                print(f"Packet Rate: {pps:.2f} pkt/s")
                print(f"Bit Rate: {bps/1000:.2f} kbps")
        
        print("=" * 70)
    
    def cleanup(self):
        """Dọn dẹp"""
        print("\nCleaning up...")
        if self.csv_file:
            self.csv_file.close()
            print(f"✓ Saved results to: {self.output_file}")


async def main():
    parser = argparse.ArgumentParser(
        description='CoAP Peer Application for ESP32 Benchmarking',
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    
    parser.add_argument('--mode', type=str, choices=['server', 'client'],
                        default='server',
                        help='CoAP mode')
    parser.add_argument('--server-port', type=int, default=5683,
                        help='CoAP server port')
    parser.add_argument('--client-uri', type=str, default='coap://192.168.137.100/benchmark',
                        help='Target CoAP URI')
    parser.add_argument('--resource-path', type=str, default='benchmark',
                        help='CoAP resource path')
    parser.add_argument('--msg-type', type=str, choices=['non', 'con'],
                        default='non',
                        help='CoAP message type')
    parser.add_argument('--duration', type=int, default=60,
                        help='Test duration (seconds)')
    parser.add_argument('--frequency', type=int, default=10,
                        help='Send frequency (Hz)')
    parser.add_argument('--payload-size', type=int, default=64,
                        help='Payload size (bytes)')
    parser.add_argument('--output', type=str, default='pc02_coap_results.csv',
                        help='Output CSV file')
    
    args = parser.parse_args()
    
    peer = CoAPPeer(
        mode=args.mode,
        server_port=args.server_port,
        client_uri=args.client_uri,
        resource_path=args.resource_path,
        output_file=args.output,
        msg_type=args.msg_type
    )
    
    if args.mode == 'server':
        await peer.run_server()
    else:
        await peer.run_client(
            duration_sec=args.duration,
            freq_hz=args.frequency,
            payload_size=args.payload_size
        )


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass