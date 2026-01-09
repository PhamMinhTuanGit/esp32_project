#!/usr/bin/env python3
"""
Phân tích kết quả benchmark từ CSV
"""

import pandas as pd
import numpy as np
import argparse
import matplotlib.pyplot as plt
from pathlib import Path

def analyze_csv(csv_file):
    """Phân tích file CSV"""
    print(f"\n{'='*60}")
    print(f"Analyzing: {csv_file}")
    print('='*60)
    
    try:
        df = pd.read_csv(csv_file)
        
        if len(df) == 0:
            print("✗ Empty CSV file")
            return None
        
        print(f"\nTotal Records: {len(df)}")
        
        # Check duplicates
        if 'is_duplicate' in df.columns:
            duplicates = df['is_duplicate'].sum()
            print(f"Duplicate Records: {duplicates}")
            # Filter out duplicates cho phân tích
            df_clean = df[df['is_duplicate'] == False].copy()
            print(f"Clean Records: {len(df_clean)}")
        else:
            df_clean = df.copy()
        
        # Packet Loss Analysis
        if 'seq_id' in df_clean.columns:
            min_seq = df_clean['seq_id'].min()
            max_seq = df_clean['seq_id'].max()
            expected_packets = max_seq - min_seq + 1
            received_packets = len(df_clean)
            packet_loss = ((expected_packets - received_packets) / expected_packets) * 100
            
            print(f"\n📊 PACKET LOSS")
            print(f"   Seq Range:   {min_seq} - {max_seq}")
            print(f"   Expected:    {expected_packets}")
            print(f"   Received:    {received_packets}")
            print(f"   Lost:        {expected_packets - received_packets}")
            print(f"   Loss Rate:   {packet_loss:.2f}%")
        
        # Latency Statistics (chỉ với latency >= 0)
        if 'receive_latency_us' in df_clean.columns:
            # Filter negative latencies (clock sync issues)
            df_valid_latency = df_clean[df_clean['receive_latency_us'] >= 0]
            negative_count = len(df_clean) - len(df_valid_latency)
            
            if negative_count > 0:
                print(f"\n⚠ WARNING: {negative_count} packets with negative latency (clock sync issue)")
            
            if len(df_valid_latency) > 0:
                latency_ms = df_valid_latency['receive_latency_us'] / 1000.0
                
                print(f"\n📊 LATENCY (One-Way ESP32 → PC02)")
                print(f"   Valid Samples: {len(df_valid_latency)}")
                print(f"   Min:           {latency_ms.min():.2f} ms")
                print(f"   Max:           {latency_ms.max():.2f} ms")
                print(f"   Mean:          {latency_ms.mean():.2f} ms")
                print(f"   Median:        {latency_ms.median():.2f} ms")
                print(f"   Std Dev:       {latency_ms.std():.2f} ms")
                print(f"   P50:           {latency_ms.quantile(0.50):.2f} ms")
                print(f"   P95:           {latency_ms.quantile(0.95):.2f} ms")
                print(f"   P99:           {latency_ms.quantile(0.99):.2f} ms")
                
                # Jitter
                jitter = latency_ms.diff().abs()
                print(f"\n📊 JITTER")
                print(f"   Mean:          {jitter.mean():.2f} ms")
                print(f"   Max:           {jitter.max():.2f} ms")
        if 'latency_us' in df_clean.columns:
            # Filter negative latencies (clock sync issues)
            df_valid_latency = df_clean[df_clean['latency_us'] >= 0]
            negative_count = len(df_clean) - len(df_valid_latency)
            
            if negative_count > 0:
                print(f"\n⚠ WARNING: {negative_count} packets with negative latency (clock sync issue)")
            
            if len(df_valid_latency) > 0:
                latency_ms = df_valid_latency['latency_us'] / 1000.0
                
                print(f"\n📊 LATENCY (Round-Trip ESP32 ↔ PC02)")
                print(f"   Valid Samples: {len(df_valid_latency)}")
                print(f"   Min:           {latency_ms.min():.2f} ms")
                print(f"   Max:           {latency_ms.max():.2f} ms")
                print(f"   Mean:          {latency_ms.mean():.2f} ms")
                print(f"   Median:        {latency_ms.median():.2f} ms")
                print(f"   Std Dev:       {latency_ms.std():.2f} ms")
                print(f"   P50:           {latency_ms.quantile(0.50):.2f} ms")
                print(f"   P95:           {latency_ms.quantile(0.95):.2f} ms")
                print(f"   P99:           {latency_ms.quantile(0.99):.2f} ms")
                
                # Jitter
                jitter = latency_ms.diff().abs()
                print(f"\n📊 JITTER")
                print(f"   Mean:          {jitter.mean():.2f} ms")
                print(f"   Max:           {jitter.max():.2f} ms")
        # Throughput
        if 'timestamp_pc_unix' in df_clean.columns and 'payload_size' in df_clean.columns:
            duration = df_clean['timestamp_pc_unix'].max() - df_clean['timestamp_pc_unix'].min()
            total_bytes = df_clean['payload_size'].sum()
            
            if duration > 0:
                throughput_kbps = (total_bytes * 8) / (duration * 1000)
                packet_rate = len(df_clean) / duration
                
                print(f"\n📊 THROUGHPUT")
                print(f"   Duration:      {duration:.2f} seconds")
                print(f"   Packet Rate:   {packet_rate:.2f} pkt/s")
                print(f"   Throughput:    {throughput_kbps:.2f} kbps")
        
        print(f"\n{'='*60}\n")
        
        return df_clean
        
    except Exception as e:
        print(f"✗ Error analyzing CSV: {e}")
        import traceback
        traceback.print_exc()
        return None


