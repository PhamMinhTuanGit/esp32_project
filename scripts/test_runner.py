#!/usr/bin/env python3
"""
Test Runner for ESP32 Protocol Benchmarking

This script automates running multiple test scenarios with different configurations.
It coordinates ESP32 (via serial), PC02 peer applications, and data collection.

Usage:
    # Run all test scenarios
    python3 test_runner.py --config test_config.json --output-dir results/batch_2026_01_02
    
    # Run specific tests
    python3 test_runner.py --config test_config.json --tests MQTT-01,MQTT-02,COAP-01
"""

import argparse
import json
import time
import subprocess
import sys
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional
import serial
from serial.tools import list_ports


# Test scenario definitions
TEST_SCENARIOS = {
    # MQTT HiveMQ tests
    'MQTT-01': {'protocol': 'mqtt', 'broker': 'hivemq', 'qos': 0, 'direction': 'esp2pc'},
    'MQTT-02': {'protocol': 'mqtt', 'broker': 'hivemq', 'qos': 0, 'direction': 'pc2esp'},
    'MQTT-03': {'protocol': 'mqtt', 'broker': 'hivemq', 'qos': 1, 'direction': 'esp2pc'},
    'MQTT-04': {'protocol': 'mqtt', 'broker': 'hivemq', 'qos': 1, 'direction': 'pc2esp'},
    'MQTT-05': {'protocol': 'mqtt', 'broker': 'hivemq', 'qos': 2, 'direction': 'esp2pc'},
    'MQTT-06': {'protocol': 'mqtt', 'broker': 'hivemq', 'qos': 2, 'direction': 'pc2esp'},
    
    # MQTT Mosquitto tests
    'MQTT-07': {'protocol': 'mqtt', 'broker': 'mosquitto', 'qos': 0, 'direction': 'esp2pc'},
    'MQTT-08': {'protocol': 'mqtt', 'broker': 'mosquitto', 'qos': 0, 'direction': 'pc2esp'},
    'MQTT-09': {'protocol': 'mqtt', 'broker': 'mosquitto', 'qos': 1, 'direction': 'esp2pc'},
    'MQTT-10': {'protocol': 'mqtt', 'broker': 'mosquitto', 'qos': 1, 'direction': 'pc2esp'},
    'MQTT-11': {'protocol': 'mqtt', 'broker': 'mosquitto', 'qos': 2, 'direction': 'esp2pc'},
    'MQTT-12': {'protocol': 'mqtt', 'broker': 'mosquitto', 'qos': 2, 'direction': 'pc2esp'},
    
    # CoAP tests
    'COAP-01': {'protocol': 'coap', 'type': 'non', 'direction': 'esp2pc'},
    'COAP-02': {'protocol': 'coap', 'type': 'non', 'direction': 'pc2esp'},
    'COAP-03': {'protocol': 'coap', 'type': 'con', 'direction': 'esp2pc'},
    'COAP-04': {'protocol': 'coap', 'type': 'con', 'direction': 'pc2esp'},
}


