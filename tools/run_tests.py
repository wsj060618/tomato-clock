"""运行全部单元测试。

用法：
    python tools/run_tests.py
    python -m unittest discover -s tests -v      # 等价

说明：本仓库的测试用 tempfile.mkdtemp 建立隔离目录；在受限的沙箱/权限
环境下，mkdtemp 创建的目录可能连所属用户都无法写入（Windows 上会得到
PermissionError），此时测试会因为"写盘被拒"而假失败，而与被测代码无关。
下面在检测到这种环境时改用 os.makedirs 建临时目录，保持测试意图不变。
"""

import os
import sys
import tempfile
import unittest
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _tempdir_is_writable():
    probe = tempfile.mkdtemp(prefix="pomodoro_probe_")
    try:
        with open(os.path.join(probe, "x"), "w", encoding="utf-8") as f:
            f.write("x")
        return True
    except OSError:
        return False


def _patch_mkdtemp_if_needed():
    if _tempdir_is_writable():
        return False

    def mkdtemp(suffix=None, prefix=None, dir=None):
        path = os.path.join(dir or tempfile.gettempdir(),
                            (prefix or "tmp") + uuid.uuid4().hex[:8])
        os.makedirs(path, exist_ok=True)
        return path

    tempfile.mkdtemp = mkdtemp
    return True


def main():
    patched = _patch_mkdtemp_if_needed()
    if patched:
        print("[warn] 当前环境不允许写入 mkdtemp 目录，已改用 makedirs 建临时目录")
    tests_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                             "tests")
    suite = unittest.TestLoader().discover(tests_dir, pattern="test_*.py")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
