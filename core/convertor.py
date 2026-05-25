"""
core/convertor.py
ONNX → kmodel 转换线程 (终极修复版：彻底解决维度解析引起的 0xC0000409 闪退及内存溢出)
"""

from __future__ import annotations

import os
import sys
import traceback
import urllib.request
import tempfile
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from PyQt6.QtCore import QThread, pyqtSignal


@dataclass
class ConvertConfig:
    onnx_path:   Path
    kmodel_path: Path
    dataset_dir: Path          # 训练集图片目录

    # compile_options
    target:           str   = "k230"
    input_type:       str   = "uint8"
    input_layout:     str   = "NCHW"
    output_layout:    str   = "NCHW"
    input_range:      list  = field(default_factory=lambda: [0, 1])
    mean:             list  = field(default_factory=lambda: [0.0, 0.0, 0.0])
    std:              list  = field(default_factory=lambda: [1.0, 1.0, 1.0])
    swapRB:           bool  = False
    letterbox_value:  float = 0.0
    preprocess:       bool  = True
    dump_ir:          bool  = False
    dump_asm:         bool  = False
    dump_dir:         str   = "./dump"

    # ptq_options
    calibrate_method:                   str  = "NoClip"
    finetune_weights_method:            str  = "NoFineTuneWeights"
    quant_type:                         str  = "uint8"
    w_quant_type:                       str  = "uint8"
    dump_quant_error:                   bool = False
    dump_quant_error_symmetric_for_signed: bool = False
    quant_scheme:                       str  = ""
    quant_scheme_strict_mode:           bool = False
    export_quant_scheme:                bool = False
    export_weight_range_by_channel:     bool = False

    max_calib_images: int = 200
    input_shape: Optional[list] = None   # [1, 3, H, W]


def _padding_square(img: np.ndarray) -> np.ndarray:
    h, w = img.shape[:2]
    scale = max(h, w)
    pad_top    = (scale - h) // 2
    pad_bottom = (scale - h) - pad_top
    pad_left   = (scale - w) // 2
    pad_right  = (scale - w) - pad_left
    return cv2.copyMakeBorder(img, pad_top, pad_bottom, pad_left, pad_right,
                              cv2.BORDER_CONSTANT, value=[0, 0, 0])


def _process_image(img: np.ndarray, size: int) -> np.ndarray:
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    img = _padding_square(img)
    img = cv2.resize(img, (size, size))
    img = np.transpose(img, (2, 0, 1))       # HWC → CHW
    img = np.expand_dims(img, axis=0)         # → [1,C,H,W]
    return img


def _collect_calib_images(dataset_dir: Path, size: int, max_count: int, log_fn):
    """强制把校准数据集路径展开为绝对路径，清除任何 .. 隐患"""
    abs_dataset_dir = Path(dataset_dir).resolve()
    log_fn(f"[转换] 正在从绝对路径搜索校准图片: {abs_dataset_dir}")

    exts = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
    files = [f for f in abs_dataset_dir.rglob("*") if f.suffix.lower() in exts]
    files = files[:max_count]

    calib = []
    for f in files:
        try:
            raw = np.fromfile(str(f.resolve()), dtype=np.uint8)
            img = cv2.imdecode(raw, cv2.IMREAD_COLOR)
            if img is None:
                continue
            calib.append(_process_image(img, size))
        except Exception:
            continue

    if not calib:
        raise RuntimeError(f"❌ 绝对路径下未找到可读图片，请检查数据集路径：{abs_dataset_dir}")

    return np.array(calib, dtype=np.uint8)


def _setup_nncase_env():
    result = __import__("subprocess").run(
        ["pip", "show", "nncase"], capture_output=True
    )
    line_break = "\r\n" if sys.platform == "win32" else "\n"
    lines = result.stdout.decode(errors="replace").split(line_break)
    loc_lines = [l for l in lines if l.startswith("Location:")]
    if not loc_lines:
        raise RuntimeError("nncase 未安装")
    location = loc_lines[0].split(": ", 1)[1].strip()
    os.environ["PATH"] = os.environ.get("PATH", "") + os.pathsep + location
    os.environ["NNCASE_PLUGIN_PATH"] = location


def _auto_install_dotnet7(log_fn):
    log_fn("[环境修复] 正在从微软官方下载 .NET 7.0 环境...")
    try:
        url = "https://aka.ms/dotnet/7.0/windowsdesktop-runtime-win-x64.exe"
        exe_path = os.path.join(tempfile.gettempdir(), "dotnet7_installer.exe")
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as response, open(exe_path, 'wb') as out_file:
            while True:
                chunk = response.read(8192)
                if not chunk: break
                out_file.write(chunk)
        log_fn("[环境修复] 下载完成，正在静默安装...")
        subprocess.run([exe_path, "/install", "/quiet", "/norestart"], check=True)
        dotnet_path = r"C:\Program Files\dotnet"
        os.environ["PATH"] = os.environ.get("PATH", "") + os.pathsep + dotnet_path
        os.environ["DOTNET_ROOT"] = dotnet_path
        log_fn("[环境修复] .NET 7.0 安装成功！")
        return True
    except Exception as e:
        log_fn(f"[环境修复] 自动安装失败: {e}")
        return False