def plot_latency(df, output_file='latency_plot.png'):
    """Vẽ biểu đồ latency"""
    if 'receive_latency_us' not in df.columns and 'latency_us' not in df.columns:
        print("⚠ No latency data to plot")
        return
    
    # Filter valid latencies (>= 0)
    if 'receive_latency_us' in df.columns:
        df_valid = df[df['receive_latency_us'] >= 0]
        latency_ms = df_valid['receive_latency_us'] / 1000.0
    else:
        df_valid = df[df['latency_us'] >= 0]
        latency_ms = df_valid['latency_us'] / 1000.0
    
    if len(df_valid) == 0:
        print("⚠ No valid latency data to plot")
        return
    
    
    
    # Create figure with 3 subplots
    fig, axes = plt.subplots(3, 1, figsize=(14, 10))
    
    # 1. Time series plot
    ax1 = axes[0]
    ax1.plot(latency_ms.values, linewidth=0.5, color='blue', alpha=0.7)
    ax1.set_xlabel('Packet Number', fontsize=11)
    ax1.set_ylabel('Latency (ms)', fontsize=11)
    ax1.set_title('Latency Over Time', fontsize=13, fontweight='bold')
    ax1.grid(True, alpha=0.3)
    ax1.axhline(y=latency_ms.mean(), color='r', linestyle='--', linewidth=1, label=f'Mean: {latency_ms.mean():.2f} ms')
    ax1.legend(loc='upper right')
    
    # 2. Histogram with statistics
    ax2 = axes[1]
    n, bins, patches = ax2.hist(latency_ms.values, bins=50, edgecolor='black', alpha=0.7, color='green')
    ax2.set_xlabel('Latency (ms)', fontsize=11)
    ax2.set_ylabel('Frequency', fontsize=11)
    ax2.set_title('Latency Distribution', fontsize=13, fontweight='bold')
    ax2.grid(True, alpha=0.3, axis='y')
    
    # Add vertical lines for statistics
    ax2.axvline(x=latency_ms.mean(), color='red', linestyle='--', linewidth=2, label=f'Mean: {latency_ms.mean():.2f}')
    ax2.axvline(x=latency_ms.median(), color='blue', linestyle='--', linewidth=2, label=f'Median: {latency_ms.median():.2f}')
    ax2.axvline(x=latency_ms.quantile(0.95), color='orange', linestyle='--', linewidth=2, label=f'P95: {latency_ms.quantile(0.95):.2f}')
    ax2.legend(loc='upper right')
    
    # 3. CDF (Cumulative Distribution Function)
    ax3 = axes[2]
    sorted_latency = np.sort(latency_ms.values)
    cdf = np.arange(1, len(sorted_latency) + 1) / len(sorted_latency) * 100
    ax3.plot(sorted_latency, cdf, linewidth=2, color='purple')
    ax3.set_xlabel('Latency (ms)', fontsize=11)
    ax3.set_ylabel('Cumulative Probability (%)', fontsize=11)
    ax3.set_title('Cumulative Distribution Function (CDF)', fontsize=13, fontweight='bold')
    ax3.grid(True, alpha=0.3)
    
    # Add horizontal lines at key percentiles
    for percentile, color, label in [(50, 'blue', 'P50'), (95, 'orange', 'P95'), (99, 'red', 'P99')]:
        value = latency_ms.quantile(percentile / 100)
        ax3.axhline(y=percentile, color=color, linestyle='--', linewidth=1, alpha=0.5)
        ax3.axvline(x=value, color=color, linestyle='--', linewidth=1, alpha=0.5, label=f'{label}: {value:.2f} ms')
    ax3.legend(loc='lower right')
    
    # Add overall statistics as text box
    
    
    plt.tight_layout()
    plt.savefig(output_file, dpi=150, bbox_inches='tight')
    print(f"✓ Saved plot to: {output_file}")
    
    plt.close()


def main():
    parser = argparse.ArgumentParser(description='Analyze benchmark results')
    parser.add_argument('csv_file', help='CSV file to analyze')
    parser.add_argument('--plot', action='store_true', help='Generate plots')
    parser.add_argument('--output', default='latency_plot.png', help='Output plot file')
    
    args = parser.parse_args()
    
    df = analyze_csv(args.csv_file)
    
    if df is not None and args.plot:
        plot_latency(df, args.output)


if __name__ == '__main__':
    main()