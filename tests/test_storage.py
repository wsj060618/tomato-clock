"""配置与统计持久化（storage）单元测试：默认值、读写往返、日期键与旧字段兼容。"""

import os
import tempfile
import unittest

from pomodoro import storage


class StorageTest(unittest.TestCase):
    """配置与统计文件的读写、默认值补齐与日期键格式。"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="pomodoro_test_")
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

    def test_load_config_uses_defaults_when_missing(self):
        """配置文件不存在时返回默认配置。"""
        cfg = storage.load_config()
        self.assertEqual(cfg["work_duration"], 25)
        self.assertEqual(cfg["break_duration"], 5)
        self.assertTrue(cfg["countdown_mode"])

    def test_config_roundtrip_merges_defaults(self):
        """保存部分字段后再读取，缺失字段用默认值补齐。"""
        storage.save_config({"work_duration": 30})
        cfg = storage.load_config()
        self.assertEqual(cfg["work_duration"], 30)
        self.assertEqual(cfg["break_duration"], 5)

    def test_stats_default(self):
        """统计文件不存在时返回空统计结构。"""
        self.assertEqual(storage.load_stats(), {"daily": {}})

    def test_stats_roundtrip(self):
        """统计写入后再读取，数据保持一致。"""
        storage.save_stats({"daily": {"2026-01-01": {"count": 2}}})
        self.assertEqual(storage.load_stats()["daily"]["2026-01-01"]["count"], 2)

    def test_legacy_cycle_completed_is_dropped(self):
        """早期版本存过 cycle_completed，读取时应丢弃，不再出现在结果里。"""
        storage.save_stats({"daily": {}, "cycle_completed": 42})
        self.assertNotIn("cycle_completed", storage.load_stats())

    def test_today_key_format(self):
        """today_key 返回 YYYY-MM-DD 格式的日期字符串。"""
        self.assertRegex(storage.today_key(), r"^\d{4}-\d{2}-\d{2}$")


if __name__ == "__main__":
    unittest.main()
