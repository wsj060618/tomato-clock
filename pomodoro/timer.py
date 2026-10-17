"""计时状态机（与界面无关，可单独测试）。"""

import time

from . import storage


def _as_int(value, default, minimum=None):
    """尽量把配置值转成整数。

    - 无法转换（None/字符串/其它损坏值）：退回 default
    - 可转换但低于 minimum：钳制到 minimum（而不是退回 default），
      这样 apply_settings(0, ...) 得到的是 1 分钟而不是默认的 25 分钟。
    """
    try:
        result = int(value)
    except (TypeError, ValueError):
        result = default
    if minimum is not None and result < minimum:
        return minimum
    return result


def _as_dict(value):
    """只接受 dict，其余（list/None/字符串等损坏数据）一律退回空字典。"""
    return value if isinstance(value, dict) else {}


class TimerCore:
    """番茄钟的阶段、计时与统计逻辑。

    只维护状态与数据，不涉及任何 Tk 控件；界面通过 tick() 推进并读取状态。
    """

    def __init__(self, config, stats):
        self.config = config
        self.stats = stats

        self.work_duration = _as_int(config.get("work_duration"), 25, 1) * 60
        self.break_duration = _as_int(config.get("break_duration"), 5, 1) * 60
        self.long_break_duration = _as_int(config.get("long_break_duration"), 15, 1) * 60
        self.cycles_before_long_break = _as_int(config.get("cycles_before_long_break"), 4, 1)
        self.auto_start = bool(config.get("auto_start"))
        self.countdown_mode = bool(config.get("countdown_mode", True))

        self.current_day = storage.today_key()
        self.task_name = ""
        config["task"] = ""
        config["task_date"] = self.current_day

        # 长休息循环计数：只在启动时归零，按"本次运行"维护，
        # 不随「重置」/切模式/改设置清空，也不持久化到磁盘。
        self.cycles_in_set = 0

        self.current_duration = self.work_duration
        self.is_working = True
        self.in_long_break = False
        self.is_running = False
        self.start_time = 0.0
        self.elapsed_time = 0.0
        self.last_event = ("", "")

    # ----------------------------- 阶段 -----------------------------
    def phase_key(self):
        if self.is_working:
            return "work"
        return "long" if self.in_long_break else "break"

    def phase_text(self):
        return {"work": "工作中", "break": "休息中", "long": "长休息中"}[self.phase_key()]

    def phase_color(self, palette):
        return palette[self.phase_key()]

    # ----------------------------- 计时 -----------------------------
    def start(self):
        self.is_running = True
        self.start_time = time.time()

    def pause(self):
        if self.is_running:
            self.elapsed_time += time.time() - self.start_time
        self.is_running = False

    def toggle(self):
        """开始/暂停，返回切换后的运行状态。"""
        if self.is_running:
            self.pause()
        else:
            self.start()
        return self.is_running

    def reset(self):
        """把当前计时恢复到工作阶段的起点。

        注意：**不清空长休息循环计数**（cycles_in_set）。该计数按"本次运行"
        维护，只在应用启动时归零；否则点「重置」、切换计时模式、保存设置
        都会把长休息进度一起清掉，用户会觉得"明明做了几个番茄又从头数"。
        """
        self.is_running = False
        self.elapsed_time = 0.0
        self.is_working = True
        self.in_long_break = False
        self.current_duration = self.work_duration

    def _current(self, now):
        delta = (now - self.start_time) if self.is_running else 0.0
        if self.countdown_mode:
            # 倒计时不允许出现负值（暂停/越界时 display_value 可能返回负数，
            # 会让界面渲染出 -1:55 这种时间）
            return max(0.0, self.current_duration - (self.elapsed_time + delta))
        return self.elapsed_time + delta

    def display_value(self):
        """未运行时用于显示的秒数。"""
        return self._current(time.time())

    def progress(self, current):
        if not self.current_duration:
            return 0.0
        return max(0.0, min(1.0, current / self.current_duration))

    def tick(self):
        """推进计时，返回 (当前秒数, 是否切换了阶段)。"""
        if not self.is_running:
            return self.display_value(), False
        current = self._current(time.time())
        finished = current <= 0 if self.countdown_mode else current >= self.current_duration
        if finished:
            self._advance_phase()
            return 0.0, True
        return current, False

    def _advance_phase(self):
        self.is_running = False
        self.elapsed_time = 0.0
        if self.is_working:
            self.record_pomodoro()
            self.cycles_in_set += 1
            if self.cycles_in_set >= self.cycles_before_long_break:
                self.cycles_in_set = 0
                self.in_long_break = True
                self.current_duration = self.long_break_duration
                event = ("番茄完成 🍅", "进入长休息，好好放松一下")
            else:
                self.in_long_break = False
                self.current_duration = self.break_duration
                event = ("番茄完成 🍅", "休息一下")
            self.is_working = False
        else:
            self.in_long_break = False
            self.is_working = True
            self.current_duration = self.work_duration
            event = ("休息结束", "开始新的番茄")
        self.last_event = event

    # ----------------------------- 统计 -----------------------------
    def _daily(self):
        """返回 stats['daily']，损坏数据（list/None/字符串）一律重置为空字典。"""
        daily = _as_dict(self.stats.get("daily"))
        if daily is not self.stats.get("daily"):
            self.stats["daily"] = daily
        return daily

    def record_pomodoro(self):
        daily = self._daily()
        key = storage.today_key()
        # 当天的记录可能是损坏数据（数字/字符串等）：必须写回 daily，
        # 否则番茄会记进一个临时字典里被丢掉。
        day = _as_dict(daily.get(key))
        daily[key] = day
        day["count"] = _as_int(day.get("count"), 0, 0) + 1
        day["focus_seconds"] = _as_int(day.get("focus_seconds"), 0, 0) + self.work_duration
        tasks = _as_dict(day.get("tasks"))
        day["tasks"] = tasks
        name = self.task_name.strip() or "未命名"
        tasks[name] = _as_int(tasks.get(name), 0, 0) + 1
        storage.save_stats(self.stats)

    def today_stats(self):
        """返回 (今日完成数, 今日专注分钟数)。"""
        day = _as_dict(_as_dict(self.stats.get("daily")).get(storage.today_key()))
        return _as_int(day.get("count"), 0, 0), _as_int(day.get("focus_seconds"), 0, 0) // 60

    # ----------------------------- 配置 -----------------------------
    def set_task(self, name):
        self.task_name = (name or "").strip()
        self.current_day = storage.today_key()
        self.config["task"] = self.task_name
        self.config["task_date"] = self.current_day

    def check_day_rollover(self):
        """跨天且当前无进行中的计时时清空任务，返回是否发生变化。"""
        today = storage.today_key()
        if today != self.current_day and not self.is_running and self.elapsed_time == 0:
            self.current_day = today
            if self.task_name:
                self.set_task("")
            return True
        return False

    def apply_settings(self, work, break_time, long_break, cycles, auto_start):
        """应用设置窗口的时长/间隔/自动开始，单位分钟。

        与 __init__ 保持同样的下限钳制，避免绕过界面校验时出现 0 时长导致
        "一进来就判定结束、白送一个番茄"。
        """
        self.work_duration = max(1, _as_int(work, 25, 1)) * 60
        self.break_duration = max(1, _as_int(break_time, 5, 1)) * 60
        self.long_break_duration = max(1, _as_int(long_break, 15, 1)) * 60
        self.cycles_before_long_break = max(1, _as_int(cycles, 4, 1))
        self.auto_start = auto_start
        self.reset()

    def sync_config(self):
        """把运行时状态写回配置字典（供保存）。"""
        c = self.config
        c["work_duration"] = self.work_duration // 60
        c["break_duration"] = self.break_duration // 60
        c["long_break_duration"] = self.long_break_duration // 60
        c["cycles_before_long_break"] = self.cycles_before_long_break
        c["auto_start"] = self.auto_start
        c["countdown_mode"] = self.countdown_mode
        c["task"] = self.task_name
        c["task_date"] = self.current_day
