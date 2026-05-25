import os
from pathlib import Path
from PyQt6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QTabWidget, QPushButton, QLabel, QProgressBar, QMessageBox, QFileDialog)
from PyQt6.QtCore import Qt

# 引入 Core 逻辑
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
        self.setWindowTitle("FTC Easy HuskyLens - 端到端模型训练与部署工具")

        # 状态追踪
        self.current_dataset_info: DatasetInfo = None
        self.best_pt_path: Path = None
        self.best_onnx_path: Path = None
        self.kmodel_path: Path = None

        self._setup_ui()

    def _setup_ui(self):
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        layout = QVBoxLayout(main_widget)

        # ── 上半部分：配置 Tabs ──
        self.tabs = QTabWidget()
        self.train_tab = TrainTab()
        self.convert_tab = ConvertTab()

        self.tabs.addTab(self.train_tab, "1. 训练配置")
        self.tabs.addTab(self.convert_tab, "2. 部署与打包配置")
        layout.addWidget(self.tabs, stretch=1)

        # 监听数据集选择事件，自动推断 Task
        self.train_tab.dataset_selected.connect(self._on_dataset_selected)

        # ── 下半部分：日志与进度条 ──
        self.log_widget = LogWidget()
        layout.addWidget(self.log_widget, stretch=2)

        # 进度与控制区
        control_layout = QHBoxLayout()

        self.lbl_status = QLabel("就绪")
        self.lbl_status.setMinimumWidth(150)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)

        self.btn_stop = QPushButton("停止")
        self.btn_stop.setMinimumHeight(40)
        self.btn_stop.setEnabled(False)
        self.btn_stop.setStyleSheet("background-color: #e84118;")
        self.btn_stop.clicked.connect(self.stop_pipeline)

        # [新增] 恢复/跳过训练按钮
        self.btn_resume = QPushButton("跳过训练 (直接加载 ONNX)")
        self.btn_resume.setMinimumHeight(40)
        self.btn_resume.setStyleSheet("background-color: #fbc531; color: black;")
        self.btn_resume.clicked.connect(self.resume_from_onnx)

        self.btn_start = QPushButton("一键开始 (训练 ➔ 打包)")
        self.btn_start.setMinimumHeight(40)
        self.btn_start.clicked.connect(self.start_pipeline)

        control_layout.addWidget(self.lbl_status)
        control_layout.addWidget(self.progress_bar, stretch=1)
        control_layout.addWidget(self.btn_stop)
        control_layout.addWidget(self.btn_resume)
        control_layout.addWidget(self.btn_start)
        layout.addLayout(control_layout)

    def log(self, msg: str, is_error=False, is_success=False):
        self.log_widget.append_log(msg, is_error=is_error, is_success=is_success)

    def _on_dataset_selected(self, ds_path: Path):
        self.log(f"正在解析数据集: {ds_path} ...")
        try:
            self.current_dataset_info = load_dataset(ds_path)
            self.train_tab.set_inferred_task(self.current_dataset_info.task)
            self.log(f"解析成功！已自动推断为: {self.current_dataset_info.task.value} 任务", is_success=True)
            self.log(f"类别数: {self.current_dataset_info.num_classes} | 类别列表: {self.current_dataset_info.names}")

            # 校验 HuskyLens V2 的限制
            warnings = validate_for_huskylens(self.current_dataset_info)
            for w in warnings:
                self.log(f"[警告] {w}")
        except DatasetError as e:
            self.log(f"数据集解析失败: {e}", is_error=True)
            self.current_dataset_info = None

    def set_ui_locked(self, locked: bool):
        self.tabs.setEnabled(not locked)
        self.btn_start.setEnabled(not locked)
        self.btn_resume.setEnabled(not locked)
        self.btn_stop.setEnabled(locked)

    def stop_pipeline(self):
        if hasattr(self, 'train_thread') and self.train_thread.isRunning():
            self.log("正在请求停止训练，请稍候...", is_error=True)
            self.train_thread.request_stop()
        else:
            self.log("当前阶段无法立即停止，请等待流程结束或强行关闭程序。", is_error=True)

    # =========================================================
    # 特殊通道：跳过训练
    # =========================================================
    def resume_from_onnx(self):
        """直接加载现有的 ONNX 模型，跳过训练阶段"""
        if not self.current_dataset_info:
            QMessageBox.warning(self, "警告",
                                "请先在上方【训练配置】选项卡中选择数据集路径！\n(转换及打包步骤依然需要解析类别)")
            return

        onnx_path, _ = QFileDialog.getOpenFileName(
            self, "选择已导出的 best.onnx",
            str(Path("runs").resolve()),
            "ONNX Model (*.onnx)"
        )

        if onnx_path:
            self.set_ui_locked(True)
            self.progress_bar.setValue(50)
            # 同步一下用户在界面上选的任务类型
            self.current_dataset_info.task = self.train_tab.get_task_type()
            # 直接触发第3阶段
            self._on_export_success(Path(onnx_path))

    # =========================================================
    # 流水线阶段 1: 准备与启动
    # =========================================================
    def start_pipeline(self):
        if not self.current_dataset_info:
            QMessageBox.warning(self, "错误", "请先选择一个有效的 YOLO 数据集！")
            return

        # 根据用户界面修正 task type
        self.current_dataset_info.task = self.train_tab.get_task_type()

        self.log_widget.clear_log()
        self.set_ui_locked(True)
        self.progress_bar.setValue(0)
        self.lbl_status.setText("阶段 1/4: 模型训练中...")
        self.log("=== 开始端到端自动化流程 ===", is_success=True)

        # 配置 TrainConfig
        train_cfg = TrainConfig(dataset=self.current_dataset_info)
        self.train_tab.apply_to_train_config(train_cfg)
        train_cfg.project = str(Path("runs").resolve())  # 绝对路径
        train_cfg.name = "husky_training"

        # 启动训练线程
        self.train_thread = TrainThread(train_cfg)
        self.train_thread.log.connect(self.log)
        self.train_thread.progress.connect(lambda e, t: self.progress_bar.setValue(int(e / t * 100)))
        self.train_thread.finished_ok.connect(self._on_train_success)
        self.train_thread.finished_err.connect(self._on_pipeline_error)
        self.train_thread.start()

    # =========================================================
    # 流水线阶段 2: 导出为 ONNX
    # =========================================================
    def _on_train_success(self, best_pt: Path):
        self.best_pt_path = best_pt
        self.log(f"训练成功完成，最优权重已保存至: {best_pt}", is_success=True)
        self.lbl_status.setText("阶段 2/4: 导出 ONNX 中...")
        self.progress_bar.setRange(0, 0)  # 跑马灯模式

        self.export_thread = ExportThread(pt_path=self.best_pt_path, imgsz=320)
        self.export_thread.log.connect(self.log)
        self.export_thread.finished_ok.connect(self._on_export_success)
        self.export_thread.finished_err.connect(self._on_pipeline_error)
        self.export_thread.start()

    # =========================================================
    # 流水线阶段 3: nncase 转换为 kmodel
    # =========================================================
    def _on_export_success(self, onnx_path: Path):
        self.best_onnx_path = onnx_path
        self.log(f"ONNX 获取成功: {onnx_path}", is_success=True)
        self.lbl_status.setText("阶段 3/4: nncase 转换中 (耗时较长)...")
        self.progress_bar.setRange(0, 0)

        # 准备转换所需目录
        output_dir = Path("husky_output").resolve()
        output_dir.mkdir(exist_ok=True)
        kmodel_out = output_dir / "model.kmodel"

        conv_cfg = ConvertConfig(
            onnx_path=self.best_onnx_path,
            kmodel_path=kmodel_out,
            dataset_dir=self.current_dataset_info.train_dir  # 用于 PTQ 量化
        )

        self.convert_thread = ConvertThread(conv_cfg)
        self.convert_thread.log.connect(self.log)
        self.convert_thread.finished_ok.connect(self._on_convert_success)
        self.convert_thread.finished_err.connect(self._on_pipeline_error)
        self.convert_thread.start()

    # =========================================================
    # 流水线阶段 4: 打包为 zip
    # =========================================================
    def _on_convert_success(self, kmodel_path: Path):
        self.kmodel_path = kmodel_path
        self.log(f"Kmodel 转换成功: {kmodel_path}", is_success=True)
        self.lbl_status.setText("阶段 4/4: 打包部署文件中...")

        pkg_cfg = PackageConfig(
            app_name_zh="", app_name_tw="", app_name_en="", title_zh="", title_tw="", title_en="",
            dataset=self.current_dataset_info,
            kmodel_path=self.kmodel_path,
            backbone=self.train_tab.combo_backbone.currentText(),
            output_dir=Path("husky_output").resolve()
        )
        self.convert_tab.apply_to_package_config(pkg_cfg)

        self.package_thread = PackageThread(pkg_cfg)
        self.package_thread.log.connect(self.log)
        self.package_thread.finished_ok.connect(self._on_pipeline_success)
        self.package_thread.finished_err.connect(self._on_pipeline_error)
        self.package_thread.start()

    # =========================================================
    # 结束处理
    # =========================================================
    def _on_pipeline_success(self, zip_path: Path):
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)
        self.lbl_status.setText("全流程完成！")
        self.log(f"=== 全部流程执行成功！ ===", is_success=True)
        self.log(f"请将以下文件复制到 HuskyLens 硬盘的 \\storage\\installation_package 目录下：\n{zip_path}",
                 is_success=True)

        self.set_ui_locked(False)
        QMessageBox.information(self, "成功", f"打包完成！\n请将文件复制到HuskyLens：\n{zip_path}")

        # 自动打开输出文件夹
        if os.name == 'nt':
            os.startfile(zip_path.parent)

    def _on_pipeline_error(self, err_msg: str):
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.lbl_status.setText("执行出错")
        self.log(f"!!! 发生错误 !!!\n{err_msg}", is_error=True)
        self.set_ui_locked(False)
        QMessageBox.critical(self, "错误", f"流程执行失败，详情请查看日志。")