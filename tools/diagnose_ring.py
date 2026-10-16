"""进度环/倒计时显示诊断工具。

用途：在真实机器上复现并记录"启动动画 / 点开始"前后每一帧的进度环数据，
把输出贴回给开发者定位。

运行：
    python tools/diagnose_ring.py

它会：
  1. 正常启动番茄钟窗口（和你平时用的一样，不隐藏）；
  2. 每 20ms 记录：时间文字、环的 extent、运行状态、入场动画状态；
  3. 全程采样 4 秒，打印报告并标出任何"单帧跳变"过大的位置。

请在窗口出现后【点击「开始」按钮】（什么时候点都行，建议在启动 1~2 秒后点）。
报告直接整段贴回来即可。
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tkinter as tk  # noqa: E402

from pomodoro.theme import setup_dpi_awareness  # noqa: E402
from pomodoro.ui.app import PomodoroApp  # noqa: E402

SAMPLE_MS = 20
DURATION_S = 4.0
JUMP_THRESHOLD = 60.0


def main():
    setup_dpi_awareness()
    root = tk.Tk()
    app = PomodoroApp(root)

    print("=" * 70)
    print("进度环诊断")
    print("=" * 70)
    print(f"animations(启动动画) = {app.animations}")
    print(f"work_duration        = {app.core.work_duration // 60} 分钟")
    print(f"countdown_mode       = {app.core.countdown_mode}")
    print()
    print("窗口出现后请【点击「开始」按钮】。会采样 4 秒。")
    print("=" * 70)

    samples = []
    t0 = time.perf_counter()
    clicked = {"at": None}

    def sample():
        try:
            raw = app.ring_canvas.itemcget(app.ring_arc, "extent")
        except tk.TclError:
            return
        samples.append({
            "t": round(time.perf_counter() - t0, 3),
            "text": app.ring_canvas.itemcget(app.time_item, "text"),
            "extent": float(raw) if raw else 0.0,
            "running": app.core.is_running,
            "intro_done": app._intro_done,
            "display": round(app.core.display_value(), 3),
        })
        if time.perf_counter() - t0 < DURATION_S:
            root.after(SAMPLE_MS, sample)
        else:
            root.after(100, finish)

    # 监听「开始」按钮点击（不改变原有行为）
    def on_click(_event):
        if clicked["at"] is None:
            clicked["at"] = round(time.perf_counter() - t0, 3)

    app.start_pause_btn.bind("<Button-1>", on_click, add="+")

    def finish():
        print()
        print("=" * 70)
        print("采样结果（extent 为负值，越接近 -360 环越满；0 = 空白环）")
        print("=" * 70)
        print(f"{'t(s)':>7} {'显示':>7} {'extent':>10} {'剩余秒':>9} "
              f"{'运行':>5} {'动画完':>7}  跳变")
        prev = None
        big = []
        for s in samples:
            jump = abs(s["extent"] - prev) if prev is not None else 0.0
            prev = s["extent"]
            flag = ""
            if jump > JUMP_THRESHOLD:
                flag = "  <<<< 大跳变"
                big.append((s, jump))
            mark = ""
            if clicked["at"] is not None and abs(s["t"] - clicked["at"]) < 0.02:
                mark = "  [点开始]"
            print(f"{s['t']:>7.3f} {s['text']:>7} {s['extent']:>10.2f} "
                  f"{s['display']:>9.2f} {str(s['running']):>5} "
                  f"{str(s['intro_done']):>7}"
                  f"{('  %6.2f' % jump) if prev is not None else '        '}"
                  f"{flag}{mark}")

        print()
        print("=" * 70)
        print("结论")
        print("=" * 70)
        if clicked["at"] is None:
            print("！你没有点击「开始」按钮。请重新运行并点击它。")
        else:
            print(f"你在 t={clicked['at']}s 点击了开始")
        if samples:
            print(f"第一帧 extent = {samples[0]['extent']:.2f}"
                  f"（0 = 空白环，会从空白扫满；-360 = 满）")
        if big:
            print(f"\n检测到 {len(big)} 处大跳变（单帧 > {JUMP_THRESHOLD:.0f} 度）：")
            for s, jump in big:
                print(f"   t={s['t']}s  显示={s['text']}  "
                      f"extent={s['extent']:.2f}  跳变={jump:.2f}度  "
                      f"运行={s['running']}  动画完={s['intro_done']}")
        else:
            print(f"\n未检测到单帧 > {JUMP_THRESHOLD:.0f} 度的大跳变。")
        print()
        print("请把以上完整输出贴回给开发者。")
        try:
            root.after(300, root.destroy)
        except tk.TclError:
            pass

    root.after(0, sample)
    root.mainloop()


if __name__ == "__main__":
    main()
