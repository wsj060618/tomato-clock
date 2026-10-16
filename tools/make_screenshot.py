"""生成 README 用的界面截图。

用法：
    python tools/make_screenshot.py

需要真实的 Windows 桌面会话（用 Pillow 的 ImageGrab 抓屏）。
产物：
    assets/screenshot-dark.png    深色主题
    assets/screenshot-light.png   浅色主题

做法：临时把数据目录指向一个空的临时目录，启动应用（不进入 mainloop），
等窗口渲染完成后抓取窗口区域，然后退出。不会动用户真实的配置。
"""

import os
import sys
import tempfile
import time

# 必须先重定向环境再导入 pomodoro：constants 在导入时就把 APP_DIR 绑定了，
# 之后再改 os.environ 不会生效（会读写到用户真实的配置文件）。
_TMP_HOME = tempfile.mkdtemp(prefix="pomodoro_shot_")
os.environ["USERPROFILE"] = _TMP_HOME
os.environ["HOME"] = _TMP_HOME

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "assets")
# 截图前先让界面稳定一会儿（淡入动画结束 + 首帧渲染完成）
SETTLE_SECONDS = 1.2
PAD = 12          # 抓图时向外留一点边，避免圆角被裁
# 圆角外的底色：窗口是圆角卡片，抓屏会把桌面壁纸带进来。
# 用一个与卡片协调的纯色填掉四角，导出图更干净。
CORNER_BG = {"dark": (26, 24, 40), "light": (254, 255, 255)}


def _round_corners(image, theme, radius=20):
    """把图片四角（圆角卡片之外的部分）填成纯色。"""
    from PIL import Image, ImageDraw
    w, h = image.size
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1],
                                           radius=radius, fill=255)
    bg = Image.new("RGB", (w, h), CORNER_BG[theme])
    bg.paste(image, (0, 0), mask)
    return bg


def capture(theme, out_name):
    """启动应用、切到指定主题、抓取窗口，保存 PNG。"""
    import tkinter as tk
    from PIL import ImageGrab

    from pomodoro.theme import setup_dpi_awareness
    from pomodoro.ui.app import PomodoroApp

    setup_dpi_awareness()
    root = tk.Tk()
    app = PomodoroApp(root)
    app.set_theme(theme)
    # 关掉入场淡入，避免抓到半透明窗口
    app.animations = False
    app._cancel_intro()
    app._intro_done = True
    app._apply_alpha(1.0)
    app.render()
    root.update()
    root.deiconify()
    root.lift()
    root.update()

    deadline = time.time() + SETTLE_SECONDS
    while time.time() < deadline:
        root.update()
        time.sleep(0.02)

    root.update_idletasks()
    x, y = root.winfo_x(), root.winfo_y()
    w, h = root.winfo_width(), root.winfo_height()
    # 抓取窗口内容（不含向外留的边），再自己补上干净的四角
    box = (x, y, x + w, y + h)
    image = ImageGrab.grab(bbox=box).convert("RGB")
    image = _round_corners(image, theme)
    out_path = os.path.join(ASSETS, out_name)
    image.save(out_path)
    print(f"  已保存 {out_name}  尺寸={image.size}")

    app._cancel_tick()
    app._cancel_intro()
    root.destroy()
    return out_path


def main():
    os.makedirs(ASSETS, exist_ok=True)
    print("生成界面截图（深色 / 浅色）...")
    capture("dark", "screenshot-dark.png")
    capture("light", "screenshot-light.png")
    print("完成。")
    print()
    print("提示：截图已写入 assets/，请在 README 中引用：")
    print("  ![深色主题](assets/screenshot-dark.png)")


if __name__ == "__main__":
    main()
