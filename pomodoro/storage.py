"""配置与统计的本地持久化（JSON 文件）。"""

import json
import os
import time

from .constants import APP_DIR, CONFIG_PATH, STATS_PATH, DEFAULT_CONFIG


def today_key():
    """返回今天的日期字符串，用作统计的分组键。"""
    return time.strftime("%Y-%m-%d")


def _read_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else default
    except (OSError, ValueError):
        return default


def _write_json(path, data):
    """原子写入 JSON；成功返回 True，失败返回 False。

    先写临时文件再 os.replace，避免写到一半断电/被杀软拦截时留下半截文件
    把原有数据一起毁掉。失败不再静默：返回 False 交给调用方决定如何提示。
    """
    tmp_path = path + ".tmp"
    try:
        os.makedirs(APP_DIR, exist_ok=True)
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, path)
        return True
    except (OSError, TypeError, ValueError):
        # TypeError/ValueError：数据本身无法序列化（如含非 JSON 类型）
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        return False


def load_config():
    """读取配置，缺失项用默认值补齐。"""
    config = dict(DEFAULT_CONFIG)
    config.update(_read_json(CONFIG_PATH, {}))
    return config


def save_config(config):
    """保存配置；成功返回 True。"""
    return _write_json(CONFIG_PATH, config)


def load_stats():
    """读取统计数据。"""
    return _read_json(STATS_PATH, {"daily": {}, "cycle_completed": 0})


def save_stats(stats):
    """保存统计；成功返回 True。"""
    return _write_json(STATS_PATH, stats)
