# --- START OF FILE ui/convert_tab.py ---
from pathlib import Path
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
                             QLabel, QLineEdit, QPushButton, QFileDialog, QDoubleSpinBox, QSpinBox, QFrame)


class ConvertTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.icon_path = None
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

    def _add_field(self, layout, row, col, label, widget, col_span=1):
        lbl = QLabel(label)
        lbl.setStyleSheet("color: #555555; font-size: 12px; font-weight: 500;")
        cell_layout = QVBoxLayout()
        cell_layout.setSpacing(6)
        cell_layout.addWidget(lbl)
        cell_layout.addWidget(widget)
        layout.addLayout(cell_layout, row, col, 1, col_span)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 10, 0, 10)
        layout.setSpacing(20)

        app_card, app_grid = self._create_card("Device Display Info (板端显示)")

        self.edit_name_en = QLineEdit("My Model")
        self.edit_name_zh = QLineEdit("我的模型")
        self.edit_name_tw = QLineEdit("我的模型")

        self.edit_icon = QLineEdit()
        self.edit_icon.setReadOnly(True)
        self.edit_icon.setPlaceholderText("必须选择高清图标 (*.png)")
        self.btn_browse_icon = QPushButton("Browse")
        self.btn_browse_icon.clicked.connect(self._browse_icon)

        icon_box = QHBoxLayout()
        icon_box.addWidget(self.edit_icon)
        icon_box.addWidget(self.btn_browse_icon)

        self._add_field(app_grid, 0, 0, "Name (English)", self.edit_name_en)
        self._add_field(app_grid, 0, 1, "Name (简体中文)", self.edit_name_zh)
        self._add_field(app_grid, 1, 0, "Name (繁体中文)", self.edit_name_tw)

        lbl_icon = QLabel("Icon (60x60 PNG)")
        lbl_icon.setStyleSheet("color: #555555; font-size: 12px; font-weight: 500;")
        icon_layout = QVBoxLayout()
        icon_layout.setSpacing(6)
        icon_layout.addWidget(lbl_icon)
        icon_layout.addLayout(icon_box)
        app_grid.addLayout(icon_layout, 1, 1)

        layout.addWidget(app_card)

        thres_card, thres_grid = self._create_card("Inference Thresholds & FPS")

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

        self._add_field(thres_grid, 0, 0, "Detection Threshold", self.spin_det)
        self._add_field(thres_grid, 0, 1, "NMS Threshold", self.spin_nms)
        self._add_field(thres_grid, 0, 2, "Max FPS Limit", self.spin_fps)

        layout.addWidget(thres_card)
        layout.addStretch()

    def _browse_icon(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "选择图标", "", "Images (*.png)")
        if file_path:
            self.icon_path = Path(file_path)
            self.edit_icon.setText(file_path)

    def get_icon_path(self) -> Path:
        return self.icon_path

    def apply_to_package_config(self, config):
        config.app_name_en = self.edit_name_en.text().strip()
        config.app_name_zh = self.edit_name_zh.text().strip()
        config.app_name_tw = self.edit_name_tw.text().strip()
        config.title_en = config.app_name_en
        config.title_zh = config.app_name_zh
        config.title_tw = config.app_name_tw
        config.det_threshold = self.spin_det.value()
        config.nms_threshold = self.spin_nms.value()
        config.fps_limit = self.spin_fps.value()
        config.icon_path = self.icon_path
# --- END OF FILE ---