def convert_onnx_to_kmodel(config: ConvertConfig, log_fn=None):
    def log(msg: str):
        if log_fn: log_fn(msg)

    log("[转换] 初始化 nncase 环境...")
    _setup_nncase_env()

    try:
        import nncase  # noqa: PLC0415
    except RuntimeError as e:
        if "hostfxr" in str(e):
            log("[转换] 致命错误：缺少 .NET 7.0 运行时核心 (0x80008096)。")
            success = _auto_install_dotnet7(log)
            if success:
                raise RuntimeError("✅ .NET 7.0 安装成功！请重新点击【跳过训练】按钮重新转换！")
            else:
                raise e
        else:
            raise e

    abs_onnx_path = Path(config.onnx_path).resolve()
    abs_kmodel_path = Path(config.kmodel_path).resolve()

    # 🔴 【关键修复】：跳过危险的动态维度解析，强制定死 K230 标准单图输入 [1, 3, 320, 320]
    config.input_shape = [1, 3, 320, 320]
    size = 320
    log(f"[转换] 强制设定 K230 标准输入维度: {config.input_shape}")

    # ── 收集校准图片 (绝对路径模式) ──
    calib_np = _collect_calib_images(config.dataset_dir, size, config.max_calib_images, log)
    log(f"[转换] 实际成功载入量化校准图片数: {calib_np.shape[0]}")

    # ── compile_options ──
    co = nncase.CompileOptions()
    co.target           = config.target
    co.dump_ir          = config.dump_ir
    co.dump_asm         = config.dump_asm
    co.dump_dir         = config.dump_dir
    co.input_file       = ""
    co.preprocess       = config.preprocess
    co.input_type       = config.input_type
    co.input_shape      = config.input_shape
    co.input_range      = config.input_range
    co.input_layout     = config.input_layout
    co.swapRB           = config.swapRB
    co.mean             = config.mean
    co.std              = config.std
    co.letterbox_value  = config.letterbox_value
    co.output_layout    = config.output_layout

    # ── PTQ options ──
    ptq = nncase.PTQTensorOptions()
    ptq.calibrate_method                    = config.calibrate_method
    ptq.finetune_weights_method             = config.finetune_weights_method
    ptq.quant_type                          = config.quant_type
    ptq.w_quant_type                        = config.w_quant_type
    ptq.dump_quant_error                    = config.dump_quant_error
    ptq.dump_quant_error_symmetric_for_signed = config.dump_quant_error_symmetric_for_signed
    ptq.quant_scheme                        = config.quant_scheme
    ptq.quant_scheme_strict_mode            = config.quant_scheme_strict_mode
    ptq.export_quant_scheme                 = config.export_quant_scheme
    ptq.export_weight_range_by_channel      = config.export_weight_range_by_channel
    ptq.samples_count                       = calib_np.shape[0]
    ptq.set_tensor_data([calib_np])

    # ── 编译 ──
    log("[转换] 创建编译器并注入配置...")
    compiler = nncase.Compiler(co)

    log(f"[转换] 导入 ONNX 模型: {abs_onnx_path}")
    with open(abs_onnx_path, "rb") as f:
        compiler.import_onnx(f.read(), nncase.ImportOptions())

    log("[转换] 正在执行量化校准核心计算 (核心编译中，请勿关闭程序)...")
    compiler.use_ptq(ptq)
    compiler.compile()

    log(f"[转换] 编译成功，写出二进制格式 kmodel...")
    abs_kmodel_path.parent.mkdir(parents=True, exist_ok=True)
    with open(abs_kmodel_path, "wb") as f:
        f.write(compiler.gencode_tobytes())

    # 【终极防呆双保险】检查输出大小，确保不是 0KB
    if abs_kmodel_path.stat().st_size == 0:
        raise RuntimeError("❌ 转换出的 kmodel 文件体积为 0 字节，转换实质失败！")

    log(f"[转换完成] Kmodel生成尺寸: {abs_kmodel_path.stat().st_size / 1024 / 1024:.2f} MB")
    return abs_kmodel_path


class ConvertThread(QThread):
    log          = pyqtSignal(str)
    finished_ok  = pyqtSignal(Path)
    finished_err = pyqtSignal(str)

    def __init__(self, config: ConvertConfig, parent=None):
        super().__init__(parent)
        self.config = config

    def run(self):
        try:
            result = convert_onnx_to_kmodel(
                self.config,
                log_fn=lambda msg: self.log.emit(msg),
            )
            self.finished_ok.emit(result)
        except Exception:
            self.finished_err.emit(traceback.format_exc())