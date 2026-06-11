from typing import Dict, List, Optional
from resource_monitor import ResourceMonitor
from task_runner import TaskRunner, Task
import threading
import heapq
from dataclasses import dataclass

@dataclass
class QueuedTask:
    priority: int
    task: Task
    timestamp: float
    
    def __lt__(self, other):
        return (self.priority, self.timestamp) < (other.priority, other.timestamp)

class Orchestrator:
    """Планировщик и оркестратор задач"""
    
    def __init__(self):
        self.resource_monitor = ResourceMonitor()
        self.task_runner = TaskRunner()
        self.pending_queue = []  # heap
        self.scheduler_thread = None
        self.running = False
        
    def start(self):
        """Запуск оркестратора"""
        self.resource_monitor.start()
        self.running = True
        self.scheduler_thread = threading.Thread(target=self._scheduler_loop)
        self.scheduler_thread.daemon = True
        self.scheduler_thread.start()
    
    def stop(self):
        """Остановка оркестратора"""
        self.running = False
        self.resource_monitor.stop()
    
    def submit_task(self, task_spec: Dict, priority: int = 5) -> Task:
        """Отправить задачу в очередь"""
        task = self.task_runner.submit_task(task_spec)
        heapq.heappush(self.pending_queue, QueuedTask(
            priority=priority,
            task=task,
            timestamp=task.start_time.timestamp() if task.start_time else 0
        ))
        return task
    
    def _scheduler_loop(self):
        """Цикл планировщика"""
        while self.running:
            # Получаем текущие ресурсы
            stats = self.resource_monitor.get_current_stats()
            if not stats:
                continue
            
            available_gpus = len([g for g in stats.gpus if g.utilization < 80])
            available_cpu = int(stats.cpu_percent < 80)  # упрощённо
            
            # Планируем задачи из очереди
            temp_queue = []
            while self.pending_queue:
                queued_task = heapq.heappop(self.pending_queue)
                
                # Проверяем, хватает ли ресурсов
                if queued_task.task.gpu_ids and len(queued_task.task.gpu_ids) <= available_gpus:
                    # Запускаем задачу в отдельном потоке
                    task_thread = threading.Thread(
                        target=self.task_runner.run_task,
                        args=(queued_task.task,)
                    )
                    task_thread.start()
                    available_gpus -= len(queued_task.task.gpu_ids)
                else:
                    temp_queue.append(queued_task)
            
            # Возвращаем невыполненные задачи обратно в очередь
            for qtask in temp_queue:
                heapq.heappush(self.pending_queue, qtask)
            
            import time
            time.sleep(1)  # Интервал планирования
    
    def get_system_status(self) -> Dict:
        """Получить статус системы для UI"""
        stats = self.resource_monitor.get_current_stats()
        if not stats:
            return {}
        
        return {
            'cpu_usage': stats.cpu_percent,
            'memory_usage': stats.memory_used,
            'memory_total': stats.memory_total,
            'gpus': [
                {
                    'id': g.index,
                    'name': g.name,
                    'usage': g.utilization,
                    'memory': f"{g.memory_used}/{g.memory_total} MB",
                    'temp': g.temperature,
                    'power': g.power_usage
                }
                for g in stats.gpus
            ],
            'pending_tasks': len(self.pending_queue),
            'running_tasks': len(self.task_runner.running_containers)
        }
    
    def get_tasks(self) -> List[Task]:
        """Получить список всех задач"""
        return list(self.task_runner.tasks.values())