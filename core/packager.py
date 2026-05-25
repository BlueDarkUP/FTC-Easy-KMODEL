"""
core/packager.py
生成 HuskyLens V2 安装包
conf.json / desc.json / model.yaml (已移除) / icon.png → zip with md5 suffix
移植自 DFRobot app.py，解耦为纯函数库
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
import zipfile
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from core.dataset import DatasetInfo, TaskType


# ──────────────────────────────────────────────
#  常量映射（与 DFRobot 固件格式对齐）
# ──────────────────────────────────────────────

# backbone+task → DFRobot base_model 字符串
_BASE_MODEL_MAP: dict[str, str] = {
    "yolov8n-det":  "yolov8n-det",
    "yolov8n-cls":  "yolov8n-cls",
    "yolov8n-seg":  "yolov8n-seg",
    "yolo11n-det":  "yolov8n-det",
    "yolo11n-cls":  "yolov8n-cls",
    "yolo11n-seg":  "yolov8n-seg",
}

# base_model → firmware 推理模块名
_INFER_MODULE_MAP: dict[str, str] = {
    "yolov8n-det": "object-detection-detector",
    "yolov8n-cls": "object-classification-classifier",
    "yolov8n-seg": "object-segmentation-segment",
    "yolo11n-det": "object-detection-detector",
    "yolo11n-cls": "object-classification-classifier",
    "yolo11n-seg": "object-segmentation-segment",
}


# ──────────────────────────────────────────────
#  打包配置
# ──────────────────────────────────────────────

@dataclass
class PackageConfig:
    app_name_zh:  str
    app_name_tw:  str
    app_name_en:  str
    title_zh:     str
    title_tw:     str
    title_en:     str
    dataset: DatasetInfo
    kmodel_path: Path
    backbone: str = "yolov8n"
    icon_path: Optional[Path] = None
    output_dir: Path = Path("package_output")
    det_threshold: float = 0.6
    nms_threshold: float = 0.2
    msk_threshold: float = 0.6

    @property
    def base_model_key(self) -> str:
        suffix = self.dataset.task.yolo_model_suffix
        return f"{self.backbone}{suffix}-{self.dataset.task.base_model_tag}"

    @property
    def app_id(self) -> str:
        name = self.app_name_en.replace("\\n", "\n").lower()
        name = re.sub(r"[^a-z0-9]", "_", name)
        name = re.sub(r"_+", "_", name).strip("_")
        return f"dfrobot_{name}"

    @property
    def kmodel_filename(self) -> str:
        return f"{self.app_id}.kmodel"


# ──────────────────────────────────────────────
#  辅助函数
# ──────────────────────────────────────────────

def _clean_app_name(text: str) -> str:
    return text.replace("\\n", "\n")

def _build_conf_json(cfg: PackageConfig) -> dict:
    task = cfg.dataset.task
    names = cfg.dataset.names
    base_model_key = cfg.base_model_key
    infer_module = _INFER_MODULE_MAP.get(base_model_key, "object-detection-detector")

    defconfig: dict = {"conf_thres": cfg.det_threshold}
    if task == TaskType.DETECT:
        defconfig["det_thres"] = cfg.det_threshold
        # 严格遵守官方：目标检测强制设 nms_thres 为 0.2
        defconfig["nms_thres"] = 0.2
    elif task == TaskType.SEGMENT:
        defconfig["det_thres"] = cfg.det_threshold
        defconfig["nms_thres"] = 0.2
        defconfig["msk_thres"] = cfg.det_threshold
    elif task == TaskType.CLASSIFY:
        defconfig["rslt_max_num"] = len(names)

    return {
        "conf": {
            "application": cfg.app_id,
            "defconfig": defconfig,
            "infer_isp": {
                "format": "BG3P",
                "channel": 3,
                "width": 864,
                "height": 486,
            },
            "fps_limit": 15,
            "model_info": [
                {
                    "name": infer_module,
                    "filename": cfg.kmodel_filename,
                }
            ],
            "model_attach": {
                "classes": {
                    "en":    names,
                    "zh-CN": names,
                    "zh-TW": names,
                }
            },
        }
    }

def _build_desc_json(cfg: PackageConfig) -> dict:
    base_model_key = cfg.base_model_key
    desc_base_model = _BASE_MODEL_MAP.get(base_model_key, "yolov8n-det")

    return {
        "desc": {
            "application_name": [
                _clean_app_name(cfg.app_name_en),
                _clean_app_name(cfg.app_name_zh),
                _clean_app_name(cfg.app_name_tw),
            ],
            "application_title": [
                _clean_app_name(cfg.title_en),
                _clean_app_name(cfg.title_zh),
                _clean_app_name(cfg.title_tw),
            ],
            "base_model": desc_base_model,
            "stream": True,
            "version": "0.1",
        }
    }


def _zip_with_md5(source_dir: Path, output_dir: Path, base_name: str) -> Path:
    temp_zip = output_dir / f"{base_name}.zip"
    with zipfile.ZipFile(temp_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, _, files in os.walk(source_dir):
            for fname in files:
                abs_p = Path(root) / fname
                rel_p = abs_p.relative_to(source_dir)

                # 🔴 【核心修复】：手动构造 ZipInfo，强行注入 Linux 读写权限
                zinfo = zipfile.ZipInfo.from_file(abs_p, arcname=str(rel_p.as_posix()))
                # 0x81b60000 代表 -rw-rw-rw- (所有人可读可写)
                zinfo.external_attr = 0x81b60000
                # 强制使用 Deflate 压缩算法 (对应官方包的 compress_type=8)
                zinfo.compress_type = zipfile.ZIP_DEFLATED

                with open(abs_p, "rb") as f:
                    zf.writestr(zinfo, f.read())

    md5 = hashlib.md5()
    with open(temp_zip, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            md5.update(chunk)
    suffix = md5.hexdigest()[:4]
    final = output_dir / f"{base_name}.{suffix}.zip"
    shutil.move(temp_zip, final)
    return final


# ──────────────────────────────────────────────
#  公开 API
# ──────────────────────────────────────────────

class PackageError(Exception):
    pass

def build_package(cfg: PackageConfig, log_fn=None) -> Path:
    def log(msg: str):
        if log_fn:
            log_fn(msg)

    staging = cfg.output_dir / "staging"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)

    # ── conf.json ────────────────────────────
    log("[打包] 生成 conf.json ...")
    conf_data = _build_conf_json(cfg)
    with open(staging / "conf.json", "w", encoding="utf-8") as f:
        json.dump(conf_data, f, ensure_ascii=False, indent=4)

    # ── desc.json ────────────────────────────
    log("[打包] 生成 desc.json ...")
    desc_data = _build_desc_json(cfg)
    with open(staging / "desc.json", "w", encoding="utf-8") as f:
        json.dump(desc_data, f, ensure_ascii=False, indent=4)

    # ── kmodel ───────────────────────────────
    kmodel_dest = staging / cfg.kmodel_filename
    if not cfg.kmodel_path.exists():
        raise PackageError(f"kmodel 文件不存在: {cfg.kmodel_path}")
    log(f"[打包] 复制 kmodel → {kmodel_dest.name} ...")
    shutil.copy2(cfg.kmodel_path, kmodel_dest)

    # ── icon ─────────────────────────────────
    if cfg.icon_path and cfg.icon_path.exists():
        log("[打包] 复制 icon.png ...")
        try:
            from PIL import Image
            img = Image.open(cfg.icon_path).convert("RGBA")
            if img.size != (60, 60):
                img = img.resize((60, 60))
            img.save(staging / "icon.png")
        except ImportError:
            shutil.copy2(cfg.icon_path, staging / "icon.png")
    else:
        # 🔴 【关键修复】：自动生成透明占位图标，防止板端 UI 找不到文件崩溃闪退
        log("[打包] 未提供 icon，自动生成兼容性占位图标...")
        try:
            from PIL import Image
            img = Image.new("RGBA", (60, 60), (0, 0, 0, 0)) # 60x60 全透明占位
            img.save(staging / "icon.png")
        except ImportError:
            (staging / "icon.png").touch()

    # ── 空标识文件 ───────────────────────────
    (staging / f"app.{cfg.app_id}").touch()

    # ── 打 zip ──────────────────────────────
    cfg.output_dir.mkdir(parents=True, exist_ok=True)
    log("[打包] 压缩打包中...")
    zip_path = _zip_with_md5(staging, cfg.output_dir, cfg.app_id)
    log(f"[打包完成] {zip_path}")

    shutil.rmtree(staging)
    return zip_path


from PyQt6.QtCore import QThread, pyqtSignal

class PackageThread(QThread):
    log          = pyqtSignal(str)
    finished_ok  = pyqtSignal(Path)
    finished_err = pyqtSignal(str)

    def __init__(self, config: PackageConfig, parent=None):
        super().__init__(parent)
        self.config = config

    def run(self):
        try:
            result = build_package(self.config, log_fn=lambda msg: self.log.emit(msg))
            self.finished_ok.emit(result)
        except Exception:
            import traceback
            self.finished_err.emit(traceback.format_exc())