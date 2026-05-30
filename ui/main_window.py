import os
from pathlib import Path
from PyQt6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QTabWidget, QLabel, QFileDialog, QFrame,
                             QGraphicsDropShadowEffect, QDialog, QGraphicsOpacityEffect)
from PyQt6.QtGui import QColor
from PyQt6.QtCore import Qt, QPropertyAnimation, QEasingCurve, QPoint
from PyQt6.QtWidgets import QApplication

from core.dataset import load_dataset, validate_for_huskylens, DatasetError, DatasetInfo
from core.trainer import TrainConfig, TrainThread, ExportThread
from core.convertor import ConvertConfig, ConvertThread
from core.packager import PackageConfig, PackageThread

from ui.train_tab import TrainTab
from ui.convert_tab import ConvertTab
from ui.log_widget import LogWidget
from ui.chart_widget import ChartWidget
from ui.animations import AnimatedButton, SmoothProgressBar


class ElegantMessageBox(QDialog):
    def __init__(self, title: str, text: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setModal(True)
        self.setWindowOpacity(0.0)

        self.setMinimumSize(360, 180)
        self.setMaximumSize(420, 260)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(12, 12, 12, 12)

        card = QFrame()
        card.setObjectName("dialogCard")
        card.setStyleSheet(
            "QFrame#dialogCard { background-color: #FFFFFF; border: 1px solid #EAEAEA; border-radius: 14px; }")

        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 0, 0, 30))
        shadow.setOffset(0, 4)
        card.setGraphicsEffect(shadow)

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(22, 22, 22, 22)
        card_layout.setSpacing(14)

        title_label = QLabel(title)
        title_label.setStyleSheet("font-size: 15px; font-weight: 700; color: #111111; border: none;")
        card_layout.addWidget(title_label)

        body_label = QLabel(text)
        body_label.setWordWrap(True)
        body_label.setStyleSheet("font-size: 13px; color: #555555; line-height: 1.5; border: none;")
        card_layout.addWidget(body_label, stretch=1)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        self.ok_button = AnimatedButton("确 认", primary=True)
        self.ok_button.clicked.connect(self.accept)
        btn_layout.addWidget(self.ok_button)

        card_layout.addLayout(btn_layout)
        main_layout.addWidget(card)

    def showEvent(self, event):
        super().showEvent(event)
        # 滑出淡入动画
        self.opacity_anim = QPropertyAnimation(self, b"windowOpacity")
        self.opacity_anim.setDuration(400)
        self.opacity_anim.setStartValue(0.0)
        self.opacity_anim.setEndValue(1.0)
        self.opacity_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self.pos_anim = QPropertyAnimation(self, b"pos")
        self.pos_anim.setDuration(400)
        self.pos_anim.setStartValue(self.pos() + QPoint(0, 30))
        self.pos_anim.setEndValue(self.pos())
        self.pos_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self.opacity_anim.start()
        self.pos_anim.start()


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

        root_layout = QHBoxLayout(main_widget)
        root_layout.setContentsMargins(24, 24, 24, 24)
        root_layout.setSpacing(24)

        left_panel = QWidget()
        layout = QVBoxLayout(left_panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(20)

        header_frame = QFrame()
        header_frame.setObjectName("header")
        header_layout = QVBoxLayout(header_frame)
        header_layout.setContentsMargins(20, 16, 20, 16)
        header_layout.setSpacing(12)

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

        self.progress_bar = SmoothProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFixedHeight(6)
        self.progress_bar.setTextVisible(False)

        header_layout.addWidget(self.lbl_status)
        header_layout.addWidget(self.progress_bar)
        layout.addWidget(header_frame)

        self.tabs = QTabWidget()
        self.train_tab = TrainTab()
        self.convert_tab = ConvertTab()

        self.tabs.addTab(self.train_tab, "Training")
        self.tabs.addTab(self.convert_tab, "Packaging")
        self.tabs.currentChanged.connect(self._on_tab_changed)
        layout.addWidget(self.tabs, stretch=1)

        self.train_tab.dataset_selected.connect(self._on_dataset_selected)

        self.log_widget = LogWidget()
        layout.addWidget(self.log_widget, stretch=2)

        control_layout = QHBoxLayout()
        control_layout.setSpacing(16)

        self.btn_stop = AnimatedButton("Stop")
        self.btn_stop.setFixedHeight(44)
        self.btn_stop.setEnabled(False)

        self.btn_resume = AnimatedButton("Load ONNX (Skip Train)")
        self.btn_resume.setFixedHeight(44)

        self.btn_start = AnimatedButton("Start Pipeline", primary=True)
        self.btn_start.setFixedHeight(44)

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

        self.chart_widget = ChartWidget()

        root_layout.addWidget(left_panel, stretch=5)
        root_layout.addWidget(self.chart_widget, stretch=7)

    def _on_tab_changed(self, index):
        widget = self.tabs.widget(index)
        effect = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(effect)
        self.tab_anim = QPropertyAnimation(effect, b"opacity")
        self.tab_anim.setDuration(350)
        self.tab_anim.setStartValue(0.0)
        self.tab_anim.setEndValue(1.0)
        self.tab_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.tab_anim.start()

    def _animate_label_change(self, label, text, style=None):
        label.setText(text)
        if style: label.setStyleSheet(style)

        effect = QGraphicsOpacityEffect(label)
        label.setGraphicsEffect(effect)
        label.anim = QPropertyAnimation(effect, b"opacity")
        label.anim.setDuration(400)
        label.anim.setStartValue(0.0)
        label.anim.setEndValue(1.0)
        label.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        label.anim.start()

    def _show_elegant_warning(self, title: str, text: str):
        dialog = ElegantMessageBox(title, text, self)
        dialog.exec()

    def _validate_inputs(self) -> bool:
        icon_path = self.convert_tab.get_icon_path()
        if not icon_path or not icon_path.exists():
            self._show_elegant_warning("配置缺失",
                                       "请前往 [Packaging] 标签页上传您的 60x60 PNG 格式图标。\nHuskyLens 固件要求必须拥有图标，否则设备端可能会异常。")
            return False

        name_en = self.convert_tab.edit_name_en.text().strip()
        name_zh = self.convert_tab.edit_name_zh.text().strip()
        name_tw = self.convert_tab.edit_name_tw.text().strip()

        if not name_en or not name_zh or not name_tw:
            self._show_elegant_warning("配置错误", "名称配置项不可为空，请完善 [Packaging] 内的设备显示名称。")
            return False

        def check_english_capitalization(text: str) -> bool:
            for char in text:
                if 'a' <= char <= 'z':
                    return False
                elif 'A' <= char <= 'Z':
                    return True
            return True

        for name, lang in [(name_en, "英文"), (name_zh, "简体"), (name_tw, "繁体")]:
            if not check_english_capitalization(name):
                self._show_elegant_warning("名称格式不合规", f"{lang}名称「{name}」中若含英文，其首个字母必须大写。")
                return False
        return True

    def log(self, msg: str, is_error=False, is_success=False):
        self.log_widget.append_log(msg, is_error=is_error, is_success=is_success)

    def _on_dataset_selected(self, ds_path: Path):
        self.log(f"解析数据集: {ds_path} ...")
        try:
            self.current_dataset_info = load_dataset(ds_path)
            self.train_tab.set_inferred_task(self.current_dataset_info.task)

            self._animate_label_change(self.tag_dataset, "Dataset Loaded",
                                       "background-color: #E8E8E8; color: #111111; border: 1px solid #DDDDDD; border-radius: 12px; padding: 4px 12px; font-size: 11px; font-weight: 600;")
            self._animate_label_change(self.tag_model, self.current_dataset_info.task.value.capitalize())
            self._animate_label_change(self.lbl_status, "Dataset ready for pipeline.")
            self.log(f"解析完成 - 推断为 {self.current_dataset_info.task.value} 任务", is_success=True)
        except DatasetError as e:
            self._animate_label_change(self.tag_dataset, "Error",
                                       "background-color: transparent; color: #FF5555; border: 1px solid #FF5555; border-radius: 12px; padding: 4px 12px; font-size: 11px; font-weight: 600;")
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
            self._show_elegant_warning("操作中止", "请先选择有效的数据集路径。")
            return
        if not self._validate_inputs(): return

        onnx_path, _ = QFileDialog.getOpenFileName(self, "选择 ONNX 模型", str(Path("runs").resolve()),
                                                   "ONNX Model (*.onnx)")
        if onnx_path:
            self._animate_label_change(self.tag_status, "● Skipped Train")
            self.set_ui_locked(True)
            self.progress_bar.setValueSmooth(50)
            self.current_dataset_info.task = self.train_tab.get_task_type()
            self._on_export_success(Path(onnx_path))

    def start_pipeline(self):
        if not self.current_dataset_info:
            self._show_elegant_warning("操作中止", "请先选择有效的数据集。")
            return
        if not self._validate_inputs(): return

        self.current_dataset_info.task = self.train_tab.get_task_type()
        self.log_widget.clear_log()
        self.chart_widget.clear_charts()
        self.set_ui_locked(True)
        self.progress_bar.setValueSmooth(0)

        self._animate_label_change(self.tag_status, "● Running")
        self._animate_label_change(self.lbl_status, "Phase 1/4: Neural Network Training",
                                   "font-weight: 600; color: #111111; border: none; font-size: 14px;")
        self.log("开始端到端流水线", is_success=True)

        train_cfg = TrainConfig(dataset=self.current_dataset_info)
        self.train_tab.apply_to_train_config(train_cfg)
        train_cfg.project = str(Path("runs").resolve())
        train_cfg.name = "husky_training"

        self.train_thread = TrainThread(train_cfg)
        self.train_thread.log.connect(self.log)
        self.train_thread.progress.connect(lambda e, t: self.progress_bar.setValueSmooth(int(e / t * 100)))
        self.train_thread.metrics.connect(self.chart_widget.update_metrics)
        self.train_thread.finished_ok.connect(self._on_train_success)
        self.train_thread.finished_err.connect(self._on_pipeline_error)
        self.train_thread.start()

    def _on_train_success(self, best_pt: Path):
        self.best_pt_path = best_pt
        self._animate_label_change(self.lbl_status, "Phase 2/4: Exporting to ONNX")
        self.progress_bar.setRange(0, 0)

        self.export_thread = ExportThread(pt_path=self.best_pt_path, imgsz=320)
        self.export_thread.log.connect(self.log)
        self.export_thread.finished_ok.connect(self._on_export_success)
        self.export_thread.finished_err.connect(self._on_pipeline_error)
        self.export_thread.start()

    def _on_export_success(self, onnx_path: Path):
        self.best_onnx_path = onnx_path
        self._animate_label_change(self.lbl_status, "Phase 3/4: Compiling KModel (Do not close)")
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
        self._animate_label_change(self.lbl_status, "Phase 4/4: Generating Installation Package")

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
        self.progress_bar.setValueSmooth(100)
        self._animate_label_change(self.tag_status, "● Finished")
        self._animate_label_change(self.lbl_status, "Pipeline Completed Successfully",
                                   "font-weight: 600; color: #111111; border: none; font-size: 14px;")

        self.log(f"流程结束。文件生成于: {zip_path}", is_success=True)
        self.set_ui_locked(False)
        if os.name == 'nt':
            os.startfile(zip_path.parent)

    def _on_pipeline_error(self, err_msg: str):
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValueSmooth(0)
        self._animate_label_change(self.tag_status, "● Halted")
        self._animate_label_change(self.lbl_status, "Pipeline Halted due to Error")
        self.log(f"异常:\n{err_msg}", is_error=True)
        self.set_ui_locked(False)