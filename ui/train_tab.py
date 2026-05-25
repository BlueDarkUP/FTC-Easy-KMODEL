from pathlib import Path
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
                             QLabel, QLineEdit, QPushButton, QComboBox,
                             QSpinBox, QGroupBox, QFileDialog, QMessageBox, QDoubleSpinBox)
from PyQt6.QtCore import pyqtSignal

from core.dataset import TaskType


class TrainTab(QWidget):
    dataset_selected = pyqtSignal(Path)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # ── 1. 数据集配置区 ──
        ds_group = QGroupBox("1. 数据集 (YOLO格式)")
        ds_layout = QFormLayout(ds_group)

        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("选择包含 data.yaml 的数据集根目录...")
        self.btn_browse_ds = QPushButton("浏览...")
        self.btn_browse_ds.clicked.connect(self._browse_dataset)

        path_box = QHBoxLayout()
        path_box.addWidget(self.path_edit)
        path_box.addWidget(self.btn_browse_ds)

        self.combo_task = QComboBox()
        self.combo_task.addItems([TaskType.DETECT.value, TaskType.CLASSIFY.value, TaskType.SEGMENT.value])
        self.combo_task.setToolTip("自动推断，也可手动修改")

        ds_layout.addRow("数据集路径:", path_box)
        ds_layout.addRow("任务类型:", self.combo_task)
        layout.addWidget(ds_group)

        # ── 2. 基础训练参数区 ──
        train_group = QGroupBox("2. 基础训练参数")
        train_layout = QFormLayout(train_group)

        self.combo_backbone = QComboBox()
        self.combo_backbone.addItems(["yolov8n", "yolo11n"])

        self.spin_epochs = QSpinBox()
        self.spin_epochs.setRange(1, 10000)
        self.spin_epochs.setValue(100)

        self.spin_imgsz = QSpinBox()
        self.spin_imgsz.setRange(32, 1280)
        self.spin_imgsz.setSingleStep(32)
        self.spin_imgsz.setValue(320)
        self.spin_imgsz.setEnabled(False)
        self.spin_imgsz.setToolTip("HuskyLens 强制要求输入尺寸为 320x320")

        self.spin_batch = QSpinBox()
        self.spin_batch.setRange(-1, 256)
        self.spin_batch.setValue(16)
        self.spin_batch.setToolTip("-1 表示自动计算 (AutoBatch)")

        self.combo_device = QComboBox()
        self.combo_device.addItems(["auto", "cpu", "0", "0,1"])
        self.combo_device.setToolTip("GPU 设备，auto 为自动选择")

        train_layout.addRow("Backbone:", self.combo_backbone)
        train_layout.addRow("Epochs:", self.spin_epochs)
        train_layout.addRow("图像尺寸 (imgsz):", self.spin_imgsz)
        train_layout.addRow("Batch Size:", self.spin_batch)
        train_layout.addRow("计算设备 (Device):", self.combo_device)
        layout.addWidget(train_group)

        # ── 3. 高级训练参数区 ──
        adv_group = QGroupBox("3. 高级训练参数 (进阶)")
        adv_layout = QFormLayout(adv_group)

        self.spin_lr0 = QDoubleSpinBox()
        self.spin_lr0.setRange(0.0001, 1.0)
        self.spin_lr0.setDecimals(4)
        self.spin_lr0.setSingleStep(0.001)
        self.spin_lr0.setValue(0.01)

        self.combo_optimizer = QComboBox()
        self.combo_optimizer.addItems(["auto", "SGD", "Adam", "AdamW"])

        self.spin_patience = QSpinBox()
        self.spin_patience.setRange(0, 1000)
        self.spin_patience.setValue(100)
        self.spin_patience.setToolTip("无提升多少 epoch 后早停 (0 为禁用)")

        self.spin_workers = QSpinBox()
        self.spin_workers.setRange(0, 32)
        self.spin_workers.setValue(8)

        self.spin_dropout = QDoubleSpinBox()
        self.spin_dropout.setRange(0.0, 1.0)
        self.spin_dropout.setSingleStep(0.1)
        self.spin_dropout.setValue(0.0)
        self.spin_dropout.setToolTip("用于防止过拟合的神经元丢弃率")

        adv_layout.addRow("初始学习率 (lr0):", self.spin_lr0)
        adv_layout.addRow("优化器 (optimizer):", self.combo_optimizer)
        adv_layout.addRow("早停机制 (patience):", self.spin_patience)
        adv_layout.addRow("数据加载线程 (workers):", self.spin_workers)
        adv_layout.addRow("正则化 (dropout):", self.spin_dropout)
        layout.addWidget(adv_group)

        layout.addStretch()

    def _browse_dataset(self):
        directory = QFileDialog.getExistingDirectory(self, "选择数据集目录")
        if directory:
            self.path_edit.setText(directory)
            self.dataset_selected.emit(Path(directory))

    def set_inferred_task(self, task: TaskType):
        idx = self.combo_task.findText(task.value)
        if idx >= 0:
            self.combo_task.setCurrentIndex(idx)

    def get_dataset_path(self) -> Path:
        return Path(self.path_edit.text().strip())

    def get_task_type(self) -> TaskType:
        return TaskType(self.combo_task.currentText())

    def apply_to_train_config(self, config):
        """将所有 UI 参数写入 TrainConfig 实例中"""
        config.backbone = self.combo_backbone.currentText()
        config.epochs = self.spin_epochs.value()
        config.imgsz = self.spin_imgsz.value()
        config.batch = self.spin_batch.value()
        config.device = self.combo_device.currentText()

        # 写入高级参数
        config.lr0 = self.spin_lr0.value()
        config.optimizer = self.combo_optimizer.currentText()
        config.patience = self.spin_patience.value()
        config.workers = self.spin_workers.value()
        config.dropout = self.spin_dropout.value()