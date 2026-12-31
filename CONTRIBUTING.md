# 贡献指南

感谢关注番茄钟（Tomato Clock）。无论是修复缺陷、补充测试、完善文档还是提出新想法，都欢迎参与贡献。开始前请先搜索现有 Issue 和 Pull Request，避免重复工作；参与讨论请遵守 [行为准则](CODE_OF_CONDUCT.md)。

## 1. 提交 Issue

提交 Bug 时请尽量提供完整、可复现的信息：

- **问题描述**：简明说明问题现象、出现位置和影响范围。
- **复现步骤**：按顺序列出最小复现步骤，并说明是否稳定复现。
- **预期结果**：按 README 或界面提示本应得到的结果。
- **实际结果**：实际表现、报错信息或界面截图。
- **运行环境**：Windows 版本、Python 版本、程序版本（设置或 `pomodoro/__init__.py` 中的 `__version__`）、是否安装了 pystray 与 Pillow、是从源码运行还是安装版。
- **补充信息**：相关的 Issue、配置差异或临时排查结论。

功能建议请说明使用场景、当前痛点、期望行为以及是否愿意自行提交 PR。发现安全漏洞时请不要公开可直接利用的细节，先私下联系维护者。

## 2. 本地开发环境

项目要求 Python 3.10 及以上、Windows 10/11（64 位），界面使用标准库 Tkinter。

```bash
git clone https://github.com/wsj060618/tomato-clock.git
cd tomato-clock
python -m venv .venv
.venv\Scripts\activate          # PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"   # 以可编辑方式安装，并装上 build、pyinstaller
python main.py                  # 或 python -m pomodoro
```

`pyproject.toml` 是依赖与构建配置的唯一来源（`requirements.txt` 保留给只运行、不开发的环境）：

- 运行依赖：`pystray>=0.19`、`Pillow>=9.1`，未安装时程序可降级运行（无托盘、无自绘控件）。
- 开发依赖：`build>=1.2`（构建 sdist/wheel）、`pyinstaller>=6.14`（打包 exe）。

## 3. 分支与提交信息

项目以 `main` 为集成分支，默认通过 Fork + Pull Request 协作。

1. 在 GitHub Fork 本项目，克隆自己的仓库并添加上游仓库：

   ```bash
   git clone https://github.com/<你的用户名>/tomato-clock.git
   cd tomato-clock
   git remote add upstream https://github.com/wsj060618/tomato-clock.git
   ```

2. 同步上游并创建主题分支：

   ```bash
   git fetch upstream
   git switch -c fix/ring-blur upstream/main
   ```

3. 完成修改并补充测试与文档，本地验证通过后提交、推送：

   ```bash
   git add .
   git commit -m "fix: 修复长时长下进度环开头出现团块的问题"
   git push origin fix/ring-blur
   ```

分支命名使用 `feat/`、`fix/`、`docs/`、`test/`、`chore/`、`release/` 前缀加简短英文描述。

提交信息格式为 `type: 摘要`，正文可用中文，一次提交只做一件事：

| 类型 | 用途 | 示例 |
| --- | --- | --- |
| `feat` | 新功能 | `feat: 悬浮球支持记忆上次位置` |
| `fix` | 缺陷修复 | `fix: 修复长时长下进度环画出团块` |
| `docs` | 文档 | `docs: README 补充构建说明` |
| `test` | 测试 | `test: 补充长休息周期的回归用例` |
| `chore` | 构建、依赖、配置 | `chore: 补充 pyproject 构建配置` |
| `release` | 发布版本 | `发布 v2.3.6：长休循环改为仅在启动时归零` |

## 4. 代码规范

- **分层**：计时状态机（`pomodoro/timer.py`）、配置与统计持久化（`pomodoro/storage.py`）为纯逻辑，不得依赖 Tkinter；界面代码放在 `pomodoro/ui/`，不得直接读写磁盘文件，统一调用 `storage`。
- **资源路径**：读取图标等资源一律通过 `pomodoro/resources.py` 的 `resource_path()`，保证源码运行、wheel 安装、PyInstaller 打包三种方式都能找到文件。
- **版本兼容**：代码保持 Python 3.10 可运行，不使用更高版本才有的语法或标准库接口。
- **新增依赖**：先在 Issue 中说明理由，批准后同时更新 `pyproject.toml` 的 `dependencies` 与 `requirements.txt`，并保证缺失该依赖时程序能降级运行。
- **风格**：沿用现有模块的命名与注释风格（中文文档字符串），不引入无关的格式化改动。

## 5. 测试要求

- 测试位于 `tests/`，使用标准库 `unittest`，只依赖纯逻辑模块，不依赖桌面环境。
- 修复缺陷前先写能复现问题的测试；新功能需补充对应单元测试。
- 提交前在项目根目录运行全部测试，必须全部通过：

  ```bash
  python tools/run_tests.py
  # 等价于：python -m unittest discover -s tests -v
  ```

- GitHub Actions（`.github/workflows/ci.yml`）会在 push 与 Pull Request 时自动执行 `python -m build` 构建 sdist/wheel，并在 Python 3.10、3.11、3.12、3.13 上运行全部测试；合并前要求 CI 全绿。

## 6. 文档要求

- 功能、命令或配置变化时同步更新 `README.md`（含特性列表、快速开始、项目结构）。
- 用户可见的变更写入 `CHANGELOG.md`，按版本分节。
- 版本号唯一来源为 `pomodoro/__init__.py` 的 `__version__`，不要在其它文件手写版本号。

## 7. 构建与发布流程

构建 Python 包（sdist + wheel）：

```bash
python -m build            # 产物位于 dist/：tomato_clock-<版本>.tar.gz 与 .whl
```

打包 Windows 可执行文件与安装包：

```bash
python -m PyInstaller --noconfirm TomatoClock.spec
powershell -ExecutionPolicy Bypass -File tools\build_release.ps1
```

发布新版本的步骤：

1. 修改 `pomodoro/__init__.py` 中的 `__version__`。
2. 运行 `python tools/make_version_info.py` 更新 `version_info.txt`。
3. 在 `CHANGELOG.md` 顶部补充该版本说明。
4. 提交 `发布 v<版本>：<摘要>`，打标签并推送：`git tag v<版本> && git push origin main --tags`。
5. 在 GitHub Releases 上传 `TomatoClock-Setup-v<版本>.exe` 与 `TomatoClock-Portable-v<版本>.zip`。

## 8. Pull Request 要求

- 目标分支选择 `main`，标题同样使用 `type: 摘要` 格式。
- 描述中说明：关联 Issue（如 `Fixes #12`）、修改内容、验证方式（运行了哪些测试或手动步骤）、影响范围与界面截图（如涉及界面变化）。
- 按 PR 模板勾选检查项：本地测试通过、文档已更新、未提交 `.venv`/`dist`/个人配置等无关文件。
- CI 通过后由维护者评审；维护者提出意见时请在同一分支追加提交，评审通过后合并。

## 9. 新贡献者入门

- 在 Issues 中筛选 `good first issue` 与 `help wanted` 标签，挑选感兴趣的任务并留言认领。
- 适合入门的任务：补充测试用例、修正 README 与注释、优化界面细节、完善错误提示。
- 遇到问题可在 Issue 中提问，维护者会尽量给出复现步骤与修改方向。
