import psutil
import time
import os

pid = 13847  # Your process ID
p = psutil.Process(pid)

try:
    while True:
        cpu = p.cpu_percent(interval=0.5)  # Check every 0.5 sec
        mem = p.memory_info().rss / 1024 ** 2  # MB
        print(f"\rCPU: {cpu:5.1f}%   |   Memory: {mem:6.2f} MB", end="")
        time.sleep(0.5)
except psutil.NoSuchProcess:
    print("\nProcess ended.")
