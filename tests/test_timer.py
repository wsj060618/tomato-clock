"""TimerCore 计时状态机单元测试：阶段切换、长休息周期、任务继承与统计记录。"""

import os
import tempfile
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


class TimerCoreTest(unittest.TestCase):
    """计时核心逻辑：阶段与进度、工作结束切换、长休息周期、任务与设置同步。"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="pomodoro_test_")
        self._dir = storage.APP_DIR
        self._stats = storage.STATS_PATH
        storage.APP_DIR = self.tmp
        storage.STATS_PATH = os.path.join(self.tmp, "stats.json")

    def tearDown(self):
        storage.APP_DIR = self._dir
        storage.STATS_PATH = self._stats

    def make_core(self, stats=None, **overrides):
        stats = stats if stats is not None else {"daily": {}, "cycle_completed": 0}
        return TimerCore(make_config(**overrides), stats)

    def test_phase_key_and_text(self):
        """工作、短休息、长休息三种阶段的键名与显示文案。"""
        core = self.make_core()
        self.assertEqual(core.phase_key(), "work")
        self.assertEqual(core.phase_text(), "工作中")
        core.is_working = False
        self.assertEqual(core.phase_key(), "break")
        core.in_long_break = True
        self.assertEqual(core.phase_key(), "long")
        self.assertEqual(core.phase_text(), "长休息中")

    def test_toggle_start_pause(self):
        """开始与暂停可来回切换，is_running 状态随之变化。"""
        core = self.make_core()
        self.assertTrue(core.toggle())
        self.assertTrue(core.is_running)
        self.assertFalse(core.toggle())
        self.assertFalse(core.is_running)

    def test_progress_clamped(self):
        """进度值被限制在 0.0 到 1.0 之间。"""
        core = self.make_core()
        self.assertEqual(core.progress(0), 0.0)
        self.assertEqual(core.progress(core.current_duration * 2), 1.0)

    def test_finish_work_records_and_switches_to_break(self):
        """工作阶段结束后记录一个番茄并切换到短休息。"""
        core = self.make_core(work_duration=1)
        core.is_running = True
        core.start_time = 0
        core.elapsed_time = core.current_duration + 1
        current, switched = core.tick()
        self.assertTrue(switched)
        self.assertFalse(core.is_working)
        self.assertFalse(core.in_long_break)
        self.assertEqual(core.current_duration, core.break_duration)
        self.assertEqual(core.today_stats()[0], 1)

    def test_finish_countup(self):
        """正计时模式下计时到达工作时长同样会结束工作阶段。"""
        core = self.make_core(work_duration=1, countdown_mode=False)
        core.is_running = True
        core.start_time = 0
        core.elapsed_time = core.current_duration + 1
        _, switched = core.tick()
        self.assertTrue(switched)
        self.assertFalse(core.is_working)

    def test_long_break_every_n(self):
        """完成 N 个工作阶段后进入长休息，时长取长休息设置。"""
        core = self.make_core(work_duration=1, cycles_before_long_break=1)
        core.is_running = True
        core.start_time = 0
        core.elapsed_time = core.current_duration + 1
        core.tick()
        self.assertTrue(core.in_long_break)
        self.assertEqual(core.current_duration, core.long_break_duration)

    def test_long_break_counts_within_session(self):
        """长休息计数按本次会话累计，不继承历史统计里的旧计数。"""
        stats = {"daily": {}, "cycle_completed": 1}
        core = self.make_core(stats=stats, work_duration=1, cycles_before_long_break=2)

        def finish_phase():
            core.is_running = True
            core.start_time = 0
            core.elapsed_time = core.current_duration + 1
            core.tick()

        finish_phase()
        self.assertFalse(core.is_working)
        self.assertFalse(core.in_long_break)
        self.assertEqual(core.cycles_in_set, 1)

        finish_phase()
        self.assertTrue(core.is_working)

        finish_phase()
        self.assertTrue(core.in_long_break)
        self.assertEqual(core.cycles_in_set, 0)

    def test_reset_keeps_long_break_cycle(self):
        """长休循环只在启动时归零；reset()（重置/切模式/改设置）不清空。"""
        core = self.make_core(work_duration=1, cycles_before_long_break=2)
        core.cycles_in_set = 1
        core.reset()
        self.assertEqual(core.cycles_in_set, 1)

    def test_break_returns_to_work(self):
        """休息阶段结束后回到工作阶段，时长恢复为工作时长。"""
        core = self.make_core()
        core.is_working = False
        core.is_running = True
        core.start_time = 0
        core.elapsed_time = core.current_duration + 1
        core.tick()
        self.assertTrue(core.is_working)
        self.assertEqual(core.current_duration, core.work_duration)

    def test_record_pomodoro_counts_by_task(self):
        """记录番茄时按任务名累计次数，并累加专注分钟数。"""
        core = self.make_core(work_duration=25)
        core.set_task("写报告")
        core.record_pomodoro()
        count, minutes = core.today_stats()
        self.assertEqual(count, 1)
        self.assertEqual(minutes, 25)
        day = core.stats["daily"][storage.today_key()]
        self.assertEqual(day["tasks"]["写报告"], 1)

    def test_day_rollover_running_keeps_task(self):
        """跨天时若正在计时，不触发跨天清理，当前任务保留。"""
        core = self.make_core()
        core.set_task("任务A")
        core.current_day = "2000-01-01"
        core.is_running = True
        self.assertFalse(core.check_day_rollover())
        self.assertEqual(core.task_name, "任务A")

    def test_day_rollover_paused_keeps_task(self):
        """跨天时若已计时但处于暂停，当前任务保留。"""
        core = self.make_core()
        core.set_task("任务A")
        core.current_day = "2000-01-01"
        core.elapsed_time = 30
        self.assertFalse(core.check_day_rollover())
        self.assertEqual(core.task_name, "任务A")

    def test_day_rollover_idle_clears_task(self):
        """跨天时若从未开始计时，清空当前任务。"""
        core = self.make_core()
        core.set_task("任务A")
        core.current_day = "2000-01-01"
        self.assertTrue(core.check_day_rollover())
        self.assertEqual(core.task_name, "")

    def test_task_not_inherited_on_launch(self):
        """启动时即使配置里留着旧任务也不继承。"""
        core = self.make_core(task="旧任务", task_date=storage.today_key())
        self.assertEqual(core.task_name, "")
        self.assertEqual(core.config["task"], "")

    def test_apply_settings(self):
        """应用设置后各项时长换算为秒，且不会自动开始计时。"""
        core = self.make_core()
        core.apply_settings(50, 10, 20, 3, True)
        self.assertEqual(core.work_duration, 50 * 60)
        self.assertEqual(core.break_duration, 10 * 60)
        self.assertEqual(core.long_break_duration, 20 * 60)
        self.assertEqual(core.cycles_before_long_break, 3)
        self.assertTrue(core.auto_start)
        self.assertFalse(core.is_running)

    def test_sync_config(self):
        """同步配置时把当前任务和时长写回 config 字典。"""
        core = self.make_core()
        core.set_task("T")
        core.sync_config()
        self.assertEqual(core.config["task"], "T")
        self.assertEqual(core.config["work_duration"], 25)


if __name__ == "__main__":
    unittest.main()
