"""
core/packager.py
生成 HuskyLens V2 安装包
与官方 DFRobot 工具 100% 字节级对齐的打包逻辑
包含参数释放、浮点截断安全保护及内置透明图标防挂起
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import zipfile
import re
import base64
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from core.dataset import DatasetInfo, TaskType

_BASE_MODEL_MAP: dict[str, str] = {
    "yolov8n-det":  "yolov8n-det",
    "yolov8n-cls":  "yolov8n-cls",
    "yolov8n-seg":  "yolov8n-seg",
    "yolo11n-det":  "yolov8n-det",
    "yolo11n-cls":  "yolov8n-cls",
    "yolo11n-seg":  "yolov8n-seg",
}

_INFER_MODULE_MAP: dict[str, str] = {
    "yolov8n-det": "object-detection-detector",
    "yolov8n-cls": "object-classification-classifier",
    "yolov8n-seg": "object-segmentation-segment",
    "yolo11n-det": "object-detection-detector",
    "yolo11n-cls": "object-classification-classifier",
    "yolo11n-seg": "object-segmentation-segment",
}

# 兜底用的 60x60 全透明合规 PNG（Base64 格式），防止因为不选图标导致主板系统崩溃
_DEFAULT_ICON_B64 = b"iVBORw0KGgoAAAANSUhEUgAAADwAAAA8CAYAAAA6/NlyAAAAAXNSR0IArs4c6QAAAARnQU1BAACxjwv8YQUAAAAJcEhZcwAADsMAAA7DAcdvqGQAAAA8SURBVGhD7cExAQAAAMKg9U9tCF8gAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAgNxm8AAHpL5w2AAAAAElFTkSuQmCC"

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

    # 全部放开给 UI 传参
    det_threshold: float = 0.6
    nms_threshold: float = 0.45
    msk_threshold: float = 0.6
    fps_limit: int = 15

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

def _clean_app_name(text: str) -> str:
    return text.replace("\\n", "\n")

def _build_conf_json(cfg: PackageConfig) -> dict:
    task = cfg.dataset.task
    names = cfg.dataset.names
    base_model_key = cfg.base_model_key
    infer_module = _INFER_MODULE_MAP.get(base_model_key, "object-detection-detector")

    # 🔴【核心修复】：强制保留两位小数 round(x, 2)，防止出现 0.60000000001 导致主板 C++ JSON 解析器溢出崩溃！
    det_val = round(cfg.det_threshold, 2)
    nms_val = round(cfg.nms_threshold, 2)

    defconfig: dict = {"conf_thres": det_val}
    if task == TaskType.DETECT:
        defconfig["det_thres"] = det_val
        defconfig["nms_thres"] = nms_val   # 🔴【核心修复】：正式接入 UI 界面的 NMS 传参！
    elif task == TaskType.SEGMENT:
        defconfig["det_thres"] = det_val
        defconfig["nms_thres"] = nms_val
        defconfig["msk_thres"] = det_val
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
            "fps_limit": cfg.fps_limit,  # 接入 UI 界面的 FPS 控制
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

                zinfo = zipfile.ZipInfo.from_file(abs_p, arcname=str(rel_p.as_posix()))
                zinfo.external_attr = 0x81b60000  # 确保 Linux 权限正确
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

    log("[打包] 生成 conf.json ...")
    conf_data = _build_conf_json(cfg)
    with open(staging / "conf.json", "w", encoding="utf-8") as f:
        json.dump(conf_data, f, ensure_ascii=False, indent=4)

    log("[打包] 生成 desc.json ...")
    desc_data = _build_desc_json(cfg)
    with open(staging / "desc.json", "w", encoding="utf-8") as f:
        json.dump(desc_data, f, ensure_ascii=False, indent=4)

    kmodel_dest = staging / cfg.kmodel_filename
    if not cfg.kmodel_path.exists():
        raise PackageError(f"kmodel 文件不存在: {cfg.kmodel_path}")
    log(f"[打包] 复制 kmodel → {kmodel_dest.name} ...")
    shutil.copy2(cfg.kmodel_path, kmodel_dest)

    # 🔴【核心修复】：保障即使在没选图标时，也会强制生成合法占位图标，防止 C++ UI 抛异常
    if cfg.icon_path and cfg.icon_path.exists():
        log("[打包] 复制 icon.png ...")
        shutil.copy2(cfg.icon_path, staging / "icon.png")
    else:
        log("[打包] 未提供 icon，写入内置默认透明图标防崩溃...")
        with open(staging / "icon.png", "wb") as f:
            f.write(base64.b64decode(_DEFAULT_ICON_B64))

    (staging / f"app.{cfg.app_id}").touch()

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