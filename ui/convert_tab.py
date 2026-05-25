from pathlib import Path
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
                             QLabel, QLineEdit, QPushButton, QGroupBox, QFileDialog, QDoubleSpinBox, QSpinBox)

class ConvertTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.icon_path = None
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # ── 1. 应用程序信息 ──
        app_group = QGroupBox("1. 应用程序信息 (HuskyLens 显示)")
        app_layout = QFormLayout(app_group)

        self.edit_name_en = QLineEdit("My Model")
        self.edit_name_zh = QLineEdit("我的模型")
        self.edit_name_tw = QLineEdit("我的模型")

        self.edit_icon = QLineEdit()
        self.edit_icon.setReadOnly(True)
        self.edit_icon.setPlaceholderText("可选: 60x60 PNG (透明背景白线图标)")
        self.btn_browse_icon = QPushButton("浏览...")
        self.btn_browse_icon.clicked.connect(self._browse_icon)
        icon_box = QHBoxLayout()
        icon_box.addWidget(self.edit_icon)
        icon_box.addWidget(self.btn_browse_icon)

        app_layout.addRow("应用名称 (English):", self.edit_name_en)
        app_layout.addRow("应用名称 (简体中文):", self.edit_name_zh)
        app_layout.addRow("应用名称 (繁体中文):", self.edit_name_tw)
        app_layout.addRow("应用图标 (Icon):", icon_box)
        layout.addWidget(app_group)

        # ── 2. 推理及系统配置 ──
        thres_group = QGroupBox("2. 默认推理阈值及系统限制")
        thres_layout = QFormLayout(thres_group)

        self.spin_det = QDoubleSpinBox()
        self.spin_det.setRange(0.01, 1.0)
        self.spin_det.setSingleStep(0.05)
        self.spin_det.setValue(0.60)

        self.spin_nms = QDoubleSpinBox()
        self.spin_nms.setRange(0.01, 1.0)
        self.spin_nms.setSingleStep(0.05)
        self.spin_nms.setValue(0.45)

        self.spin_fps = QSpinBox()
        self.spin_fps.setRange(1, 60)
        self.spin_fps.setValue(15)
        self.spin_fps.setToolTip("限制最大帧率，建议 15-30")

        thres_layout.addRow("检测阈值 (det_thres):", self.spin_det)
        thres_layout.addRow("NMS阈值 (nms_thres):", self.spin_nms)
        thres_layout.addRow("帧率限制 (fps_limit):", self.spin_fps)
        layout.addWidget(thres_group)

        # ── 3. nncase 高级参数 ──
        nncase_group = QGroupBox("3. 转换引擎 (nncase)")
        nncase_layout = QVBoxLayout(nncase_group)
        lbl_info = QLabel("本工具将自动执行 PTQ 8-bit 量化并转换为 kmodel 格式。\n"
                          "参数已锁定为 HuskyLens V2 官方要求：\n"
                          "- Input Shape: [1, 3, 320, 320]")
        lbl_info.setStyleSheet("color: #718093;")
        nncase_layout.addWidget(lbl_info)
        layout.addWidget(nncase_group)

        layout.addStretch()

    def _browse_icon(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "选择应用图标", "", "Images (*.png *.jpg *.jpeg)")
        if file_path:
            self.icon_path = Path(file_path)
            self.edit_icon.setText(file_path)

    def apply_to_package_config(self, config):
        config.app_name_en = self.edit_name_en.text().strip()
        config.app_name_zh = self.edit_name_zh.text().strip()
        config.app_name_tw = self.edit_name_tw.text().strip()
        config.title_en = config.app_name_en
        config.title_zh = config.app_name_zh
        config.title_tw = config.app_name_tw

        config.det_threshold = self.spin_det.value()
        config.nms_threshold = self.spin_nms.value()
        config.fps_limit = self.spin_fps.value()  # 传递UI参数
        config.icon_path = self.icon_path