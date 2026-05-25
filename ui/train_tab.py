from pathlib import Path
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
                             QLabel, QLineEdit, QPushButton, QComboBox,
                             QSpinBox, QGroupBox, QFileDialog, QMessageBox)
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

        # ── 2. 核心训练参数区 ──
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
        self.spin_imgsz.setEnabled(False)  # HuskyLens 强制推荐 320
        self.spin_imgsz.setToolTip("HuskyLens V2 要求输入尺寸为 320x320")

        self.spin_batch = QSpinBox()
        self.spin_batch.setRange(-1, 256)
        self.spin_batch.setValue(16)
        self.spin_batch.setToolTip("-1 表示自动计算 (AutoBatch)")

        self.combo_device = QComboBox()
        self.combo_device.addItems(["auto", "cpu", "0"])
        self.combo_device.setToolTip("GPU 设备，auto 为自动选择")

        train_layout.addRow("Backbone:", self.combo_backbone)
        train_layout.addRow("Epochs:", self.spin_epochs)
        train_layout.addRow("图像尺寸 (imgsz):", self.spin_imgsz)
        train_layout.addRow("Batch Size:", self.spin_batch)
        train_layout.addRow("计算设备 (Device):", self.combo_device)
        layout.addWidget(train_group)

        layout.addStretch()

    def _browse_dataset(self):
        directory = QFileDialog.getExistingDirectory(self, "选择数据集目录")
        if directory:
            self.path_edit.setText(directory)
            self.dataset_selected.emit(Path(directory))

    def set_inferred_task(self, task: TaskType):
        """供外部调用以更新自动推断的任务类型"""
        idx = self.combo_task.findText(task.value)
        if idx >= 0:
            self.combo_task.setCurrentIndex(idx)

    def get_dataset_path(self) -> Path:
        return Path(self.path_edit.text().strip())

    def get_task_type(self) -> TaskType:
        return TaskType(self.combo_task.currentText())

    def apply_to_train_config(self, config):
        """将 UI 参数写入 TrainConfig"""
        config.backbone = self.combo_backbone.currentText()
        config.epochs = self.spin_epochs.value()
        config.imgsz = self.spin_imgsz.value()
        config.batch = self.spin_batch.value()
        config.device = self.combo_device.currentText()