class TestRunner:
    """Automated test runner for benchmarking"""
    
    def __init__(self, config_file: str, output_dir: str, esp32_port: str = None):
        self.config = self.load_config(config_file)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.esp32_port = esp32_port or self.find_esp32_port()
        self.esp32_serial = None
        
        self.results = []
        
    def load_config(self, config_file: str) -> Dict:
        """Load test configuration from JSON file"""
        with open(config_file, 'r') as f:
            return json.load(f)
    
    def find_esp32_port(self) -> Optional[str]:
        """Auto-detect ESP32 serial port"""
        print("[INFO] Searching for ESP32 serial port...")
        
        ports = list_ports.comports()
        for port in ports:
            # Common ESP32 USB-Serial chip identifiers
            if any(x in port.description.lower() for x in ['cp210', 'ch340', 'uart', 'usb']):
                print(f"[INFO] Found potential ESP32 at: {port.device}")
                return port.device
        
        print("[WARNING] Could not auto-detect ESP32 port")
        return None
    
    def connect_esp32(self):
        """Connect to ESP32 via serial"""
        if not self.esp32_port:
            print("[ERROR] ESP32 port not specified")
            return False
        
        try:
            print(f"[INFO] Connecting to ESP32 on {self.esp32_port}...")
            self.esp32_serial = serial.Serial(
                port=self.esp32_port,
                baudrate=115200,
                timeout=1
            )
            time.sleep(2)  # Wait for connection to stabilize
            print("[INFO] Connected to ESP32")
            return True
        except serial.SerialException as e:
            print(f"[ERROR] Failed to connect to ESP32: {e}")
            return False
    
    def send_esp32_command(self, command: str) -> bool:
        """Send command to ESP32 via serial"""
        if not self.esp32_serial:
            print("[ERROR] ESP32 not connected")
            return False
        
        try:
            self.esp32_serial.write(f"{command}\n".encode())
            time.sleep(0.5)
            return True
        except Exception as e:
            print(f"[ERROR] Failed to send command: {e}")
            return False
    
    def start_peer_application(self, test_scenario: Dict, test_config: Dict) -> subprocess.Popen:
        """Start appropriate peer application (MQTT or CoAP)"""
        protocol = test_scenario['protocol']
        direction = test_scenario['direction']
        
        output_file = self.output_dir / f"pc02_{test_scenario.get('test_id', 'test')}_{int(time.time())}.csv"
        
        if protocol == 'mqtt':
            # Determine MQTT role based on direction
            role = 'subscriber' if direction == 'esp2pc' else 'publisher'
            broker = test_scenario['broker']
            qos = test_scenario['qos']
            
            broker_host = 'localhost' if broker == 'mosquitto' else 'broker.hivemq.com'
            
            cmd = [
                'python3', 'mqtt_peer.py',
                '--broker', broker_host,
                '--role', role,
                '--topic', test_config.get('mqtt_topic', 'esp32/test'),
                '--qos', str(qos),
                '--output', str(output_file)
            ]
            
            if role == 'publisher':
                cmd.extend([
                    '--payload-size', str(test_config['payload_size']),
                    '--frequency', str(test_config['frequency']),
                    '--duration', str(test_config['duration'])
                ])
            
        else:  # CoAP
            mode = 'server' if direction == 'esp2pc' else 'client'
            msg_type = test_scenario['type'].upper()
            
            cmd = [
                'python3', 'coap_peer.py',
                '--mode', mode,
                '--resource', test_config.get('coap_resource', 'test'),
                '--output', str(output_file)
            ]
            
            if mode == 'client':
                esp32_ip = test_config.get('esp32_ip', '192.168.137.100')
                cmd.extend([
                    '--server', f'coap://{esp32_ip}:5683',
                    '--type', msg_type,
                    '--payload-size', str(test_config['payload_size']),
                    '--frequency', str(test_config['frequency']),
                    '--duration', str(test_config['duration'])
                ])
        
        print(f"[INFO] Starting peer application: {' '.join(cmd)}")
        
        # Start process
        try:
            process = subprocess.Popen(
                cmd,
                cwd=Path(__file__).parent,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            time.sleep(2)  # Wait for peer to start
            return process
        except Exception as e:
            print(f"[ERROR] Failed to start peer application: {e}")
            return None
    
    def run_single_test(self, test_id: str, test_scenario: Dict, test_config: Dict) -> Dict:
        """Run a single test scenario"""
        print(f"\n{'='*60}")
        print(f"Running Test: {test_id}")
        print(f"{'='*60}")
        print(f"Scenario: {json.dumps(test_scenario, indent=2)}")
        print(f"Config: Payload={test_config['payload_size']}B, "
              f"Frequency={test_config['frequency']}Hz, "
              f"Duration={test_config['duration']}s")
        
        result = {
            'test_id': test_id,
            'scenario': test_scenario,
            'config': test_config,
            'timestamp': datetime.now().isoformat(),
            'status': 'failed',
            'output_file': None
        }
        
        # Start peer application
        peer_process = self.start_peer_application(test_scenario, test_config)
        if not peer_process:
            print("[ERROR] Failed to start peer application")
            return result
        
        # Build ESP32 command
        if test_scenario['protocol'] == 'mqtt':
            esp32_cmd = (
                f"test mqtt --broker {test_scenario['broker']} "
                f"--qos {test_scenario['qos']} "
                f"--direction {'pub' if test_scenario['direction'] == 'esp2pc' else 'sub'} "
                f"--payload {test_config['payload_size']} "
                f"--freq {test_config['frequency']} "
                f"--duration {test_config['duration']}"
            )
        else:  # CoAP
            esp32_cmd = (
                f"test coap --type {test_scenario['type']} "
                f"--direction {'client' if test_scenario['direction'] == 'esp2pc' else 'server'} "
                f"--payload {test_config['payload_size']} "
                f"--freq {test_config['frequency']} "
                f"--duration {test_config['duration']}"
            )
        
        # Send command to ESP32
        print(f"[INFO] Sending command to ESP32: {esp32_cmd}")
        if not self.send_esp32_command(esp32_cmd):
            peer_process.terminate()
            return result
        
        # Wait for test to complete
        print(f"[INFO] Test running... (Duration: {test_config['duration']}s)")
        time.sleep(test_config['duration'] + 10)  # Add buffer time
        
        # Stop peer application
        peer_process.terminate()
        peer_process.wait(timeout=5)
        
        print(f"[INFO] Test completed: {test_id}")
        result['status'] = 'completed'
        
        # Cool-down period
        cooldown = test_config.get('cooldown', 30)
        print(f"[INFO] Cool-down period: {cooldown}s")
        time.sleep(cooldown)
        
        return result
    
    def run_tests(self, test_ids: List[str] = None):
        """Run multiple tests"""
        # Determine which tests to run
        if test_ids:
            tests_to_run = {tid: TEST_SCENARIOS[tid] for tid in test_ids if tid in TEST_SCENARIOS}
        else:
            tests_to_run = TEST_SCENARIOS
        
        print(f"[INFO] Running {len(tests_to_run)} test scenarios")
        
        # Connect to ESP32
        if not self.connect_esp32():
            print("[ERROR] Cannot proceed without ESP32 connection")
            return
        
        # Run each test
        for test_id, scenario in tests_to_run.items():
            scenario['test_id'] = test_id
            
            # Run test with each configuration
            for config_name, test_config in self.config.get('test_configs', {}).items():
                print(f"\n[INFO] Running {test_id} with config: {config_name}")
                result = self.run_single_test(test_id, scenario, test_config)
                self.results.append(result)
        
        # Save results summary
        self.save_results()
        
        # Close ESP32 connection
        if self.esp32_serial:
            self.esp32_serial.close()
    
    def save_results(self):
        """Save test results summary"""
        summary_file = self.output_dir / 'test_summary.json'
        
        summary = {
            'timestamp': datetime.now().isoformat(),
            'total_tests': len(self.results),
            'completed': sum(1 for r in self.results if r['status'] == 'completed'),
            'failed': sum(1 for r in self.results if r['status'] == 'failed'),
            'results': self.results
        }
        
        with open(summary_file, 'w') as f:
            json.dump(summary, f, indent=2)
        
        print(f"\n[INFO] Test summary saved to: {summary_file}")
        print(f"[INFO] Completed: {summary['completed']}/{summary['total_tests']}")


def create_default_config():
    """Create a default configuration file"""
    config = {
        'esp32_ip': '192.168.137.100',
        'mqtt_topic': 'esp32/test',
        'coap_resource': 'test',
        'test_configs': {
            'small_low': {
                'payload_size': 128,
                'frequency': 5,
                'duration': 60,
                'cooldown': 30
            },
            'medium_medium': {
                'payload_size': 256,
                'frequency': 10,
                'duration': 120,
                'cooldown': 30
            },
            'large_high': {
                'payload_size': 512,
                'frequency': 20,
                'duration': 120,
                'cooldown': 30
            }
        }
    }
    
    with open('test_config.json', 'w') as f:
        json.dump(config, f, indent=2)
    
    print("[INFO] Created default configuration: test_config.json")


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description='Automated Test Runner for ESP32 Benchmarking',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Create default config
  python3 test_runner.py --create-config
  
  # Run all tests
  python3 test_runner.py --config test_config.json --output-dir results/batch1
  
  # Run specific tests
  python3 test_runner.py --config test_config.json --output-dir results/batch1 \\
                         --tests MQTT-01,MQTT-03,COAP-01
  
  # Specify ESP32 port
  python3 test_runner.py --config test_config.json --output-dir results/batch1 \\
                         --esp32-port /dev/tty.SLAB_USBtoUART
        """
    )
    
    parser.add_argument('--config', type=str,
                       help='Test configuration JSON file')
    parser.add_argument('--output-dir', type=str,
                       help='Output directory for results')
    parser.add_argument('--tests', type=str,
                       help='Comma-separated list of test IDs to run (default: all)')
    parser.add_argument('--esp32-port', type=str,
                       help='ESP32 serial port (default: auto-detect)')
    parser.add_argument('--create-config', action='store_true',
                       help='Create default configuration file and exit')
    parser.add_argument('--list-tests', action='store_true',
                       help='List all available test scenarios and exit')
    
    args = parser.parse_args()
    
    # Handle special modes
    if args.create_config:
        create_default_config()
        return
    
    if args.list_tests:
        print("Available Test Scenarios:")
        print("="*60)
        for test_id, scenario in TEST_SCENARIOS.items():
            print(f"{test_id}: {json.dumps(scenario)}")
        return
    
    # Validate required arguments
    if not args.config or not args.output_dir:
        parser.error("--config and --output-dir are required")
    
    # Parse test IDs
    test_ids = None
    if args.tests:
        test_ids = [tid.strip() for tid in args.tests.split(',')]
    
    # Create runner
    runner = TestRunner(
        config_file=args.config,
        output_dir=args.output_dir,
        esp32_port=args.esp32_port
    )
    
    # Run tests
    runner.run_tests(test_ids=test_ids)
    
    print("\n[INFO] All tests completed!")


if __name__ == '__main__':
    main()
