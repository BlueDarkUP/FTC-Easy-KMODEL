from pathlib import Path
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
                             QLineEdit, QPushButton, QComboBox, QSpinBox,
                             QDoubleSpinBox, QFileDialog, QFrame, QLabel)
from PyQt6.QtCore import pyqtSignal
from core.dataset import TaskType


class TrainTab(QWidget):
    dataset_selected = pyqtSignal(Path)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _create_card(self, title_text: str):
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        title_lbl = QLabel(title_text)
        title_lbl.setStyleSheet("font-size: 15px; font-weight: 600; color: #111111; border: none;")
        layout.addWidget(title_lbl)

        content_layout = QGridLayout()
        content_layout.setHorizontalSpacing(20)
        content_layout.setVerticalSpacing(15)
        layout.addLayout(content_layout)

        return card, content_layout

    def _add_field(self, layout, row, col, label, widget):
        lbl = QLabel(label)
        lbl.setStyleSheet("color: #555555; font-size: 12px; font-weight: 500;")
        cell_layout = QVBoxLayout()
        cell_layout.setSpacing(6)
        cell_layout.addWidget(lbl)
        cell_layout.addWidget(widget)
        layout.addLayout(cell_layout, row, col)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 10, 0, 10)
        layout.setSpacing(20)

        # ── 数据集卡片 ──
        ds_card, ds_layout = self._create_card("Dataset Configuration")

        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("选择包含 data.yaml 的目录")
        self.btn_browse_ds = QPushButton("Browse")
        self.btn_browse_ds.clicked.connect(self._browse_dataset)

        path_box = QHBoxLayout()
        path_box.addWidget(self.path_edit)
        path_box.addWidget(self.btn_browse_ds)

        self.combo_task = QComboBox()
        self.combo_task.addItems([TaskType.DETECT.value, TaskType.CLASSIFY.value, TaskType.SEGMENT.value])

        lbl_path = QLabel("Dataset Path")
        lbl_path.setStyleSheet("color: #555555; font-size: 12px; font-weight: 500;")
        ds_layout.addWidget(lbl_path, 0, 0)
        ds_layout.addLayout(path_box, 1, 0, 1, 2)
        self._add_field(ds_layout, 2, 0, "Inferred Task", self.combo_task)
        layout.addWidget(ds_card)

        # ── 参数卡片组 ──
        params_layout = QHBoxLayout()
        params_layout.setSpacing(20)

        # 基础参数
        train_card, train_grid = self._create_card("Basic Parameters")
        self.combo_backbone = QComboBox()
        self.combo_backbone.addItems(["yolov8n", "yolo11n"])
        self.spin_epochs = QSpinBox()
        self.spin_epochs.setRange(1, 10000)
        self.spin_epochs.setValue(100)
        self.spin_batch = QSpinBox()
        self.spin_batch.setRange(-1, 256)
        self.spin_batch.setValue(16)
        self.spin_imgsz = QSpinBox()
        self.spin_imgsz.setRange(32, 1280)
        self.spin_imgsz.setValue(320)
        self.spin_imgsz.setEnabled(False)
        self.combo_device = QComboBox()
        self.combo_device.addItems(["auto", "cpu", "0", "0,1"])

        self._add_field(train_grid, 0, 0, "Backbone", self.combo_backbone)
        self._add_field(train_grid, 0, 1, "Epochs", self.spin_epochs)
        self._add_field(train_grid, 1, 0, "Batch Size", self.spin_batch)
        self._add_field(train_grid, 1, 1, "Image Size (Locked)", self.spin_imgsz)
        self._add_field(train_grid, 2, 0, "Device", self.combo_device)
        params_layout.addWidget(train_card)

        # 高级参数
        adv_card, adv_grid = self._create_card("Hyperparameters")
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
        self.spin_workers = QSpinBox()
        self.spin_workers.setRange(0, 32)
        self.spin_workers.setValue(8)
        self.spin_dropout = QDoubleSpinBox()
        self.spin_dropout.setRange(0.0, 1.0)
        self.spin_dropout.setSingleStep(0.1)
        self.spin_dropout.setValue(0.0)

        self._add_field(adv_grid, 0, 0, "Init LR (lr0)", self.spin_lr0)
        self._add_field(adv_grid, 0, 1, "Optimizer", self.combo_optimizer)
        self._add_field(adv_grid, 1, 0, "Patience", self.spin_patience)
        self._add_field(adv_grid, 1, 1, "Workers", self.spin_workers)
        self._add_field(adv_grid, 2, 0, "Dropout", self.spin_dropout)
        params_layout.addWidget(adv_card)

        layout.addLayout(params_layout)
        layout.addStretch()

    def _browse_dataset(self):
        directory = QFileDialog.getExistingDirectory(self, "选择数据集")
        if directory:
            self.path_edit.setText(directory)
            self.dataset_selected.emit(Path(directory))

    def set_inferred_task(self, task: TaskType):
        idx = self.combo_task.findText(task.value)
        if idx >= 0: self.combo_task.setCurrentIndex(idx)

    def get_dataset_path(self) -> Path:
        return Path(self.path_edit.text().strip())

    def get_task_type(self) -> TaskType:
        return TaskType(self.combo_task.currentText())

    def apply_to_train_config(self, config):
        config.backbone = self.combo_backbone.currentText()
        config.epochs = self.spin_epochs.value()
        config.imgsz = self.spin_imgsz.value()
        config.batch = self.spin_batch.value()
        config.device = self.combo_device.currentText()
        config.lr0 = self.spin_lr0.value()
        config.optimizer = self.combo_optimizer.currentText()
        config.patience = self.spin_patience.value()
        config.workers = self.spin_workers.value()
        config.dropout = self.spin_dropout.value()