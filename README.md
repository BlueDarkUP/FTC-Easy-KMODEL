# FTC Easy HuskyLens 🚀

**为 HuskyLens V2 (K230) 打造的一站式极简模型训练与部署工作台**

**FTC Easy HuskyLens** 是一款专为 FTC (FIRST Tech Challenge) 队伍及创客开发者设计的 Windows 桌面端应用。它将复杂的深度学习训练与底层硬件编译过程完全黑盒化，用户只需准备好数据集，即可通过现代化的极简图形界面，**一键完成从 YOLO 训练到 HuskyLens V2 固件包生成的全套流水线**。

---

## ✨ 核心特性 (Key Features)

* **🚀 端到端自动化流水线**
集成了 `YOLO 训练 (YOLOv8/11)` -> `ONNX 导出` -> `KModel 底层编译 (nncase)` -> `HuskyLens V2 封包`。全过程零命令行干预，一键直达最终的 `.zip` 刷机包。
* **🎨 现代极简工作台 (Modern Dashboard UI)**
告别传统粗糙的工程师界面。采用低饱和度黑白灰 (Monochrome) 风格，卡片化布局、呼吸感留白、状态胶囊标签与带有平滑微交互的组件，提供极佳的沉浸式操作体验。
* **📦 免环境独立运行 (Zero-Dependency Executable)**
通过深度定制的打包方案拦截动态调用，软件可打包为独立的纯净 `.exe` 程序。**终端用户无需安装 Python、PyTorch 或任何编译器环境**，解压即用。
* **🛡️ 硬件级防崩溃保护**
内置深度优化的 K230 编译配置：自动执行尺寸对齐 (320x320 静态维度锁)、智能处理 JSON 浮点截断防溢出、强制生成默认透明图标以防止主板 UI 线程挂起。
* **📂 全任务类型支持**
智能解析 `data.yaml`，完美兼容并自动推断目标检测 (Detect)、图像分类 (Classify) 与实例分割 (Segment) 任务。

---

## 🛠️ 技术栈 (Tech Stack)

* **前端 GUI**: PyQt6, QSS
* **深度学习框架**: PyTorch, Ultralytics (YOLO)
* **张量编译器**: nncase KPU (v2.10.0)
* **数据处理**: OpenCV-Python, NumPy
* **构建与分发**: PyInstaller

---

## 💻 本地开发与运行 (Development)

如果你希望从源码运行或二次开发本项目：

1. **克隆仓库**
```bash
git clone https://github.com/BlueDarkUP/FTC-Easy-KMODEL.git
cd FTC-Easy-KMODEL

```


2. **配置环境**
运行：
```bash
pip install -r requirements.txt

```


3. **启动应用**
```bash
python main.py

```



---

## 📦 构建免依赖发布版 (Build Executable)

本项目配置了完整的 `.spec` 打包规则，支持将包含 2GB+ 深度学习环境的代码一键编译为独立应用。

1. 清理旧的构建缓存（如果有）：
```bash
rmdir /s /q build dist
```


2. 运行打包命令：
```bash
pyinstaller main.spec
```


3. 打包完成后，进入 `dist/FTC_Easy_HuskyLens` 文件夹，将该文件夹压缩打包即可分发给团队内的任何成员。

---

## 👨‍💻 作者与版权 (Author & License)

* **Author**: BlueDarkUP
* **Copyright**: (C) 2026 BlueDarkUP. All rights reserved.

本项目旨在为机器人社区及 AI 硬件爱好者提供最优雅的端侧部署方案。如有任何问题或建议，欢迎提交 Issue 或 Pull Request！
