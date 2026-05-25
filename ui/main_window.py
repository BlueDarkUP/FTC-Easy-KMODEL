import os
from pathlib import Path
from PyQt6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QTabWidget, QPushButton, QLabel, QProgressBar,
                             QMessageBox, QFileDialog, QFrame, QGraphicsDropShadowEffect)
from PyQt6.QtGui import QColor
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication

from core.dataset import load_dataset, validate_for_huskylens, DatasetError, DatasetInfo
from core.trainer import TrainConfig, TrainThread, ExportThread
from core.convertor import ConvertConfig, ConvertThread
from core.packager import PackageConfig, PackageThread

from ui.train_tab import TrainTab
from ui.convert_tab import ConvertTab
from ui.log_widget import LogWidget


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("FTC Easy HuskyLens - Workspace")

        self.current_dataset_info: DatasetInfo = None
        self.best_pt_path: Path = None
        self.best_onnx_path: Path = None
        self.kmodel_path: Path = None

        self._setup_ui()

    def _setup_ui(self):
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        layout = QVBoxLayout(main_widget)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(20)

        # ── 顶部：状态面板 (Header 卡片) ──
        header_frame = QFrame()
        header_frame.setObjectName("header")
        header_layout = QVBoxLayout(header_frame)
        header_layout.setContentsMargins(20, 16, 20, 16)
        header_layout.setSpacing(12)

        # 标签区 (Capsule Tags)
        tags_layout = QHBoxLayout()
        self.tag_status = QLabel("● Ready")
        self.tag_status.setObjectName("capsule")
        self.tag_dataset = QLabel("No Dataset")
        self.tag_dataset.setObjectName("capsule_outline")
        self.tag_model = QLabel("-")
        self.tag_model.setObjectName("capsule_outline")

        tags_layout.addWidget(self.tag_status)
        tags_layout.addWidget(self.tag_dataset)
        tags_layout.addWidget(self.tag_model)
        tags_layout.addStretch()
        header_layout.addLayout(tags_layout)

        self.lbl_status = QLabel("Waiting for dataset initialization...")
        self.lbl_status.setStyleSheet("font-size: 14px; color: #555555; border: none; margin-top: 4px;")

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFixedHeight(6)
        self.progress_bar.setTextVisible(False)

        header_layout.addWidget(self.lbl_status)
        header_layout.addWidget(self.progress_bar)
        layout.addWidget(header_frame)

        # ── 中部：工作区 ──
        self.tabs = QTabWidget()
        self.train_tab = TrainTab()
        self.convert_tab = ConvertTab()

        self.tabs.addTab(self.train_tab, "Training")
        self.tabs.addTab(self.convert_tab, "Packaging")
        layout.addWidget(self.tabs, stretch=1)

        self.train_tab.dataset_selected.connect(self._on_dataset_selected)

        # ── 下部：终端 (Log) ──
        self.log_widget = LogWidget()
        layout.addWidget(self.log_widget, stretch=2)

        # ── 底部：控制按钮 ──
        control_layout = QHBoxLayout()
        control_layout.setSpacing(16)

        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setFixedHeight(44)
        self.btn_stop.setEnabled(False)

        self.btn_resume = QPushButton("Load ONNX (Skip Train)")
        self.btn_resume.setFixedHeight(44)

        self.btn_start = QPushButton("Start Pipeline")
        self.btn_start.setObjectName("primaryBtn")
        self.btn_start.setFixedHeight(44)

        # 为 Start 按钮添加软阴影 (悬浮立体感)
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(16)
        shadow.setColor(QColor(0, 0, 0, 40))
        shadow.setOffset(0, 4)
        self.btn_start.setGraphicsEffect(shadow)

        self.btn_start.clicked.connect(self.start_pipeline)
        self.btn_resume.clicked.connect(self.resume_from_onnx)
        self.btn_stop.clicked.connect(self.stop_pipeline)

        control_layout.addWidget(self.btn_stop, stretch=1)
        control_layout.addWidget(self.btn_resume, stretch=1)
        control_layout.addWidget(self.btn_start, stretch=3)
        layout.addLayout(control_layout)

    def log(self, msg: str, is_error=False, is_success=False):
        self.log_widget.append_log(msg, is_error=is_error, is_success=is_success)

    def _on_dataset_selected(self, ds_path: Path):
        self.log(f"解析数据集: {ds_path} ...")
        try:
            self.current_dataset_info = load_dataset(ds_path)
            self.train_tab.set_inferred_task(self.current_dataset_info.task)

            # 更新胶囊标签 UI
            self.tag_dataset.setText("Dataset Loaded")
            self.tag_dataset.setStyleSheet("background-color: #E8E8E8; border: none; color: #111111;")
            self.tag_model.setText(self.current_dataset_info.task.value.capitalize())
            self.lbl_status.setText("Dataset ready for pipeline.")

            self.log(f"解析完成 - 推断为 {self.current_dataset_info.task.value} 任务", is_success=True)
        except DatasetError as e:
            self.tag_dataset.setText("Error")
            self.tag_dataset.setStyleSheet("border-color: #FF5555; color: #FF5555;")
            self.log(f"解析失败: {e}", is_error=True)
            self.current_dataset_info = None

    def set_ui_locked(self, locked: bool):
        self.tabs.setEnabled(not locked)
        self.btn_start.setEnabled(not locked)
        self.btn_resume.setEnabled(not locked)
        self.btn_stop.setEnabled(locked)

    def stop_pipeline(self):
        if hasattr(self, 'train_thread') and self.train_thread.isRunning():
            self.log("请求停止训练中...", is_error=True)
            self.train_thread.request_stop()
        else:
            self.log("当前阶段无法打断", is_error=True)

    def resume_from_onnx(self):
        if not self.current_dataset_info:
            QMessageBox.warning(self, "提示", "请先选择数据集路径。")
            return

        onnx_path, _ = QFileDialog.getOpenFileName(
            self, "选择 ONNX 模型", str(Path("runs").resolve()), "ONNX Model (*.onnx)"
        )
        if onnx_path:
            self.tag_status.setText("● Skipped Train")
            self.set_ui_locked(True)
            self.progress_bar.setValue(50)
            self.current_dataset_info.task = self.train_tab.get_task_type()
            self._on_export_success(Path(onnx_path))

    def start_pipeline(self):
        if not self.current_dataset_info:
            QMessageBox.warning(self, "提示", "请先选择有效的数据集。")
            return

        self.current_dataset_info.task = self.train_tab.get_task_type()
        self.log_widget.clear_log()
        self.set_ui_locked(True)
        self.progress_bar.setValue(0)
        self.tag_status.setText("● Running")

        self.lbl_status.setText("Phase 1/4: Neural Network Training")
        self.lbl_status.setStyleSheet("font-weight: 600; color: #111111; border: none;")
        self.log("开始端到端流水线", is_success=True)

        train_cfg = TrainConfig(dataset=self.current_dataset_info)
        self.train_tab.apply_to_train_config(train_cfg)
        train_cfg.project = str(Path("runs").resolve())
        train_cfg.name = "husky_training"

        self.train_thread = TrainThread(train_cfg)
        self.train_thread.log.connect(self.log)
        self.train_thread.progress.connect(lambda e, t: self.progress_bar.setValue(int(e / t * 100)))
        self.train_thread.finished_ok.connect(self._on_train_success)
        self.train_thread.finished_err.connect(self._on_pipeline_error)
        self.train_thread.start()

    def _on_train_success(self, best_pt: Path):
        self.best_pt_path = best_pt
        self.lbl_status.setText("Phase 2/4: Exporting to ONNX")
        self.progress_bar.setRange(0, 0)

        self.export_thread = ExportThread(pt_path=self.best_pt_path, imgsz=320)
        self.export_thread.log.connect(self.log)
        self.export_thread.finished_ok.connect(self._on_export_success)
        self.export_thread.finished_err.connect(self._on_pipeline_error)
        self.export_thread.start()

    def _on_export_success(self, onnx_path: Path):
        self.best_onnx_path = onnx_path

        self.lbl_status.setText("Phase 3/4: Compiling KModel (Do not close)")
        self.progress_bar.setRange(0, 0)
        QApplication.processEvents()

        output_dir = Path("husky_output").resolve()
        output_dir.mkdir(exist_ok=True)
        kmodel_out = output_dir / "model.kmodel"

        conv_cfg = ConvertConfig(onnx_path=self.best_onnx_path, kmodel_path=kmodel_out,
                                 dataset_dir=self.current_dataset_info.train_dir)
        self.convert_thread = ConvertThread(conv_cfg)
        self.convert_thread.log.connect(self.log)
        self.convert_thread.finished_ok.connect(self._on_convert_success)
        self.convert_thread.finished_err.connect(self._on_pipeline_error)
        self.convert_thread.start()

    def _on_convert_success(self, kmodel_path: Path):
        self.kmodel_path = kmodel_path
        self.lbl_status.setText("Phase 4/4: Generating Installation Package")

        pkg_cfg = PackageConfig(app_name_zh="", app_name_tw="", app_name_en="", title_zh="", title_tw="", title_en="",
                                dataset=self.current_dataset_info, kmodel_path=self.kmodel_path,
                                backbone=self.train_tab.combo_backbone.currentText(),
                                output_dir=Path("husky_output").resolve())
        self.convert_tab.apply_to_package_config(pkg_cfg)

        self.package_thread = PackageThread(pkg_cfg)
        self.package_thread.log.connect(self.log)
        self.package_thread.finished_ok.connect(self._on_pipeline_success)
        self.package_thread.finished_err.connect(self._on_pipeline_error)
        self.package_thread.start()

    def _on_pipeline_success(self, zip_path: Path):
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)
        self.tag_status.setText("● Finished")
        self.lbl_status.setText("Pipeline Completed Successfully")
        self.lbl_status.setStyleSheet("font-weight: 600; color: #111111; border: none;")

        self.log(f"流程结束。文件生成于: {zip_path}", is_success=True)
        self.set_ui_locked(False)
        if os.name == 'nt':
            os.startfile(zip_path.parent)

    def _on_pipeline_error(self, err_msg: str):
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.tag_status.setText("● Halted")
        self.lbl_status.setText("Pipeline Halted due to Error")
        self.log(f"异常:\n{err_msg}", is_error=True)
        self.set_ui_locked(False)