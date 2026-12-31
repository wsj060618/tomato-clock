# 番茄钟 · Tomato Clock

[![Release](https://img.shields.io/github/v/release/wsj060618/tomato-clock?style=flat-square&label=release&color=FF6B6B)](https://github.com/wsj060618/tomato-clock/releases)
[![License](https://img.shields.io/github/license/wsj060618/tomato-clock?style=flat-square)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11-0078D6?style=flat-square)](https://github.com/wsj060618/tomato-clock/releases)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square)](https://www.python.org/)
[![CI](https://img.shields.io/github/actions/workflow/status/wsj060618/tomato-clock/ci.yml?branch=main&style=flat-square&label=CI)](https://github.com/wsj060618/tomato-clock/actions/workflows/ci.yml)

> 基于 Python + Tkinter 的轻量番茄钟：倒计时 / 正计时、系统托盘、桌面悬浮球、深浅主题与本地统计。

## 简介

番茄钟是一个面向 Windows 的番茄工作法计时器。程序完全本地运行，不联网、不收集数据；配置与统计保存在用户目录下。界面使用 Tkinter 构建，圆角与图标由 Pillow 自绘，系统托盘由 pystray 提供。

## 界面预览

| 深色主题 | 浅色主题 |
| :---: | :---: |
| ![深色主题](assets/screenshot-dark.png) | ![浅色主题](assets/screenshot-light.png) |

> 截图由 `python tools/make_screenshot.py` 自动生成（需在真实桌面会话中运行）。

## 特性

**计时**
- 倒计时 / 正计时两种模式，可随时切换
- 自定义工作时长、短休息、长休息时长与长休息间隔
- 自动循环 + 长休息，可选阶段结束后自动开始下一阶段

**界面**
- 无边框圆角卡片与环形进度
- 启动时窗口淡入、进度环扫过（可在设置中关闭）
- 深色 / 浅色主题一键切换
- 桌面悬浮球，最小化后可在任意位置查看剩余时间

**统计**
- 今日完成番茄数与专注时长
- 按天汇总的历史记录，含任务明细，支持单条删除与一键清空
- 任务标签，按任务归类统计，每次启动重新开始

**系统集成**
- 系统托盘菜单（需 pystray）
- 阶段结束提示音与浮层通知
- 设置、窗口位置等自动持久化

## 下载

前往 [Releases](https://github.com/wsj060618/tomato-clock/releases/latest) 下载最新版本：

| 类型 | 文件 | 说明 |
| --- | --- | --- |
| 安装版 | `TomatoClock-Setup-v<版本>.exe` | 双击安装，默认安装到 `%LOCALAPPDATA%\Programs\TomatoClock`，创建「番茄钟」开始菜单与桌面快捷方式，可从「应用和功能」卸载 |
| 便携版 | `TomatoClock-Portable-v<版本>.zip` | 解压后运行文件夹内的 `TomatoClock-v<版本>.exe`，无需安装 |

系统要求：Windows 10 / 11（64 位）。

> 程序未进行代码签名，首次运行时 Windows SmartScreen 可能提示“已保护你的电脑”。选择“更多信息 → 仍要运行”即可，之后不再提示。

## 快速开始

### 环境要求
- Python 3.10+
- Tkinter（Python 标准库自带）
- pystray、Pillow（系统托盘与自绘控件；未安装时应用可降级运行）

### 从源码运行

```bash
git clone https://github.com/wsj060618/tomato-clock.git
cd tomato-clock
pip install -r requirements.txt
python main.py
```

也可以按包安装（同时获得 `tomato-clock` 命令，详见 `pyproject.toml`）：

```bash
pip install -e ".[dev]"     # 可编辑安装，附带 build、pyinstaller
tomato-clock                # 等价于 python main.py / python -m pomodoro
```

### 运行测试

```bash
python tools/run_tests.py
```

等价于 `python -m unittest discover -s tests -v`。该脚本会在受限权限环境
（无法写入 `tempfile.mkdtemp()` 目录）下自动改用 `makedirs` 建临时目录，
避免测试因环境问题假失败。

## 使用说明

### 主界面
- **开始 / 暂停**：点击“开始”启动计时，运行中可暂停或继续
- **重置**：将计时器恢复到初始状态
- **任务**：点击顶部任务文字编辑当前任务名称
- **历史记录**：点击统计行（“今日 … ›”）查看按天汇总，含完成数、专注时长与任务明细；默认只显示今天，更早日期点“显示更多”展开；每行“✕”删除该天，右上“清空”删除全部
- **模式切换**：点击“倒计时 / 正计时”切换计时模式
- **主题 / 提示音**：点击标题栏的“◐”“♪”切换
- **最小化 / 关闭**：点击“—”收起为悬浮球，点击“×”退出

### 键盘快捷键
| 按键 | 功能 |
| --- | --- |
| `空格` | 开始 / 暂停 |
| `R` | 重置 |
| `S` | 打开设置 |
| `H` | 查看历史记录 |
| `Esc` | 收起为悬浮球 |

### 悬浮球
- 拖动可移动位置，双击恢复主窗口

### 系统托盘
- 右键托盘图标可显示主界面、收起为小球或退出

## 配置

在设置窗口可调整工作时长、休息时长、长休息时长、长休息间隔、自动开始、提示音、系统托盘、启动动画与主题。

配置与统计数据保存在：

```
%USERPROFILE%\.pomodoro_timer\
├── config.json    # 配置
└── stats.json     # 统计
```

卸载时会弹窗询问是否一并删除该目录（默认保留）。

## 项目结构

```
tomato-clock/
├── main.py                     # 程序入口
├── TomatoClock.spec            # PyInstaller 打包配置
├── pyproject.toml              # 构建配置与依赖声明（setuptools）
├── requirements.txt            # 运行依赖（pip install -r 用）
├── CONTRIBUTING.md             # 贡献指南
├── CODE_OF_CONDUCT.md          # 行为准则
├── version_info.txt            # exe 版本信息（由脚本生成）
├── CHANGELOG.md                # 版本历史
├── .github/                    # CI 工作流与 Issue / PR 模板
├── pomodoro/
│   ├── __main__.py             # python -m pomodoro 入口
│   ├── constants.py            # 常量、默认配置、主题配色
│   ├── theme.py                # 主题、颜色工具与 DPI 缩放
│   ├── storage.py              # 配置 / 统计持久化（原子写入）
│   ├── timer.py                # 计时状态机（纯逻辑，可测试）
│   ├── sound.py                # 提示音
│   ├── tray.py                 # 系统托盘
│   ├── layered.py              # Windows 分层窗口（悬浮球逐像素 alpha）
│   ├── resources.py            # 资源路径（兼容打包）
│   ├── widgets.py              # 自绘控件（Pillow 抗锯齿）
│   └── ui/                     # 界面层
│       ├── app.py              # 主窗口
│       ├── settings_dialog.py  # 设置窗
│       ├── task_dialog.py      # 任务窗
│       ├── history_dialog.py   # 历史记录
│       ├── prompt.py           # 确认框 / 提示框
│       ├── toast.py            # 浮层通知
│       └── floating_ball.py    # 悬浮球
├── assets/
│   ├── tomato.png              # 托盘图标（与 exe 同源）
│   ├── tomato.ico              # exe 图标
│   └── screenshot-*.png        # README 界面截图（由脚本生成）
├── installer/
│   ├── TomatoClock.iss         # Inno Setup 安装脚本
│   └── ChineseSimplified.isl   # 安装向导中文翻译
├── tools/
│   ├── make_icon.py            # 自绘图标生成脚本
│   ├── make_screenshot.py      # 生成 README 界面截图
│   ├── make_version_info.py    # 生成 exe 版本信息
│   ├── run_tests.py            # 运行全部单元测试
│   └── build_release.ps1       # 一键构建（打包 + 便携 zip + 安装包）
└── tests/                      # 单元测试
```

图标为程序自绘；运行 `python tools/make_icon.py` 可重新生成 `assets/tomato.png` / `assets/tomato.ico`，托盘与 exe 使用同一份。

## 开发

### 构建 Python 包

项目元数据、依赖声明与构建配置都在 `pyproject.toml`（setuptools 构建后端，PEP 517），版本号取自 `pomodoro/__init__.py` 的 `__version__`：

```bash
pip install build
python -m build        # 产物输出到 dist/：tomato_clock-<版本>.tar.gz 与 .whl
```

### 构建发布

发布产物包括安装包与便携 zip。一键构建：

```bash
pip install -r requirements.txt pyinstaller
winget install JRSoftware.InnoSetup      # 仅首次，用于编译安装包
powershell -ExecutionPolicy Bypass -File tools\build_release.ps1
```

脚本依次执行：读取 `__version__` → 生成版本信息 → PyInstaller 打包（onedir）→ 压缩便携 zip → 编译安装包。产物：

- `dist/TomatoClock-v<版本>/`：免安装文件夹
- `dist/installer/TomatoClock-Setup-v<版本>.exe`：安装包
- `dist/installer/TomatoClock-Portable-v<版本>.zip`：便携版

单独打包：

```bash
python tools/make_version_info.py
pyinstaller TomatoClock.spec
iscc /DAppVersion=<版本> installer/TomatoClock.iss
```

> 打包采用 **onedir（文件夹）**而非单文件：启动时无需解压到临时目录，启动更快。

### 版本管理

- 版本号唯一来源为 `pomodoro/__init__.py` 的 `__version__`
- 发布流程：更新 `__version__` → 运行 `python tools/make_version_info.py` → 更新 `CHANGELOG.md` → 打标签

```bash
git tag v2.3.0
git push origin main --tags
```

## 参与贡献

欢迎通过 [Issues](https://github.com/wsj060618/tomato-clock/issues) 反馈问题，也欢迎 Fork 后提交 Pull Request。提交前请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)（开发环境、分支与提交规范、测试要求、发布流程）；参与讨论请遵守 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)。CI 配置见 [.github/workflows/ci.yml](.github/workflows/ci.yml)。

## 许可证

本项目基于 [MIT License](LICENSE) 开源，Copyright (c) 2026 wsj060618。
