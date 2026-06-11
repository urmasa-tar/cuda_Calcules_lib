import sys
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import QFont, QColor
from orchestrator import Orchestrator
import pyqtgraph as pg
from datetime import datetime

class GPUMonitorWidget(QWidget):
    """Виджет для отображения статуса GPU"""
    
    def __init__(self, gpu_info):
        super().__init__()
        self.gpu_info = gpu_info
        self.init_ui()
    
    def init_ui(self):
        layout = QVBoxLayout()
        
        # Заголовок
        title = QLabel(f"GPU {self.gpu_info['id']}: {self.gpu_info['name']}")
        title.setStyleSheet("font-weight: bold; font-size: 14px;")
        layout.addWidget(title)
        
        # Использование
        self.util_bar = QProgressBar()
        self.util_bar.setRange(0, 100)
        self.util_bar.setValue(self.gpu_info['usage'])
        self.util_bar.setFormat(f"Utilization: {self.gpu_info['usage']}%")
        layout.addWidget(self.util_bar)
        
        # Память
        mem_label = QLabel(f"Memory: {self.gpu_info['memory']}")
        layout.addWidget(mem_label)
        
        # Температура
        temp_label = QLabel(f"Temperature: {self.gpu_info['temp']}°C")
        layout.addWidget(temp_label)
        
        # Power
        power_label = QLabel(f"Power: {self.gpu_info['power']}W")
        layout.addWidget(power_label)
        
        self.setLayout(layout)
    
    def update_stats(self, gpu_info):
        self.gpu_info = gpu_info
        self.util_bar.setValue(gpu_info['usage'])
        self.util_bar.setFormat(f"Utilization: {gpu_info['usage']}%")

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.orchestrator = Orchestrator()
        self.gpu_widgets = []
        self.init_ui()
        
        # Запуск оркестратора
        self.orchestrator.start()
        
        # Таймер для обновления UI
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_dashboard)
        self.timer.start(1000)  # Каждую секунду
    
    def init_ui(self):
        self.setWindowTitle("AI Supercomputer Orchestrator - Prototype")
        self.setGeometry(100, 100, 1400, 900)
        
        # Центральный виджет с вкладками
        tabs = QTabWidget()
        self.setCentralWidget(tabs)
        
        # Вкладка Dashboard
        dashboard = QWidget()
        tabs.addTab(dashboard, "Dashboard")
        self.setup_dashboard(dashboard)
        
        # Вкладка Task Submission
        task_tab = QWidget()
        tabs.addTab(task_tab, "Submit Task")
        self.setup_task_tab(task_tab)
        
        # Вкладка Tasks
        tasks_tab = QWidget()
        tabs.addTab(tasks_tab, "Tasks")
        self.setup_tasks_tab(tasks_tab)
        
        # Статусбар
        self.statusBar().showMessage("Orchestrator running")
    
    def setup_dashboard(self, widget):
        """Настройка дашборда с метриками"""
        layout = QVBoxLayout()
        
        # Системные метрики
        system_group = QGroupBox("System Resources")
        system_layout = QHBoxLayout()
        
        # CPU
        self.cpu_widget = QWidget()
        cpu_layout = QVBoxLayout()
        cpu_layout.addWidget(QLabel("CPU Usage:"))
        self.cpu_bar = QProgressBar()
        self.cpu_bar.setRange(0, 100)
        cpu_layout.addWidget(self.cpu_bar)
        self.cpu_widget.setLayout(cpu_layout)
        system_layout.addWidget(self.cpu_widget)
        
        # Memory
        self.mem_widget = QWidget()
        mem_layout = QVBoxLayout()
        mem_layout.addWidget(QLabel("Memory Usage:"))
        self.mem_bar = QProgressBar()
        self.mem_bar.setRange(0, 100)
        mem_layout.addWidget(self.mem_bar)
        self.mem_widget.setLayout(mem_layout)
        system_layout.addWidget(self.mem_widget)
        
        # Tasks
        self.task_widget = QWidget()
        task_layout = QVBoxLayout()
        task_layout.addWidget(QLabel("Tasks:"))
        self.task_label = QLabel("Pending: 0 | Running: 0")
        task_layout.addWidget(self.task_label)
        self.task_widget.setLayout(task_layout)
        system_layout.addWidget(self.task_widget)
        
        system_group.setLayout(system_layout)
        layout.addWidget(system_group)
        
        # GPU мониторы (scroll area)
        gpu_scroll = QScrollArea()
        gpu_container = QWidget()
        self.gpu_layout = QGridLayout()
        gpu_container.setLayout(self.gpu_layout)
        gpu_scroll.setWidget(gpu_container)
        gpu_scroll.setWidgetResizable(True)
        layout.addWidget(gpu_scroll)
        
        widget.setLayout(layout)
    
    def setup_task_tab(self, widget):
        """Вкладка отправки задач"""
        layout = QVBoxLayout()
        
        # Форма
        form = QFormLayout()
        
        self.task_name = QLineEdit("My AI Task")
        form.addRow("Task Name:", self.task_name)
        
        self.task_image = QLineEdit("pytorch/pytorch:latest")
        form.addRow("Docker Image:", self.task_image)
        
        self.task_command = QLineEdit("python -c \"import torch; print(torch.cuda.is_available())\"")
        form.addRow("Command:", self.task_command)
        
        self.gpu_count = QSpinBox()
        self.gpu_count.setRange(0, 8)
        self.gpu_count.setValue(1)
        form.addRow("GPU Count:", self.gpu_count)
        
        self.cpu_cores = QSpinBox()
        self.cpu_cores.setRange(1, 32)
        self.cpu_cores.setValue(4)
        form.addRow("CPU Cores:", self.cpu_cores)
        
        self.memory_gb = QSpinBox()
        self.memory_gb.setRange(1, 128)
        self.memory_gb.setValue(8)
        form.addRow("Memory (GB):", self.memory_gb)
        
        self.priority = QSpinBox()
        self.priority.setRange(1, 10)
        self.priority.setValue(5)
        form.addRow("Priority (1-10):", self.priority)
        
        layout.addLayout(form)
        
        # Кнопка Submit
        submit_btn = QPushButton("Submit Task")
        submit_btn.clicked.connect(self.submit_task)
        layout.addWidget(submit_btn)
        
        # Текстовое поле для вывода
        self.task_output = QTextEdit()
        self.task_output.setReadOnly(True)
        layout.addWidget(self.task_output)
        
        widget.setLayout(layout)
    
    def setup_tasks_tab(self, widget):
        """Вкладка со списком задач"""
        layout = QVBoxLayout()
        
        # Таблица задач
        self.tasks_table = QTableWidget()
        self.tasks_table.setColumnCount(6)
        self.tasks_table.setHorizontalHeaderLabels(["ID", "Name", "Status", "GPUs", "CPU", "Actions"])
        self.tasks_table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.tasks_table)
        
        # Обновить список
        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self.refresh_tasks)
        layout.addWidget(refresh_btn)
        
        widget.setLayout(layout)
        
        # Таймер для обновления задач
        self.tasks_timer = QTimer()
        self.tasks_timer.timeout.connect(self.refresh_tasks)
        self.tasks_timer.start(3000)
    
    def submit_task(self):
        """Отправить задачу на выполнение"""
        task_spec = {
            'name': self.task_name.text(),
            'image': self.task_image.text(),
            'command': self.task_command.text(),
            'gpu_ids': list(range(self.gpu_count.value())),
            'cpu_cores': self.cpu_cores.value(),
            'memory_gb': self.memory_gb.value()
        }
        
        task = self.orchestrator.submit_task(task_spec, self.priority.value())
        self.task_output.append(f"[{datetime.now()}] Task submitted: {task.id}")
        self.task_output.append(f"  Name: {task.name}")
        self.task_output.append(f"  Status: {task.status}")
        self.task_output.append("---")
        
        QMessageBox.information(self, "Success", f"Task {task.id} submitted successfully!")
    
    def update_dashboard(self):
        """Обновление дашборда"""
        status = self.orchestrator.get_system_status()
        if not status:
            return
        
        # Update CPU
        self.cpu_bar.setValue(int(status['cpu_usage']))
        
        # Update Memory
        mem_percent = (status['memory_usage'] / status['memory_total']) * 100
        self.mem_bar.setValue(int(mem_percent))
        
        # Update Tasks
        self.task_label.setText(f"Pending: {status['pending_tasks']} | Running: {status['running_tasks']}")
        
        # Update GPUs
        gpus = status['gpus']
        
        # Добавляем новые GPU виджеты если нужно
        while len(self.gpu_widgets) < len(gpus):
            gpu_info = gpus[len(self.gpu_widgets)]
            widget = GPUMonitorWidget(gpu_info)
            self.gpu_widgets.append(widget)
            row = len(self.gpu_widgets) // 2
            col = len(self.gpu_widgets) % 2
            self.gpu_layout.addWidget(widget, row, col)
        
        # Обновляем существующие
        for i, gpu_info in enumerate(gpus):
            if i < len(self.gpu_widgets):
                self.gpu_widgets[i].update_stats(gpu_info)
    
    def refresh_tasks(self):
        """Обновить таблицу задач"""
        tasks = self.orchestrator.get_tasks()
        self.tasks_table.setRowCount(len(tasks))
        
        for i, task in enumerate(tasks):
            # ID
            self.tasks_table.setItem(i, 0, QTableWidgetItem(task.id))
            
            # Name
            self.tasks_table.setItem(i, 1, QTableWidgetItem(task.name))
            
            # Status с цветом
            status_item = QTableWidgetItem(task.status)
            if task.status == 'running':
                status_item.setBackground(QColor(144, 238, 144))  # light green
            elif task.status == 'completed':
                status_item.setBackground(QColor(173, 216, 230))  # light blue
            elif task.status == 'failed':
                status_item.setBackground(QColor(255, 182, 193))  # light red
            self.tasks_table.setItem(i, 2, status_item)
            
            # GPUs
            gpu_str = ','.join(map(str, task.gpu_ids)) if task.gpu_ids else 'None'
            self.tasks_table.setItem(i, 3, QTableWidgetItem(gpu_str))
            
            # CPU
            self.tasks_table.setItem(i, 4, QTableWidgetItem(str(task.cpu_cores)))
            
            # Stop button
            stop_btn = QPushButton("Stop")
            stop_btn.clicked.connect(lambda checked, tid=task.id: self.stop_task(tid))
            self.tasks_table.setCellWidget(i, 5, stop_btn)
        
        self.tasks_table.resizeColumnsToContents()
    
    def stop_task(self, task_id):
        """Остановить задачу"""
        reply = QMessageBox.question(self, 'Stop Task', 
                                    f'Stop task {task_id}?',
                                    QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.orchestrator.task_runner.stop_task(task_id)
            self.task_output.append(f"[{datetime.now()}] Task {task_id} stopped")
    
    def closeEvent(self, event):
        """Обработка закрытия окна"""
        self.orchestrator.stop()
        event.accept()