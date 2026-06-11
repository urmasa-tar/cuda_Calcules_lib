import subprocess
import docker
import yaml
import tempfile
import os
from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime
import threading
import queue

@dataclass
class Task:
    id: str
    name: str
    gpu_ids: List[int]
    cpu_cores: int
    memory_gb: int
    image: str
    command: str
    status: str  # pending, running, completed, failed
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    logs: queue.Queue = None
    
    def __post_init__(self):
        self.logs = queue.Queue()

class TaskRunner:
    def __init__(self):
        self.docker_client = docker.from_env()
        self.running_containers = {}
        self.tasks = {}
    
    def submit_task(self, task_spec: Dict) -> Task:
        """Создать задачу из спецификации"""
        task = Task(
            id=f"task_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            name=task_spec.get('name', 'Unnamed task'),
            gpu_ids=task_spec.get('gpu_ids', []),
            cpu_cores=task_spec.get('cpu_cores', 1),
            memory_gb=task_spec.get('memory_gb', 8),
            image=task_spec['image'],
            command=task_spec['command'],
            status='pending'
        )
        self.tasks[task.id] = task
        return task
    
    def run_task(self, task: Task):
        """Запустить задачу в Docker контейнере"""
        try:
            task.status = 'running'
            task.start_time = datetime.now()
            task.logs.put(f"[{datetime.now()}] Starting task {task.name}")
            
            # Подготовка окружения
            environment = {
                'CUDA_VISIBLE_DEVICES': ','.join(map(str, task.gpu_ids)),
                'OMP_NUM_THREADS': str(task.cpu_cores),
                'TASK_ID': task.id
            }
            
            # CPU affinity через cpuset
            cpuset = ','.join(map(str, range(task.cpu_cores)))
            
            # Запуск контейнера
            container = self.docker_client.containers.run(
                task.image,
                task.command,
                runtime='nvidia' if task.gpu_ids else 'runc',
                environment=environment,
                cpuset_cpus=cpuset,
                mem_limit=f'{task.memory_gb}g',
                detach=True,
                remove=False,
                stdout=True,
                stderr=True
            )
            
            self.running_containers[task.id] = container
            
            # Логирование в реальном времени
            for log in container.logs(stream=True, follow=True):
                task.logs.put(log.decode().strip())
            
            # Ожидание завершения
            result = container.wait()
            if result['StatusCode'] == 0:
                task.status = 'completed'
                task.logs.put(f"[{datetime.now()}] Task completed successfully")
            else:
                task.status = 'failed'
                task.logs.put(f"[{datetime.now()}] Task failed with code {result['StatusCode']}")
                
        except Exception as e:
            task.status = 'failed'
            task.logs.put(f"[{datetime.now()}] Error: {str(e)}")
        finally:
            task.end_time = datetime.now()
            if task.id in self.running_containers:
                del self.running_containers[task.id]
    
    def stop_task(self, task_id: str):
        """Остановить выполняющуюся задачу"""
        if task_id in self.running_containers:
            container = self.running_containers[task_id]
            container.stop()
            self.tasks[task_id].status = 'failed'
            self.tasks[task_id].logs.put(f"[{datetime.now()}] Task stopped by user")
    
    def get_task_logs(self, task_id: str) -> List[str]:
        """Получить все логи задачи"""
        task = self.tasks.get(task_id)
        if task:
            logs = []
            while not task.logs.empty():
                logs.append(task.logs.get_nowait())
            return logs
        return []