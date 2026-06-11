import psutil
import pynvml
import threading
import time
from dataclasses import dataclass
from typing import Dict, List, Optional
from collections import deque

@dataclass
class GPUInfo:
    index: int
    name: str
    memory_used: int  # MB
    memory_total: int  # MB
    utilization: int  # %
    temperature: int  # C
    power_usage: int  # W

@dataclass
class SystemStats:
    cpu_percent: float
    cpu_per_core: List[float]
    memory_used: int  # GB
    memory_total: int  # GB
    gpus: List[GPUInfo]
    timestamp: float

class ResourceMonitor(threading.Thread):
    """Поток для мониторинга ресурсов в реальном времени"""
    
    def __init__(self, history_size=100):
        super().__init__()
        self.daemon = True
        self.history_size = history_size
        self.stats_history: deque = deque(maxlen=history_size)
        self._stop_event = threading.Event()
        
        # Инициализация NVML
        try:
            pynvml.nvmlInit()
            self.nvml_available = True
        except:
            print("Warning: NVML not available (NVIDIA GPU monitoring disabled)")
            self.nvml_available = False
    
    def stop(self):
        self._stop_event.set()
    
    def run(self):
        while not self._stop_event.is_set():
            stats = self._collect_stats()
            self.stats_history.append(stats)
            time.sleep(0.5)
    
    def _collect_stats(self) -> SystemStats:
        # CPU stats
        cpu_percent = psutil.cpu_percent(interval=0.1)
        cpu_per_core = psutil.cpu_percent(interval=0.1, percpu=True)
        
        # Memory stats
        mem = psutil.virtual_memory()
        memory_used = mem.used / (1024**3)  # GB
        memory_total = mem.total / (1024**3)
        
        # GPU stats
        gpus = []
        if self.nvml_available:
            device_count = pynvml.nvmlDeviceGetCount()
            for i in range(device_count):
                handle = pynvml.nvmlDeviceGetHandleByIndex(i)
                
                # Memory
                mem_info = pynvml.nvmlDeviceGetMemoryInfo(handle)
                memory_used_mb = mem_info.used // (1024**2)
                memory_total_mb = mem_info.total // (1024**2)
                
                # Utilization
                util = pynvml.nvmlDeviceGetUtilizationRates(handle)
                
                # Temperature
                temp = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
                
                # Power
                try:
                    power = pynvml.nvmlDeviceGetPowerUsage(handle) // 1000  # mW -> W
                except:
                    power = 0
                
                gpus.append(GPUInfo(
                    index=i,
                    name=pynvml.nvmlDeviceGetName(handle).decode(),
                    memory_used=memory_used_mb,
                    memory_total=memory_total_mb,
                    utilization=util.gpu,
                    temperature=temp,
                    power_usage=power
                ))
        
        return SystemStats(
            cpu_percent=cpu_percent,
            cpu_per_core=cpu_per_core,
            memory_used=memory_used,
            memory_total=memory_total,
            gpus=gpus,
            timestamp=time.time()
        )
    
    def get_current_stats(self) -> Optional[SystemStats]:
        if self.stats_history:
            return self.stats_history[-1]
        return None