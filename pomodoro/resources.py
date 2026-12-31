"""资源文件定位（兼容源码运行、安装包与 PyInstaller 打包）。"""

import os
import sys


def resource_path(*parts):
    """返回资源文件的绝对路径。

    - 源码运行：项目根目录下的相对路径
    - 以 wheel 安装后：pomodoro 包内的 assets 目录（随包分发）
    - PyInstaller 打包后：解压目录（sys._MEIPASS）下的相对路径
    """
    base = getattr(sys, "_MEIPASS", None)
    if base is None:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidate = os.path.join(base, *parts)
    if os.path.exists(candidate):
        return candidate
    # 安装为包后仓库根目录的 assets 不存在，回退到包内资源
    package_base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(package_base, *parts)
