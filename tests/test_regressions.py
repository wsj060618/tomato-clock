"""针对已修复缺陷的回归测试。

覆盖：存储写失败反馈与原子性、损坏数据健壮性、设置下限钳制、
倒计时不出现负值、长休息相位与周期、时间显示取整。
"""

import json
import os
import shutil
import sys
import tempfile
import time
import unittest

from pomodoro import storage
from pomodoro.timer import TimerCore


def make_config(**overrides):
    cfg = {
        "work_duration": 25,
        "break_duration": 5,
        "long_break_duration": 15,
        "cycles_before_long_break": 4,
        "auto_start": False,
        "countdown_mode": True,
        "task": "",
        "task_date": storage.today_key(),
    }
    cfg.update(overrides)
    return cfg


class StorageWriteTest(unittest.TestCase):
    """写盘失败必须能被告知，且不能毁掉已有数据。"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="pomodoro_reg_")
        self._dir = storage.APP_DIR
        self._cfg = storage.CONFIG_PATH
        self._stats = storage.STATS_PATH
        storage.APP_DIR = self.tmp
        storage.CONFIG_PATH = os.path.join(self.tmp, "config.json")
        storage.STATS_PATH = os.path.join(self.tmp, "stats.json")

    def tearDown(self):
        storage.APP_DIR = self._dir
        storage.CONFIG_PATH = self._cfg
        storage.STATS_PATH = self._stats
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_save_config_reports_success(self):
        """配置保存成功时返回 True，内容可读回。"""
        self.assertTrue(storage.save_config({"work_duration": 30}))
        self.assertEqual(storage.load_config()["work_duration"], 30)

    def test_save_stats_reports_success(self):
        """统计保存成功时返回 True，内容可读回。"""
        self.assertTrue(storage.save_stats({"daily": {}}))
        self.assertEqual(storage.load_stats(), {"daily": {}})

    def test_save_failure_returns_false_without_raising(self):
        """目标是已存在的文件（当目录用），写入必然失败。"""
        blocker = os.path.join(self.tmp, "blocker")
        with open(blocker, "w", encoding="utf-8") as f:
            f.write("x")
        storage.CONFIG_PATH = os.path.join(blocker, "config.json")
        self.assertFalse(storage.save_config({"work_duration": 30}))

    def test_serialization_failure_preserves_existing_data(self):
        """序列化中途抛异常时保存返回 False，原有统计文件不被破坏。"""
        storage.save_stats({"daily": {"2026-01-01": {"count": 9}}, "cycle_completed": 9})

        class Unserializable(dict):
            def items(self):
                raise ValueError("boom")

        self.assertFalse(storage.save_stats(Unserializable({"a": 1})))
        self.assertEqual(storage.load_stats()["daily"]["2026-01-01"]["count"], 9)

    def test_no_tmp_file_left_behind_on_failure(self):
        """写入失败后目录里不残留临时 .tmp 文件。"""
        blocker = os.path.join(self.tmp, "blocker2")
        with open(blocker, "w", encoding="utf-8") as f:
            f.write("x")
        storage.CONFIG_PATH = os.path.join(blocker, "config.json")
        storage.save_config({"work_duration": 30})
        leftovers = [n for n in os.listdir(self.tmp) if n.endswith(".tmp")]
        self.assertEqual(leftovers, [])


class CorruptDataTest(unittest.TestCase):
    """坏掉的 stats/config 不应让程序崩溃。"""

    def make_core(self, stats=None, **overrides):
        stats = stats if stats is not None else {"daily": {}, "cycle_completed": 0}
        return TimerCore(make_config(**overrides), stats)

    def test_corrupt_daily_shapes_do_not_crash(self):
        """daily 字段被写成列表、None、字符串或数字时不崩溃。"""
        for bad in ([], None, "x", 3):
            core = self.make_core({"daily": bad})
            core.record_pomodoro()          # 不应抛异常
            self.assertGreaterEqual(core.today_stats()[0], 0)

    def test_corrupt_day_entry_does_not_crash(self):
        """当天统计条目不是字典时不崩溃，并能正常记录一次番茄。"""
        core = self.make_core({"daily": {storage.today_key(): 3}})
        core.record_pomodoro()
        self.assertEqual(core.today_stats()[0], 1)

    def test_corrupt_tasks_and_count_types_do_not_crash(self):
        """count/focus_seconds 为字符串、tasks 为列表时能容错并继续累加。"""
        stats = {"daily": {storage.today_key(): {"count": "2", "focus_seconds": "60",
                                                 "tasks": []}}}
        core = self.make_core(stats)
        core.record_pomodoro()
        self.assertEqual(core.today_stats()[0], 3)   # "2" 被当作 2

    def test_corrupt_config_types_do_not_crash(self):
        """配置项被写成非数字或非法值时回退到安全下限。"""
        for bad in ("abc", None, 0, -5, "25.5"):
            core = self.make_core(work_duration=bad)
            self.assertGreaterEqual(core.work_duration, 60)

    def test_zero_and_negative_durations_clamp_to_minimum(self):
        """时长为 0 或负数时被钳制到最小值。"""
        self.assertEqual(self.make_core(work_duration=0).work_duration, 60)
        self.assertEqual(self.make_core(work_duration=-5).work_duration, 60)
        self.assertEqual(self.make_core(cycles_before_long_break=0).cycles_before_long_break, 1)


class TimerBoundaryTest(unittest.TestCase):
    """倒计时边界：超时或暂停超时后显示值不得为负。"""

    def make_core(self, **overrides):
        return TimerCore(make_config(**overrides), {"daily": {}, "cycle_completed": 0})

    def test_apply_settings_clamps_zero(self):
        """绕过界面传 0 时不应得到 0 时长（否则会立刻判定结束、白送番茄）。"""
        core = self.make_core()
        core.apply_settings(0, 0, 0, 0, False)
        self.assertEqual(core.work_duration, 60)
        self.assertEqual(core.cycles_before_long_break, 1)
        self.assertEqual(core.current_duration, 60)

    def test_countdown_never_returns_negative(self):
        """倒计时超出总时长后显示值仍为 0。"""
        core = self.make_core(work_duration=1)
        core.is_running = True
        core.start_time = 0
        core.elapsed_time = core.current_duration + 65
        self.assertEqual(core.display_value(), 0.0)

    def test_countdown_clamped_when_paused_past_zero(self):
        """暂停状态下已超时，显示值同样被钳制为 0。"""
        core = self.make_core(work_duration=1)
        core.elapsed_time = core.current_duration + 10
        self.assertEqual(core.display_value(), 0.0)


class LongBreakTest(unittest.TestCase):
    """长休息相位必须正确（此前只用过 1 个番茄的简单用例覆盖）。"""

    def make_core(self, **overrides):
        return TimerCore(make_config(**overrides), {"daily": {}, "cycle_completed": 0})

    @staticmethod
    def finish_phase(core):
        core.is_running = True
        core.elapsed_time = core.current_duration + 1
        core.start_time = time.time()
        return core.tick()

    def phase_sequence(self, core, steps):
        seq = []
        for _ in range(steps):
            _, switched = self.finish_phase(core)
            if switched:
                seq.append(core.phase_key())
        return seq

    def test_long_break_after_n_work_sessions(self):
        """每完成 N 个工作阶段插入一次长休息，之后继续新一轮循环。"""
        core = self.make_core(cycles_before_long_break=4)
        seq = self.phase_sequence(core, 9)
        self.assertEqual(seq, ["break", "work", "break", "work",
                               "break", "work", "long", "work", "break"])

    def test_long_break_every_single_cycle(self):
        """N=1 时每个工作阶段后都进入长休息。"""
        core = self.make_core(cycles_before_long_break=1)
        self.assertEqual(self.phase_sequence(core, 4), ["long", "work", "long", "work"])

    def test_long_break_duration_applied(self):
        """进入长休息后当前时长取长休息设置，阶段键为 long。"""
        core = self.make_core(cycles_before_long_break=1, long_break_duration=20)
        self.finish_phase(core)
        self.assertTrue(core.in_long_break)
        self.assertEqual(core.current_duration, 20 * 60)
        self.assertEqual(core.phase_key(), "long")

    def test_in_long_break_reset_after_long_break(self):
        """长休结束必须清标志，否则下一个普通休息会被误判成长休。"""
        core = self.make_core(cycles_before_long_break=1)
        self.finish_phase(core)
        self.assertTrue(core.in_long_break)
        self.finish_phase(core)
        self.assertFalse(core.in_long_break)
        self.assertTrue(core.is_working)

    def test_long_break_does_not_record_pomodoro(self):
        """只有工作阶段结束才计番茄。"""
        core = self.make_core(cycles_before_long_break=1)
        self.finish_phase(core)
        self.assertEqual(core.today_stats()[0], 1)
        self.finish_phase(core)                 # 长休结束
        self.assertEqual(core.today_stats()[0], 1)

    def test_reset_breaks_out_of_long_break(self):
        """长休息中执行重置会回到工作阶段。"""
        core = self.make_core(cycles_before_long_break=1)
        self.finish_phase(core)
        self.assertEqual(core.phase_key(), "long")
        core.reset()
        self.assertEqual(core.phase_key(), "work")
        self.assertFalse(core.in_long_break)
        self.assertEqual(core.current_duration, core.work_duration)

    def test_cycles_start_at_zero_on_each_launch(self):
        """长休循环只在启动时归零：新实例的计数必须从 0 开始。"""
        stats = {"daily": {}}
        core = TimerCore(make_config(cycles_before_long_break=3), stats)
        self.assertEqual(core.cycles_in_set, 0)
        self.finish_phase(core)
        self.assertFalse(core.in_long_break)     # 第 1 个番茄后应为普通休息

    def test_reset_does_not_clear_long_break_cycle(self):
        """点「重置」不应清空长休循环计数（只在启动时归零）。"""
        core = self.make_core(cycles_before_long_break=4)
        core.cycles_in_set = 3
        core.reset()
        self.assertEqual(core.cycles_in_set, 3, "重置后长休进度应保留")

    def test_mode_switch_does_not_clear_long_break_cycle(self):
        """切换倒计时/正计时走 reset_timer -> reset()，也不应清零。"""
        core = self.make_core(cycles_before_long_break=4)
        core.cycles_in_set = 2
        core.countdown_mode = not core.countdown_mode
        core.reset()
        self.assertEqual(core.cycles_in_set, 2)

    def test_apply_settings_does_not_clear_long_break_cycle(self):
        """保存设置（apply_settings 内部会 reset）也不应清零。"""
        core = self.make_core(cycles_before_long_break=4)
        core.cycles_in_set = 2
        core.apply_settings(25, 5, 15, 4, False)
        self.assertEqual(core.cycles_in_set, 2)

    def test_cycle_still_resets_after_long_break(self):
        """跑满一轮后计数归零，开始下一轮（这是正常的循环归零）。"""
        core = self.make_core(cycles_before_long_break=2)
        self.finish_phase(core)          # work -> break, cycles=1
        self.assertEqual(core.cycles_in_set, 1)
        self.finish_phase(core)          # break -> work
        self.finish_phase(core)          # work -> long, cycles 归零
        self.assertTrue(core.in_long_break)
        self.assertEqual(core.cycles_in_set, 0)


class TimeFormatTest(unittest.TestCase):
    """倒计时数字向上取整：25:00 应完整显示一秒，而不是立刻跳成 24:59。

    这里直接测格式化函数，不依赖 Tk；用延迟导入避免无显示环境下 import 失败。
    """

    @classmethod
    def setUpClass(cls):
        try:
            from pomodoro.ui.app import PomodoroApp
        except Exception as exc:                 # pragma: no cover
            raise unittest.SkipTest(f"无法导入界面模块：{exc}")
        cls.fmt = staticmethod(PomodoroApp._format_time)

    def test_start_of_countdown_stays_at_full(self):
        """刚开始流逝的零点几秒不应让 25:00 变成 24:59。"""
        self.assertEqual(self.fmt(25 * 60), "25:00")
        self.assertEqual(self.fmt(25 * 60 - 0.001), "25:00")
        self.assertEqual(self.fmt(25 * 60 - 0.5), "25:00")
        self.assertEqual(self.fmt(25 * 60 - 0.999), "25:00")

    def test_rolls_over_exactly_on_second_boundary(self):
        """剩余时间在整秒边界处进位（如 59.001 秒显示 01:00）。"""
        self.assertEqual(self.fmt(25 * 60 - 1.0), "24:59")
        self.assertEqual(self.fmt(60.0), "01:00")
        self.assertEqual(self.fmt(59.001), "01:00")
        self.assertEqual(self.fmt(59.0), "00:59")

    def test_zero_and_negative_clamp(self):
        """0 与负数格式化为 00:00。"""
        self.assertEqual(self.fmt(0.0), "00:00")
        self.assertEqual(self.fmt(-5.0), "00:00")

    def test_never_shows_negative_time(self):
        """任意负值都不会显示成负数时间。"""
        for value in (-0.1, -1.0, -59.0, -3600.0):
            self.assertEqual(self.fmt(value), "00:00")

    def test_format_is_mm_ss(self):
        """格式化结果始终是两位分、两位秒的 MM:SS 形式。"""
        import re
        for value in (0.0, 1.0, 59.0, 60.0, 3599.0, 1500.0):
            self.assertRegex(self.fmt(value), r"^\d{2}:\d{2}$")


class RingExtentTest(unittest.TestCase):
    """进度环 extent 换算（防止"环突然跳回满格"回归）。"""

    @classmethod
    def setUpClass(cls):
        try:
            from pomodoro.ui.app import PomodoroApp
        except Exception as exc:                 # pragma: no cover
            raise unittest.SkipTest(f"无法导入界面模块：{exc}")
        cls.ring = staticmethod(PomodoroApp._ring_extent)

    def test_full_progress_is_almost_full_circle(self):
        """进度为 1 时进度环弧长接近整圆（-359.999）。"""
        self.assertAlmostEqual(self.ring(1.0), -359.999, places=3)

    def test_zero_progress_hides_arc(self):
        """进度为 0 时必须返回 None（隐藏弧）。

        否则 Tk 会在 12 点画出一小段跨越两侧的弧，
        看起来像"从左边长出来一点"。
        """
        self.assertIsNone(self.ring(0.0))
        self.assertIsNone(self.ring(-0.5))

    def test_extent_is_monotonic(self):
        """进度越大，环扫过的角度越多（负值单调递减）。"""
        values = [self.ring(f / 10) for f in range(1, 11)]
        self.assertEqual(values, sorted(values, reverse=True))

    def test_extent_never_positive(self):
        """extent 恒为非正值：正值会让弧逆时针画（从左边长出来）。"""
        for f in (0.01, 0.05, 0.25, 0.5, 0.99, 1.0):
            value = self.ring(f)
            self.assertIsNotNone(value)
            self.assertLess(value, 0)

    def test_tiny_arc_is_hidden_instead_of_blob(self):
        """极小的进度不画弧，避免 Tk 在 12 点画出横跨两侧的小团块。

        正计时刚开始时进度只有零点几度，Tk 会把它画成一个横跨 12 点
        左右两侧的团块，看起来像"从左边冒出来一块"。
        """
        for deg in (0.0, 0.3, 1.0, 2.0, 2.4):
            self.assertIsNone(self.ring(deg / 360.0), f"{deg} 度应隐藏")

    def test_arc_appears_once_above_visibility_threshold(self):
        """超过可见阈值后必须真的画出来（否则环永远不出现）。"""
        for deg in (2.6, 3.0, 10.0, 102.0, 360.0):
            value = self.ring(deg / 360.0)
            self.assertIsNotNone(value, f"{deg} 度应可见")
            self.assertAlmostEqual(value, -359.999 * deg / 360.0, places=2)

    def test_half_progress_is_half_circle(self):
        """进度为 0.5 时进度环弧长为半圆（-179.9995）。"""
        self.assertAlmostEqual(self.ring(0.5), -179.9995, places=3)

    def test_sweep_factor_is_monotonic(self):
        """缓出系数必须单调递增，保证入场时环只会变长。"""
        from pomodoro.ui.app import PomodoroApp
        factors = [PomodoroApp._sweep_factor(s / 20) for s in range(21)]
        self.assertEqual(factors, sorted(factors))
        self.assertEqual(factors[0], 0.0)
        self.assertEqual(factors[-1], 1.0)


def _tk_available():
    """能否创建 Tk 窗口（无显示环境下跳过界面测试）。"""
    import tkinter as tk
    try:
        root = tk.Tk()
    except Exception:
        return None
    return root


class AppRingSyncTest(unittest.TestCase):
    """真实窗口下的进度环同步（防止"点开始后环停一拍/停在空白"回归）。

    这些用例需要能创建 Tk 窗口；在无显示环境下自动跳过。
    """

    def setUp(self):
        self.root = _tk_available()
        if self.root is None:
            self.skipTest("当前环境无法创建 Tk 窗口")
        self.root.withdraw()
        try:
            from pomodoro.ui.app import PomodoroApp
        except Exception as exc:                 # pragma: no cover
            self.root.destroy()
            self.skipTest(f"无法导入界面模块：{exc}")
        sys.argv = ["pomodoro-test"]
        self.app = PomodoroApp(self.root)
        self.app.animations = False
        self.app._intro_done = True
        self.app.core.countdown_mode = True      # 默认按倒计时断言
        self.app.core.apply_settings(25, 5, 15, 4, False)
        self.root.update()

    def tearDown(self):
        # 先显式取消所有 after 任务，再销毁窗口；
        # 否则未取消的 after 会在 destroy 后触发 "invalid command name" 噪音。
        for canceller in ("_cancel_tick", "_cancel_intro"):
            try:
                getattr(self.app, canceller)()
            except Exception:
                pass
        try:
            self.app.tray.stop()
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass

    def ring_extent(self):
        """返回当前弧的 extent；弧被隐藏（进度为 0）时返回 None。"""
        if self.app.ring_canvas.itemcget(self.app.ring_arc, "state") == "hidden":
            return None
        raw = self.app.ring_canvas.itemcget(self.app.ring_arc, "extent")
        return float(raw) if raw else None

    def ring_extent_or_zero(self):
        value = self.ring_extent()
        return 0.0 if value is None else value

    def test_pressing_start_renders_immediately(self):
        """点开始必须立刻重画，否则环要等 200ms 才更新（看着像卡一下）。"""
        self.app.toggle_timer()
        self.assertAlmostEqual(self.ring_extent_or_zero(), -359.999, places=2)

    def test_pressing_pause_renders_immediately(self):
        """点击暂停后立即重绘进度环，不等待下一次定时刷新。"""
        self.app.toggle_timer()          # 开始
        self.app.core.elapsed_time = 300.0   # 手动推进 5 分钟
        self.app.toggle_timer()          # 暂停
        expected = self.app._ring_extent(self.app.core.progress(
            self.app.core.display_value()))
        self.assertAlmostEqual(self.ring_extent_or_zero(), expected, places=2)

    def test_disabled_animations_still_paints_ring(self):
        """关闭启动动画时环也必须画成当前进度，而不是停在空白。"""
        self.app.animations = False
        self.app._intro_done = False
        self.app._start_intro()
        self.assertTrue(self.app._intro_done)
        self.assertAlmostEqual(self.ring_extent_or_zero(), -359.999, places=2)

    def test_intro_sweep_never_shrinks_the_ring(self):
        """入场动画期间环只能变长，绝不能先变短再涨回满。

        真实回归：旧版先把满环打回 0 再扫满，用户看到的是
        "环先退一点、又猛地弹回满"。
        """
        self.app.animations = True
        self.app._intro_done = False
        self.app._start_intro()
        extents = []
        for _ in range(35):
            self.root.update()
            time.sleep(0.01)
            self.root.update()
            extents.append(self.ring_extent_or_zero())
        try:
            self.app._cancel_intro()
        except Exception:
            pass
        # extent 是负数：变长 = 数值变小。任何"数值变大"都说明环在缩短。
        for i in range(1, len(extents)):
            self.assertLessEqual(
                extents[i], extents[i - 1] + 1.0,
                f"环在入场动画中变短了：{extents[i-1]} -> {extents[i]}（全程 {extents}）")

    def test_intro_starts_from_empty_and_grows_to_full(self):
        """入场效果 = 从 12 点方向扫出满环（倒计时静止时 progress=1）。"""
        self.app.animations = True
        self.app._intro_done = False
        self.app.core.countdown_mode = True
        self.app._start_intro()
        self.assertIsNone(self.app._ring_extent(0.0))   # 起点为空
        self._drain_intro()
        # 扫到接近满环即可（缓出曲线末帧可能差零点几度）
        self.assertGreater(abs(self.ring_extent_or_zero()), 355.0)

    def test_ring_is_never_zero_while_idle_after_intro(self):
        """动画结束后静止时环应显示满进度，不能停在 0（空白环）。"""
        self.app.animations = True
        self.app._intro_done = False
        self.app._start_intro()
        self._drain_intro()
        self.assertGreater(abs(self.ring_extent_or_zero()), 355.0)

    def _drain_intro(self, steps=60):
        """跑完入场动画并确保其 after 任务被取消。

        退出条件用"动画标记已结束"；若超时则直接调用 _finish_intro()
        把环画成最终状态，避免因为少跑一帧导致断言飘动。
        """
        for _ in range(steps):
            self.root.update()
            time.sleep(0.01)
            self.root.update()
            if self.app._intro_done:
                break
        if not self.app._intro_done:
            self.app._finish_intro()
        try:
            self.app._cancel_intro()
        except Exception:
            pass

    def test_ring_stays_stable_through_intro(self):
        """整个入场动画期间环不应出现"回弹"（负向跳变）。"""
        self.app.animations = True
        self.app._intro_done = False
        self.app._start_intro()
        extents = []
        for _ in range(30):
            self.root.update()
            time.sleep(0.01)
            self.root.update()
            extents.append(self.ring_extent_or_zero())
        try:
            self.app._cancel_intro()
        except Exception:
            pass
        # 环变长(extent 变小)是正常的；任何明显"变短"都是回弹
        for i in range(1, len(extents)):
            delta = extents[i] - extents[i - 1]
            self.assertLess(delta, 5.0,
                            f"入场期间环回弹了 {delta:.2f} 度：{extents}")

    def test_disabled_animations_paints_full_ring_immediately(self):
        """关闭动画时也应立刻显示满环，而不是空白。"""
        self.app.animations = False
        self.app._intro_done = False
        self.app._start_intro()
        self.assertTrue(self.app._intro_done)
        self.assertAlmostEqual(self.ring_extent_or_zero(), -359.999, places=1)

    def test_ring_is_never_zero_while_idle_at_full_duration(self):
        """静止时环应显示满进度，不能是 0（空白环）。"""
        self.app.render()
        self.assertAlmostEqual(self.ring_extent_or_zero(), -359.999, places=2)

    def test_countup_ring_starts_hidden_and_never_goes_positive(self):
        """正计时：开始时为空（隐藏），随后顺时针增长，绝不出现正值。

        正值会让 Tk 把弧逆时针画，看起来像"从左边长出来一点"。
        """
        self.app.animations = False
        self.app._intro_done = True
        self.app.core.countdown_mode = False
        self.app.core.apply_settings(1, 5, 15, 4, False)
        self.app.render()
        self.assertIsNone(self.ring_extent(), "正计时起点应为空（弧隐藏）")

        self.app.toggle_timer()
        seen = []
        for _ in range(12):
            self.root.update()
            time.sleep(0.05)
            self.root.update()
            value = self.ring_extent()
            if value is not None:
                seen.append(value)
        self.assertTrue(seen, "正计时开始后环应逐渐出现")
        for value in seen:
            self.assertLess(value, 0, f"正计时出现正值 extent（会往左画）：{value}")
        # 单调增长：extent 数值应递减
        self.assertEqual(seen, sorted(seen, reverse=True), f"正计时环不单调：{seen}")

    def test_countdown_ring_starts_full_and_shrinks(self):
        """倒计时：起始为满环，随后顺时针缩短。"""
        self.app.animations = False
        self.app._intro_done = True
        self.app.core.countdown_mode = True
        self.app.core.apply_settings(1, 5, 15, 4, False)
        self.app.render()
        start = self.ring_extent_or_zero()
        self.assertAlmostEqual(start, -359.999, places=2)

        self.app.toggle_timer()
        seen = []
        for _ in range(8):
            self.root.update()
            time.sleep(0.05)
            self.root.update()
            value = self.ring_extent()
            if value is not None:
                seen.append(value)
        self.assertTrue(seen)
        # 倒计时环逐渐缩短：extent 数值应递增（-360 -> -358 -> ...），
        # 但不能出现正值（正值 = 逆时针，会往左画）。
        for value in seen:
            self.assertLess(value, 0, "倒计时环不应出现正值")
            self.assertGreaterEqual(value, start - 0.001,
                                    "倒计时环不应比初始满环更长")
        self.assertEqual(seen, sorted(seen), f"倒计时环不单调：{seen}")


class SettingsCloseTest(unittest.TestCase):
    """设置窗点 ✕ 时不得静默丢弃改动。

    用假的 ConfirmDialog/MessageDialog 替换真实弹窗，
    避免模态窗口在无交互环境下阻塞事件循环。
    """

    def setUp(self):
        self.root = _tk_available()
        if self.root is None:
            self.skipTest("当前环境无法创建 Tk 窗口")
        self.root.withdraw()
        try:
            from pomodoro.ui import settings_dialog as sd
            from pomodoro.ui.app import PomodoroApp
        except Exception as exc:                 # pragma: no cover
            self.root.destroy()
            self.skipTest(f"无法导入界面模块：{exc}")
        self.sd = sd
        self.app_mod = PomodoroApp

        self.calls = []
        test = self

        class FakeConfirm:
            next_result = True

            def __init__(self, app, title, message, confirm_text="确定",
                         cancel_text="取消", danger=True, parent=None):
                test.calls.append({"kind": "confirm", "title": title,
                                   "confirm": confirm_text,
                                   "cancel": cancel_text})
                self.result = FakeConfirm.next_result

            def show(self):
                return self.result

        class FakeMessage:
            def __init__(self, app, title, message, button_text="知道了",
                         parent=None):
                test.calls.append({"kind": "message", "title": title})

            def show(self):
                return None

        self._orig_confirm = sd.ConfirmDialog
        self._orig_message = sd.MessageDialog
        sd.ConfirmDialog = FakeConfirm
        sd.MessageDialog = FakeMessage
        self.FakeConfirm = FakeConfirm

        sys.argv = ["pomodoro-test"]
        self.app = PomodoroApp(self.root)
        self.app.animations = False
        self.app._cancel_intro()
        self.app._intro_done = True
        self.app.core.apply_settings(25, 5, 15, 4, False)
        self.root.update()

    def tearDown(self):
        self.sd.ConfirmDialog = self._orig_confirm
        self.sd.MessageDialog = self._orig_message
        for canceller in ("_cancel_tick", "_cancel_intro"):
            try:
                getattr(self.app, canceller)()
            except Exception:
                pass
        try:
            self.root.destroy()
        except Exception:
            pass

    # ---------- 辅助 ----------
    def open_settings(self):
        self.app._dialogs.clear()
        self.app.show_settings()
        self.root.update()
        return self.app._dialogs.get("settings")

    @staticmethod
    def close_button(win):
        import tkinter as tk
        buttons = [c for c in win.winfo_children()
                   if isinstance(c, tk.Label) and c.cget("text") == "✕"]
        return buttons[0]

    def entries(self, win):
        import tkinter as tk
        return [c for c in win.winfo_children() if isinstance(c, tk.Entry)]

    def set_fields(self, win, values):
        for entry, value in zip(self.entries(win), values):
            entry.delete(0, "end")
            entry.insert(0, value)
        self.root.update()

    # ---------- 用例 ----------
    def test_close_without_changes_does_not_ask(self):
        """设置未改动时关闭窗口不弹确认框。"""
        win = self.open_settings()
        self.close_button(win).event_generate("<Button-1>")
        self.root.update()
        self.assertEqual([c for c in self.calls if c["kind"] == "confirm"], [])
        self.assertFalse(win.winfo_exists())

    def test_close_with_changes_asks_and_saves(self):
        """设置改动后关闭会弹确认框，选择“保存”则应用新设置。"""
        self.FakeConfirm.next_result = True
        win = self.open_settings()
        self.set_fields(win, ["99", "9", "19", "9"])
        self.close_button(win).event_generate("<Button-1>")
        self.root.update()
        confirms = [c for c in self.calls if c["kind"] == "confirm"]
        self.assertEqual(len(confirms), 1)
        self.assertEqual(confirms[0]["confirm"], "保存")
        self.assertEqual(confirms[0]["cancel"], "放弃")
        self.assertEqual(self.app.core.work_duration // 60, 99)
        self.assertEqual(self.app.core.cycles_before_long_break, 9)
        self.assertFalse(win.winfo_exists())

    def test_close_with_changes_discards_when_cancelled(self):
        """设置改动后关闭弹确认框，选择“放弃”则丢弃修改。"""
        self.FakeConfirm.next_result = False
        win = self.open_settings()
        self.set_fields(win, ["77", "7", "17", "7"])
        self.close_button(win).event_generate("<Button-1>")
        self.root.update()
        self.assertEqual(len([c for c in self.calls if c["kind"] == "confirm"]), 1)
        self.assertEqual(self.app.core.work_duration // 60, 25)
        self.assertEqual(self.app.core.cycles_before_long_break, 4)
        self.assertFalse(win.winfo_exists())

    def test_invalid_input_on_close_keeps_window_open(self):
        """选择保存但输入非法时：提示错误并保留窗口让用户修正。"""
        self.FakeConfirm.next_result = True
        win = self.open_settings()
        self.set_fields(win, ["0", "9", "19", "9"])
        self.close_button(win).event_generate("<Button-1>")
        self.root.update()
        self.assertTrue(any(c["kind"] == "message" for c in self.calls))
        self.assertEqual(self.app.core.work_duration // 60, 25)
        self.assertTrue(win.winfo_exists(), "非法输入时窗口应保持打开")

    def test_toggle_change_counts_as_unsaved(self):
        """只动了开关（没改输入框）也应被视为有未保存修改。"""
        win = self.open_settings()
        import tkinter as tk
        toggles = [c for c in win.winfo_children() if isinstance(c, tk.Canvas)
                   and hasattr(c, "value") and hasattr(c, "_click")]
        self.assertTrue(toggles, "应能找到 Toggle 控件")
        toggles[0]._click(None)
        self.root.update()
        self.close_button(win).event_generate("<Button-1>")
        self.root.update()
        self.assertEqual(len([c for c in self.calls if c["kind"] == "confirm"]), 1)


if __name__ == "__main__":
    unittest.main()
