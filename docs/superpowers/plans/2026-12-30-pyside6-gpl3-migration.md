# PySide6 迁移 + GPL-3.0-or-later 许可变更 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把 STDF Reader 的 GUI 从 PyQt5（GPLv3-only）迁移到 PySide6-Essentials（LGPLv3/GPLv3），把项目许可从 GPL-2.0-only 升级为 GPL-3.0-or-later，同时升级其余依赖到当前最新兼容版本、补齐许可证/第三方声明文件，并让 CI 覆盖无头 GUI 冒烟与 Windows 打包。

**Architecture:** 只改 GUI 绑定和必要的 Qt6 API 适配，不重构业务逻辑。许可证与打包元数据（`pyproject.toml`、`LICENSE`、`LICENSES/`、`THIRD_PARTY_NOTICES.md`、`requirements.txt`、`compile.bat`）先行；随后迁移 `Threads.py` 与 `gui.py`，把根目录 `STDF_Reader_GUI.py` 收成薄包装；最后更新 CI 与文档并做打包验证。所有改动在分支 `pyside6-gpl3` 上按任务分次提交，不 push、不打 tag。

**Tech Stack:** Python >= 3.11, PySide6-Essentials 6.12.1（Qt 6.12）, qtawesome 1.4.2, numpy 2.4.6, pandas 3.1.2, matplotlib 3.11.2, xlsxwriter 3.3.7, pypdf 7.4.2, chardet 7.8.0, PyInstaller 6.22.3, setuptools >= 77。

**Spec:** 无独立 spec 文件；下方 Global Constraints 是 2026-12-30 grilling 会话中确认的全部决策。

## Global Constraints

- 分支：`pyside6-gpl3`；每个任务结束提交一次；**不 push、不打 tag**（发版由用户手动做）。
- 版本号：`stdf_reader/__init__.py` 的 `__version__ = "0.11.0"`。
- Python：`requires-python = ">=3.11"`；`classifiers` 移除 `3.9` 与 `3.10`，保留 `3.11`–`3.14`。
- 许可证：`pyproject.toml` `license = "GPL-3.0-or-later"`；`license-files = ["LICENSE", "LICENSES/*", "THIRD_PARTY_NOTICES.md"]`；`[build-system] requires = ["setuptools>=77"]`。
- `LICENSE` = GNU GPL v3 官方全文（https://www.gnu.org/licenses/gpl-3.0.txt，35,149 字节，sha256 `3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986`）；用户已在 commit `e1df014` 提交，Task 1 只校验 sha256 与文件头，不重新下载覆盖。
- `LICENSES/LGPL-3.0-only.txt` = GNU LGPL v3 官方全文（https://www.gnu.org/licenses/lgpl-3.0.txt）；`.gitignore` 第 10 行 `*.txt` 会忽略它，必须加 `!LICENSES/*.txt` 白名单（review #1），否则 `git add LICENSES` 静默跳过、干净 clone 的 CI 构建失败。
- `pystdf/` 各文件头、`V4_2007.py` 里的 Casey Marshall 版权与 GPL-2.0-or-later 声明**原样保留，不得修改**（`git diff --stat pystdf V4_2007.py` 必须为空）。
- 不给自有 `.py` 文件加逐文件 SPDX 头（第一轮 Q5 决定）。
- `THIRD_PARTY_NOTICES.md` 覆盖 Qt/PySide6 + pystdf + 全部直接与传递运行依赖 + qtawesome 自带图标字体 + CPython 运行时（Q16 A + review #6），并在 Task 8 校验 `.venv` 中每个已安装包都在文件中被点名。
- `requirements.txt` 精确内容（Q7/Q14）：
  ```
  PySide6-Essentials~=6.12.1
  numpy~=2.4.6
  pandas~=3.1.2
  xlsxwriter~=3.3.7
  qtawesome~=1.4.2
  matplotlib~=3.11.2
  pypdf~=7.4.2
  chardet~=7.8.0
  pyinstaller
  ```
- `pyproject.toml` 依赖下限保持宽松（Q15 A）：`numpy>=1.24`, `pandas>=2.0`, `xlsxwriter>=3.0`, `matplotlib>=3.7`, `pypdf>=3.0`（仅把 `PyPDF` 改为小写规范名）, `chardet>=5.0`；最新版本由 `requirements.txt` 钉住。`gui` extra：`PySide6-Essentials>=6.10.3,<7`, `qtawesome>=1.4.2`。
- GUI 迁移风格：机械替换 + 必要 Qt6 修复；所有勾选框统一 `checkStateChanged` + `Qt.CheckState` 枚举（Q8 A）；删除 `ComboxSTDF` 与 `TextParseThread`（Q9 A）；其他死代码（`open_parsing_dialog`、`return` 后的不可达参考代码）不动。
- 根目录 `STDF_Reader_GUI.py` 改为薄包装 `from stdf_reader.gui import main`（Q2 A）。
- `compile.bat` 加入 `--add-data "LICENSE;."`、`--add-data "LICENSES;LICENSES"`、`--add-data "THIRD_PARTY_NOTICES.md;."`、`--hidden-import PySide6.support.deprecated`。
- CI `test` job：matrix 仍为 3.11/3.13/3.14；`pip install -e ".[gui]"`；apt 安装 `libgl1 libegl1 libxkbcommon0 libdbus-1-3 libfontconfig1 libfreetype6 libx11-6 libglib2.0-0t64`；用 `QT_QPA_PLATFORM=offscreen EXPECTED_QT_PLATFORM=offscreen python tests/gui_smoke.py` 冒烟。`on` 增加 `workflow_dispatch:`，`publish-windows` 条件收紧为 `github.event.deleted == false && startsWith(github.ref, 'refs/tags/V')`（review #3），这样打 tag 前可手动预跑 CI。Windows `build-exe` job 其余保持不变（自动用新 requirements）。
- 本地环境：删除并重建 `.venv`（Q13 A），装 `requirements.txt` + `pip install -e ".[gui]"`。
- 本地验收（Q6 A）：无头冒烟 + CLI 回归 + 有显示环境启动一次 + 用户手点关键功能。

## Review Focus

- 启动期 Qt6 移除/改名 API（`QDesktopWidget`、`QPalette.Background`、`currentIndexChanged[str]`、`pyqtSignal`）——由 Task 3/4 的 `tests/gui_smoke.py` 实例化 `gui.Application()` 覆盖。
- 勾选框 int/Enum 比较与 `setCheckState(int)`（PySide6 下静默失效或 TypeError）——由 Task 3/4 的 `tests/gui_smoke.py` 覆盖 6 个开关 + ComboCheckBox 全选/半选/清空。
- GUI 内 `matplotlib.use('QtAgg')` + `plt.show()` 的事件循环重入——Task 4 在 smoke 中断言默认后端为 `agg`；`QtAgg` 弹窗路径列入手动验收。
- 无边框窗口拖动（`globalPosition().toPoint()`、`m_drag` 初始化）——列入手动验收。
- Windows PyInstaller + PySide6-Essentials 打包（Qt 插件 qwindows/qico/qsvg、`icon.ico`、`LICENSE`/`LICENSES/`/`THIRD_PARTY_NOTICES.md` 打进 ZIP 且确实入库）——由 CI `build-exe`、Task 8 `git ls-files` 与手动验收覆盖。

## File Structure

- 修改：`pyproject.toml`、`.gitignore`、`requirements.txt`、`MANIFEST.in`、`compile.bat`、`README.md`、`AGENTS.md`、`stdf_reader/__init__.py`、`stdf_reader/Threads.py`、`stdf_reader/gui.py`、`stdf_reader/analysis.py`、`stdf_reader/cli.py`、`.github/workflows/python-app.yml`
- 校验（不改）：`LICENSE` 已是 GPLv3 全文（用户 commit `e1df014`）
- 创建：`LICENSES/LGPL-3.0-only.txt`、`THIRD_PARTY_NOTICES.md`、`tests/gui_smoke.py`
- 重写：`STDF_Reader_GUI.py`（2062 行 → 薄包装）
- 重建：`.venv/`（本地，不入库）
- 不动：`pystdf/**`、`V4_2007.py`、`sample_stdf/**`

---

### Task 1: 分支、GPL-3.0-or-later 许可文件与打包元数据

**Files:**
- Modify: `.gitignore`（第 11 行后加 `!LICENSES/*.txt`）
- Modify: `pyproject.toml:2,10-12,23-24`
- Modify: `stdf_reader/__init__.py`
- Modify: `README.md:263-265`
- Modify: `MANIFEST.in`
- Verify only: `LICENSE`（用户 commit `e1df014` 已换成 GPLv3 全文，不再覆盖）
- Create: `LICENSES/LGPL-3.0-only.txt`, `THIRD_PARTY_NOTICES.md`

**Interfaces:**
- Consumes: 用户 commit `e1df014`（`LICENSE` 已是 GPLv3 全文）
- Produces: `.gitignore` 放行 `LICENSES/*.txt`、`LICENSES/LGPL-3.0-only.txt`、`THIRD_PARTY_NOTICES.md`、`stdf_reader.__version__ == "0.11.0"`、pyproject 中的 `license` / `license-files` / `requires-python` / `setuptools>=77`

- [ ] **Step 1: 创建分支**

```bash
git switch -c pyside6-gpl3
git add docs/superpowers/plans/2026-12-30-pyside6-gpl3-migration.md
git commit -m "docs: add PySide6/GPL-3.0-or-later migration plan"
```

- [ ] **Step 2: 校验已提交的 GPLv3 `LICENSE`，下载 LGPLv3，并放行 `.gitignore`**

```bash
# LICENSE 已由用户在 commit e1df014 换成 GPLv3，不重新下载覆盖，只校验
shasum -a 256 LICENSE
head -2 LICENSE
mkdir -p LICENSES
curl -fsSL https://www.gnu.org/licenses/lgpl-3.0.txt -o LICENSES/LGPL-3.0-only.txt
head -2 LICENSES/LGPL-3.0-only.txt
```

在 `.gitignore` 的 `!requirements.txt`（第 11 行）后新增一行：

```
!LICENSES/*.txt
```

校验（review #1）：

```bash
! git check-ignore -q --no-index LICENSES/LGPL-3.0-only.txt
```

预期：`LICENSE` sha256 为 `3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986`，前两行 `GNU GENERAL PUBLIC LICENSE` / `Version 3, 29 June 2007`；LGPL 文件前两行 `GNU LESSER GENERAL PUBLIC LICENSE` / `Version 3, 29 June 2007`；`git check-ignore` 返回非零（表示不再被忽略）。

- [ ] **Step 3: 创建 `THIRD_PARTY_NOTICES.md`**

写入以下内容：

```markdown
# Third-Party Notices

stdf-reader is licensed under the GNU General Public License v3.0 or later
(GPL-3.0-or-later). See `LICENSE`.

## Bundled Qt / PySide6

The GUI and the Windows build bundle Qt for Python (PySide6-Essentials 6.12.1
and shiboken6 6.12.1), including the Qt 6 libraries QtCore, QtGui, QtWidgets,
QtSvg, and QtSvgWidgets.

- Copyright: The Qt Company Ltd. and Qt contributors
- License: LGPL-3.0-only OR GPL-3.0-only (or a Qt commercial license)
- License texts: `LICENSE` (GPL-3.0) and `LICENSES/LGPL-3.0-only.txt` (LGPL-3.0)
- Upstream source: https://code.qt.io/cgit/pyside/pyside-setup.git/
- Distribution: https://pypi.org/project/PySide6-Essentials/

## PySTDF (pystdf/)

- Copyright (C) 2006 Casey Marshall
- License: GPL-2.0-or-later (see the header of each file under `pystdf/` and `V4_2007.py`)

## Python runtime

The Windows ZIP bundles the CPython runtime required by PyInstaller.

- License: Python Software Foundation License Version 2 (PSF-2.0)
- Upstream: https://www.python.org/

## Python dependencies

Versions below are resolved from `requirements.txt` for stdf-reader 0.11.0
(runtime packages and their transitive dependencies). Task 8 verifies every
distribution installed in `.venv` is named in this file.

| Package | Version | License |
|---|---|---|
| PySide6-Essentials | 6.12.1 | LGPL-3.0-only OR GPL-3.0-only (or commercial) |
| shiboken6 | 6.12.1 | LGPL-3.0-only OR GPL-3.0-only (or commercial) |
| numpy | 2.4.6 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |
| pandas | 3.1.2 | BSD-3-Clause |
| matplotlib | 3.11.2 | Matplotlib License (PSF-based, BSD-compatible) |
| xlsxwriter | 3.3.7 | BSD-2-Clause |
| pypdf | 7.4.2 | BSD-3-Clause |
| chardet | 7.8.0 | 0BSD |
| qtawesome | 1.4.2 | MIT |
| qtpy | 2.4.3 | MIT |
| contourpy | 1.4.0 | BSD-3-Clause |
| cycler | 0.12.1 | BSD-3-Clause |
| fonttools | 4.69.1 | MIT |
| kiwisolver | 1.5.1 | BSD-3-Clause |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause |
| pillow | 13.0.0 | MIT-CMU |
| pyparsing | 3.3.4 | MIT |
| python-dateutil | 4.0.0 | BSD-3-Clause |
| tzdata | 2026.6 | Apache-2.0 |

Build-time only (used by PyInstaller during the Windows build; not imported by
stdf-reader at runtime):

| Package | Version | License |
|---|---|---|
| PyInstaller | 6.22.3 | GPL-2.0-or-later with bootloader exception |
| altgraph | 0.17.5 | MIT |
| macholib | 1.16.4 | MIT |
| pyinstaller-hooks-contrib | 2026.11 | Apache-2.0 / GPL-2.0 |
| setuptools | 84.2.1 | MIT |

On Windows, PyInstaller also installs `pefile` (MIT) and `pywin32-ctypes`
0.2.3 (BSD-3-Clause) as build helpers.

## Bundled icon fonts (qtawesome)

QtAwesome bundles the following icon fonts (licensing as stated by the
QtAwesome package metadata):

- Font Awesome 5.15.4 / 6.7.2 — SIL Open Font License 1.1 (Font Awesome Free icons: CC BY 4.0; code: MIT)
- Elusive Icons 2.0 — SIL Open Font License 1.1
- Material Design Icons 5.9.55 / 6.9.96 — Apache License 2.0
- Phosphor Icons 1.3.0 — MIT License
- Remix Icon 2.5.0 — Apache License 2.0
- Microsoft Codicons 0.0.36 — CC BY 4.0
- QtAwesome 1.4.2 — MIT License, Copyright 2015 - The Spyder Development Team

## PyInstaller bootloader

The Windows executable is bootstrapped by the PyInstaller bootloader, which is
licensed under GPL-2.0-or-later with a special exception permitting distribution
of bundled applications.

Corresponding source for this project and the exact dependency versions listed
above is available in the repository at
https://github.com/showjim/STDFReader under the corresponding release tag.
```

- [ ] **Step 4: 修改 `pyproject.toml`**

- 第 2 行：`requires = ["setuptools>=77"]`
- 第 10 行：`license = "GPL-3.0-or-later"`
- 第 11 行：`license-files = ["LICENSE", "LICENSES/*", "THIRD_PARTY_NOTICES.md"]`
- 第 12 行：`requires-python = ">=3.11"`
- 删除 classifiers 中的 `"Programming Language :: Python :: 3.9",` 与 `"Programming Language :: Python :: 3.10",`（第 23-24 行）

- [ ] **Step 5: 修改版本号**

`stdf_reader/__init__.py`：`__version__ = "0.11.0"`。

- [ ] **Step 6: 更新 `README.md` License 段**

第 263-265 行替换为：

```markdown
## License

This project is licensed under the [GNU General Public License v3.0 or later](LICENSE) (GPL-3.0-or-later). Third-party notices are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
```

- [ ] **Step 7: 更新 `MANIFEST.in`**

```
include LICENSE
include README.md
include THIRD_PARTY_NOTICES.md
recursive-include LICENSES *
recursive-include stdf_reader *.py
recursive-include pystdf *.py
prune pystdf/explorer
```

- [ ] **Step 8: 验证**

```bash
python3 - <<'PY'
import tomllib, pathlib
cfg = tomllib.loads(pathlib.Path("pyproject.toml").read_text())
p = cfg["project"]
assert cfg["build-system"]["requires"] == ["setuptools>=77"]
assert p["license"] == "GPL-3.0-or-later"
assert p["license-files"] == ["LICENSE", "LICENSES/*", "THIRD_PARTY_NOTICES.md"]
assert p["requires-python"] == ">=3.11"
assert "Programming Language :: Python :: 3.9" not in p["classifiers"]
assert "Programming Language :: Python :: 3.10" not in p["classifiers"]
for f in ["LICENSE", "LICENSES/LGPL-3.0-only.txt", "THIRD_PARTY_NOTICES.md"]:
    assert pathlib.Path(f).is_file(), f
assert "Version 3, 29 June 2007" in pathlib.Path("LICENSE").read_text().splitlines()[1]
print("Task 1 metadata OK")
PY
! git check-ignore -q --no-index LICENSES/LGPL-3.0-only.txt
git add LICENSES THIRD_PARTY_NOTICES.md .gitignore
git ls-files LICENSES | grep -qx LICENSES/LGPL-3.0-only.txt
python3 -c "import stdf_reader; assert stdf_reader.__version__ == '0.11.0'; print(stdf_reader.__version__)"
```

预期：输出 `Task 1 metadata OK` 和 `0.11.0`；`git check-ignore` 非零退出；`git ls-files` 命中 LGPL 文件（已 staged，不会被忽略）。

- [ ] **Step 9: 提交**

```bash
git add LICENSES THIRD_PARTY_NOTICES.md .gitignore MANIFEST.in pyproject.toml README.md stdf_reader/__init__.py
git commit -m "chore: relicense to GPL-3.0-or-later and bump version to 0.11.0"
```

---

### Task 2: 依赖升级、requirements.txt、compile.bat 与重建 venv

**Files:**
- Modify: `pyproject.toml:31-47`
- Modify: `requirements.txt`
- Modify: `compile.bat`

**Interfaces:**
- Consumes: Task 1 的 `LICENSES/`、`THIRD_PARTY_NOTICES.md`
- Produces: 新 `.venv`（无 PyQt5，含 PySide6-Essentials 6.12.1 / qtawesome 1.4.2 及升级后的依赖），供 Task 3–8 使用

- [ ] **Step 1: 修改 `pyproject.toml` 依赖**

`dependencies` 保持宽松下限，只把 `PyPDF` 改成规范小写 `pypdf`（Q15 A）：

```toml
dependencies = [
    "numpy>=1.24",
    "pandas>=2.0",
    "xlsxwriter>=3.0",
    "matplotlib>=3.7",
    "pypdf>=3.0",
    "chardet>=5.0",
]
```

`[project.optional-dependencies]` 的 `gui` 改为：

```toml
gui = [
    "PySide6-Essentials>=6.10.3,<7",
    "qtawesome>=1.4.2",
]
```

- [ ] **Step 2: 重写 `requirements.txt`**

```
PySide6-Essentials~=6.12.1
numpy~=2.4.6
pandas~=3.1.2
xlsxwriter~=3.3.7
qtawesome~=1.4.2
matplotlib~=3.11.2
pypdf~=7.4.2
chardet~=7.8.0
pyinstaller
```

- [ ] **Step 3: 修改 `compile.bat`**

```
pyinstaller --icon=img\icon.ico --add-data "img/icon.ico;img" --add-data "LICENSE;." --add-data "LICENSES;LICENSES" --add-data "THIRD_PARTY_NOTICES.md;." --hidden-import PySide6.support.deprecated -w --name=STDF_Reader_GUI STDF_Reader_GUI.py
```

- [ ] **Step 4: 重建 `.venv`**

```bash
rm -rf .venv
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip install -e ".[gui]"
.venv/bin/python -m pip check
.venv/bin/python -m pip list
```

预期：`pip check` 输出 `No broken requirements found.`；列表中 `PySide6-Essentials 6.12.1`、`qtawesome 1.4.2`、`numpy 2.4.6`、`pandas 3.1.2`、`matplotlib 3.11.2`、`pypdf 7.4.2`、`chardet 7.8.0`、`xlsxwriter 3.3.7`、`pyinstaller 6.22.3`，且**没有任何 `PyQt5*` 条目**。若 pip 实际解析出的版本与 `THIRD_PARTY_NOTICES.md` 里的版本表不同，在执行 Task 8 前同步更新该表。

- [ ] **Step 5: CLI 回归冒烟（新依赖）**

```bash
mkdir -p /tmp/stdf_smoke && cp sample_stdf/demofile.stdf /tmp/stdf_smoke/
PYTHONPATH="$PWD" .venv/bin/python -m stdf_reader.cli convert-csv /tmp/stdf_smoke/demofile.stdf
# 预期：/tmp/stdf_smoke/demofile.stdf_csv_log.csv 生成
ls -l /tmp/stdf_smoke/demofile.stdf_csv_log.csv
PYTHONPATH="$PWD" .venv/bin/python -m stdf_reader.cli report /tmp/stdf_smoke/demofile.stdf_csv_log.csv
# 预期：/tmp/stdf_smoke/demofile.stdf_analysis_report_*.xlsx 生成
ls -l /tmp/stdf_smoke/demofile.stdf_analysis_report_*.xlsx
PYTHONPATH="$PWD" .venv/bin/python -m stdf_reader.cli pdf /tmp/stdf_smoke/demofile.stdf_csv_log.csv --regex "glxy_OSC"
# 预期：/tmp/stdf_smoke/demofile.stdf_csv_log.csv_results.pdf 生成
ls -l /tmp/stdf_smoke/demofile.stdf_csv_log.csv_results.pdf
```

预期：三条命令均退出码 0，三个输出文件非空。注意：本任务结束时 GUI 仍导入 PyQt5，`stdf-reader-gui` 暂时不可用，Task 4 修复。

- [ ] **Step 6: 提交**

```bash
git add pyproject.toml requirements.txt compile.bat
git commit -m "build: switch GUI dependency to PySide6-Essentials and upgrade dependencies"
```

---

### Task 3: GUI 冒烟测试（红）+ 迁移 `stdf_reader/Threads.py`

**Files:**
- Create: `tests/gui_smoke.py`
- Modify: `stdf_reader/Threads.py:8-9,23-24,143-167,171-172,215,238,265`

**Interfaces:**
- Consumes: Task 2 重建后的 `.venv`
- Produces: `tests/gui_smoke.py`（可独立运行的冒烟脚本）；`stdf_reader.Threads` 只依赖 `PySide6.QtCore.QThread` 与 `PySide6.QtCore.Signal`，`TextParseThread` 已删除

- [ ] **Step 1: 写 `tests/gui_smoke.py`**

```python
# -*- coding:utf-8 -*-
"""Headless GUI smoke test for the PySide6 migration.

Run with:
    QT_QPA_PLATFORM=offscreen EXPECTED_QT_PLATFORM=offscreen python tests/gui_smoke.py
"""
import os
import sys

from PySide6.QtCore import Qt

from stdf_reader import Threads, gui


def main():
    app = gui.QApplication([])
    expected = os.environ.get("EXPECTED_QT_PLATFORM")
    if expected:
        assert app.platformName() == expected, app.platformName()

    # Threads migration: Signal-based signals, unused TextParseThread removed
    assert not hasattr(Threads, "TextParseThread")
    assert hasattr(Threads.PdfWriterThread, "notify_progress_bar")
    assert hasattr(Threads.PdfWriterThread, "notify_status_text")

    window = gui.Application()
    assert window.windowTitle() == "STDF Reader " + gui.Version

    # Matplotlib default backend stays Agg until a plot button switches to QtAgg
    assert gui.matplotlib.get_backend().lower() == "agg"

    # Six toggles use checkStateChanged + Qt.CheckState enums
    window.limit_toggle.setChecked(False)
    assert window.limits_toggled is False
    window.limit_toggle.setChecked(True)
    assert window.limits_toggled is True
    window.group_toggle.setChecked(True)
    assert window.group_toggled is True
    window.cherry_pick_toggle.setChecked(True)
    assert window.cherry_pick_toggled is True
    window.ignore_TNUM_toggle.setChecked(True)
    assert window.ignore_TNUM_toggled is True
    window.ignore_chnum_toggle.setChecked(True)
    assert window.ignore_chnum_toggled is True
    window.output_one_file_toggle.setChecked(False)
    assert window.output_one_file_toggled is False
    window.output_one_file_toggle.setChecked(True)
    assert window.output_one_file_toggled is True

    # Record-type combo uses currentTextChanged
    window.select_stdf_rec_menu.setCurrentIndex(4)
    assert window.rec_name == "MIR"

    # ComboCheckBox setCheckState enum paths: ALL -> partial -> none
    combo = gui.ComboCheckBox()
    combo.loadItems(["T1", "T2"])
    combo.showPopup()
    combo.hidePopup()
    assert combo.qCheckBox[0].checkState() == Qt.CheckState.Unchecked
    combo.qCheckBox[0].setChecked(True)
    assert combo.Selectlist() == ["T1", "T2"]
    assert combo.qLineEdit.text() == "ALL DATA"
    combo.qCheckBox[1].setChecked(False)
    assert combo.Selectlist() == ["T2"]
    assert combo.qLineEdit.text() == "T2"
    combo.qCheckBox[0].setCheckState(Qt.CheckState.Unchecked)
    assert combo.Selectlist() == []
    assert combo.qLineEdit.text() == ""

    window.close()
    app.quit()
    print("GUI smoke OK, platform=" + app.platformName())


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 2: 跑冒烟测试确认失败（红）**

```bash
QT_QPA_PLATFORM=offscreen EXPECTED_QT_PLATFORM=offscreen .venv/bin/python tests/gui_smoke.py
```

预期：`ModuleNotFoundError: No module named 'PyQt5'`（来自 `stdf_reader/gui.py` 的旧导入），非零退出。

- [ ] **Step 3: 迁移 `stdf_reader/Threads.py`**

- 第 8-9 行两行导入替换为一行：`from PySide6.QtCore import QThread, Signal`（`QFileDialog` 仅由将被删除的 `TextParseThread` 使用，不再导入 QtWidgets）。
- 删除 `TextParseThread` 整个类（第 143-167 行，从 `class TextParseThread(QThread):` 到 `class CsvParseThread(QThread):` 之前的空行）。
- 把剩余所有 `pyqtSignal` 替换为 `Signal`：第 23、24、171、172、215、238、265 行。

- [ ] **Step 4: 验证 `Threads.py`**

```bash
.venv/bin/python -c "from stdf_reader import Threads; assert not hasattr(Threads, 'TextParseThread'); assert hasattr(Threads.PdfWriterThread, 'notify_progress_bar'); assert hasattr(Threads.DiagParseThread, 'notify_status_text'); print('Threads OK')"
grep -n "PyQt5\|pyqtSignal\|TextParseThread\|QFileDialog" stdf_reader/Threads.py || true
```

预期：打印 `Threads OK`；grep 无输出。

- [ ] **Step 5: 提交**

```bash
git add tests/gui_smoke.py stdf_reader/Threads.py
git commit -m "test: add GUI smoke test; migrate Threads to PySide6 Signal"
```

---

### Task 4: 迁移 `stdf_reader/gui.py` 并让冒烟通过

**Files:**
- Modify: `stdf_reader/gui.py`
  - 顶部 header 注释块：已按用户要求提前删除（原 1-19 行 + 空行，共 20 行，工作区未提交，随本任务提交）
  - 导入（原始行号）：`28-31,38,42-43`
  - `Application.__init__`：`~69`（`m_drag` 初始化）、`97`、`103`、`125`、`167,172,191,201,207,213`、`250-251`
  - `main_window`/`center`/鼠标事件：`454-491`
  - 旧式枚举 scoped 化：`465-467,523,598,669,675,716-718,769-771,780`
  - 开关槽：`603,611,618,627,634,641`
  - matplotlib 后端：`1549,1821`
  - 删除 `ComboxSTDF`：`1871-1897`（放到 Step 4 最后执行）
  - `ComboCheckBox`：`1900,1924,1927,1941,1947,1969,1973,1977,1985,1986,1990,1992,1993,1997,2012,2016`
  - `main()`：`2063`

> 注意：下面所有行号都是**本次计划编写时原文件的行号**。`stdf_reader/gui.py` 的顶部 header 注释块已在会话中提前删除（20 行），所以当前文件的行号 = 下列行号 - 20；`STDF_Reader_GUI.py` 同理（删除了 19 行，但它会在 Task 5 被整体替换为薄包装）。执行时按代码内容匹配，不要机械按行号跳转；`ComboxSTDF` 的删除刻意放在 Step 4 最后。

**Interfaces:**
- Consumes: Task 3 的 `Threads.py`（`Signal`）与 `tests/gui_smoke.py`
- Produces: `stdf_reader.gui` 可在仅有 PySide6-Essentials 的环境下导入、实例化、交互；`main()` 仍可被 `stdf_reader.gui:main` 与根脚本调用

- [ ] **Step 1: 修改导入（顶部 header 注释块已删除）**

- 顶部 header 注释块（含原 fork 署名行和 PyQt5/PyPDF 等旧引用）已按用户要求删除，无需再处理；`stdf_reader/gui.py` 中的删除会随本任务提交，`STDF_Reader_GUI.py` 的删除会在 Task 5 重写时被覆盖。
- 删除旧 PyQt5 注释导入（原第 28 行 `# from PyQt5.QtWidgets import ...`，现文件第 8 行）。
- 原第 29-31 行（现 9-11 行）改为：
  ```python
  from PySide6.QtWidgets import *
  from PySide6.QtGui import *
  from PySide6.QtCore import *
  ```
- 原第 38 行（现 18 行）加入显式 `sys`：`import time, datetime, logging, re, csv, sys`
- 原第 42-43 行（现 22-23 行）之间插入 `matplotlib.use('Agg')`，即：
  ```python
  import matplotlib
  matplotlib.use('Agg')
  import matplotlib.pyplot as plt
  ```

- [ ] **Step 2: 修改 `Application.__init__` 的初始化、信号连接与下拉框信号**

- 在 `self.data = None` 附近加 `self.m_drag = False`。
- 6 个开关的连接（第 167、172、191、201、207、213 行）：`.stateChanged.connect(` → `.checkStateChanged.connect(`。
- 第 250-251 行改为：
  ```python
  self.select_stdf_rec_menu.currentTextChanged.connect(self.get_rec_name)  # 条目发生改变，发射信号，传递条目内容
  #self.select_stdf_rec_menu.textHighlighted.connect(self.get_rec_name)  # 在下拉列表中，鼠标移动到某个条目时发出信号，传递条目内容
  ```

- [ ] **Step 3: 修复 `main_window` 的 QPalette、`center()` 与鼠标拖动**

第 454-491 行按如下替换：

```python
        self.setWindowOpacity(0.95)  # 设置窗口透明度
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint)  # 隐藏边框
        pe = QPalette()
        self.setAutoFillBackground(True)
        pe.setColor(QPalette.ColorRole.Window, QColor(Qt.GlobalColor.lightGray))
        self.setPalette(pe)
```

`center()`：

```python
    # Centers the window
    def center(self):
        window = self.frameGeometry()
        screen = self.screen() or QApplication.primaryScreen()
        if screen is not None:
            center_point = screen.availableGeometry().center()
            window.moveCenter(center_point)
            self.move(window.topLeft())
```

鼠标事件（参数名统一改为 `event`，避免与 `QMouseEvent` 类名冲突）：

```python
    # 重写三个方法使我们的Example窗口支持拖动,上面参数window就是拖动对象
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.m_drag = True
            self.m_DragPosition = event.globalPosition().toPoint() - self.pos()
            event.accept()
            self.setCursor(QCursor(Qt.CursorShape.OpenHandCursor))

    def mouseMoveEvent(self, event):
        if self.m_drag:
            self.move(event.globalPosition().toPoint() - self.m_DragPosition)
            event.accept()

    def mouseReleaseEvent(self, event):
        self.m_drag = False
        self.setCursor(QCursor(Qt.CursorShape.ArrowCursor))
```

（第 485 行原 `if Qt.LeftButton and self.m_drag:` 恒为真，等价于 `if self.m_drag:`；本步同步改为显式判断。）

- [ ] **Step 4: 迁移 6 个开关槽、`ComboCheckBox`、旧式枚举，并删除 `ComboxSTDF`**

- 第 603、611、618、627、634、641 行：`if state == Qt.Checked:` → `if state == Qt.CheckState.Checked:`。
- `ComboCheckBox` 第 1900 行：`popupAboutToBeShown = Signal()`。
- 第 1924、1927、1941、1947、1985、1997、2012、2016 行：`stateChanged` → `checkStateChanged`。
- `setCheckState` 改为枚举：
  - 第 1969 行 `setCheckState(0)` → `setCheckState(Qt.CheckState.Unchecked)`
  - 第 1973 行 `setCheckState(2)` → `setCheckState(Qt.CheckState.Checked)`
  - 第 1977 行 `setCheckState(1)` → `setCheckState(Qt.CheckState.PartiallyChecked)`
  - 第 1992 行 `setCheckState(2)` → `setCheckState(Qt.CheckState.Checked)`
- `All(self, check_state)` 第 1986、1990、1993 行：
  - `if check_state == 2:` → `if check_state == Qt.CheckState.Checked:`
  - `elif check_state == 1:` → `elif check_state == Qt.CheckState.PartiallyChecked:`
  - `elif check_state == 0:` → `elif check_state == Qt.CheckState.Unchecked:`
- 旧式无作用域枚举改为 PySide6 scoped 写法（review #8）：
  - 第 97 行：`icon.addPixmap(self.pix, QIcon.Normal, QIcon.Off)` → `icon.addPixmap(self.pix, QIcon.Mode.Normal, QIcon.State.Off)`
  - 第 103 行：`QFont("Times", 14, weight=QFont.Bold)` → `QFont("Times", 14, weight=QFont.Weight.Bold)`；第 125 行同样改为 `QFont("Times", 12, weight=QFont.Weight.Bold)`
  - 所有 `QMessageBox.Ok`（第 465-467、598、669、675 行，以及不可达参考代码中的 716-718、769-771 行）→ `QMessageBox.StandardButton.Ok`
  - 第 523、780 行：`QFileDialog.DontUseNativeDialog` → `QFileDialog.Option.DontUseNativeDialog`
- **最后**删除 `ComboxSTDF` 类（按内容匹配，从 `class ComboxSTDF(QWidget):` 到 `class ComboCheckBox(QComboBox):` 之前）。

- [ ] **Step 5: 替换 matplotlib 后端与 `exec_()`**

- 第 1549、1821 行：`matplotlib.use('qt5Agg')` → `matplotlib.use('QtAgg')`（两处；第 1793 行 `matplotlib.use('Agg')` 保持不变）。
- 第 2063 行：`sys.exit(app.exec_())` → `sys.exit(app.exec())`。

- [ ] **Step 6: 运行冒烟测试（绿）**

```bash
QT_QPA_PLATFORM=offscreen EXPECTED_QT_PLATFORM=offscreen .venv/bin/python tests/gui_smoke.py
```

预期：输出 `GUI smoke OK, platform=offscreen`，退出码 0。

若 `ComboCheckBox` 的 `setCheckState(Qt.CheckState.PartiallyChecked)` 在非 tristate 复选框上断言失败，先检查 `showMessage()` 的调用路径，必要时给 `qCheckBox[0]` 设 `setTristate(True)`（只允许此项作为兜底，其他断言不得放宽）。

- [ ] **Step 7: 静态检查无旧 API 残留**

```bash
grep -n "PyQt5\|pyqtSignal\|QDesktopWidget\|QPalette.Background\|qt5Agg\|\.exec_()\|currentIndexChanged\[\|QMessageBox\.Ok\|QFileDialog\.DontUseNativeDialog\|QIcon\.Normal\|QIcon\.Off\|QFont\.Bold" stdf_reader/gui.py stdf_reader/Threads.py || true
.venv/bin/python -m compileall -q stdf_reader
```

预期：grep 无输出；compileall 退出码 0。

- [ ] **Step 8: 提交**

```bash
git add stdf_reader/gui.py
git commit -m "feat: migrate GUI from PyQt5 to PySide6 (Qt 6)"
```

---

### Task 5: 根目录 `STDF_Reader_GUI.py` 改为薄包装

**Files:**
- Replace: `STDF_Reader_GUI.py`（2062 行 → 薄包装）

**Interfaces:**
- Consumes: `stdf_reader.gui.main()`（Task 4），`compile.bat` 仍以 `STDF_Reader_GUI.py` 为 PyInstaller 入口
- Produces: 单入口包装，行为与 `python -m stdf_reader.gui` 一致

- [ ] **Step 1: 重写 `STDF_Reader_GUI.py`**

```python
# -*- coding:utf-8 -*-
"""PyInstaller entry point. The GUI lives in stdf_reader.gui."""

from stdf_reader.gui import main

if __name__ == '__main__':
    main()
```

- [ ] **Step 2: 验证包装可导入并成功启动事件循环**

```bash
.venv/bin/python -c "import STDF_Reader_GUI; assert callable(STDF_Reader_GUI.main); print('wrapper import OK')"
rm -f stdf_reader/app.log
QT_QPA_PLATFORM=offscreen .venv/bin/python - <<'PY'
import os, subprocess, sys, time
env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
p = subprocess.Popen([sys.executable, "STDF_Reader_GUI.py"], env=env,
                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
time.sleep(3)
# 进程必须仍在事件循环中。注意：MyExceptHook 会把启动异常写入 app.log 后 sys.exit(0)，
# 不会在 stdout 打印 Traceback，所以单看 stdout 不够（review #2）。
assert p.poll() is None, p.communicate(timeout=5)
p.terminate()
out, _ = p.communicate(timeout=10)
log = open("stdf_reader/app.log", encoding="utf-8", errors="ignore").read()
assert "Uncaught exception" not in log, log[-2000:]
print("wrapper launch OK")
PY
rm -f stdf_reader/app.log
```

预期：打印 `wrapper import OK` 和 `wrapper launch OK`；`app.log` 中没有 `Uncaught exception`。

- [ ] **Step 3: 提交**

```bash
git add STDF_Reader_GUI.py
git commit -m "refactor: make STDF_Reader_GUI.py a thin wrapper around stdf_reader.gui"
```

---

### Task 6: CI 更新（GUI extra + 无头冒烟）

**Files:**
- Modify: `.github/workflows/python-app.yml`（`on:` 触发器、`test` job、`publish-windows` 条件）

**Interfaces:**
- Consumes: `tests/gui_smoke.py`（Task 3/4）、新 `requirements.txt`/`pyproject.toml`（Task 2）
- Produces: `test` job 在 3.11/3.13/3.14 上安装 `.[gui]` 并跑 offscreen 冒烟；`workflow_dispatch` 可手动预跑；`publish-windows` 只在 `V*` tag 上发布；`build-exe` job 其余逻辑不变

- [ ] **Step 1: 修改触发器和 `test` job**

在文件顶部 `on:` 处追加 `workflow_dispatch:`（review #3，打 tag 前可手动预跑完整 CI）：

```yaml
on:
  push:
    tags:
      - 'V*'
  workflow_dispatch:
```

把 `publish-windows` 的 `if:`（原第 108 行 `if: github.event.deleted == false`）改为，避免手动触发/分支触发误建 Release：

```yaml
    if: github.event.deleted == false && startsWith(github.ref, 'refs/tags/V')
```

在 `Install package` 步骤之前插入：

```yaml
    - name: Install Qt runtime libraries
      run: |
        sudo apt-get update
        sudo apt-get install -y --no-install-recommends \
          libgl1 libegl1 libxkbcommon0 libdbus-1-3 libfontconfig1 \
          libfreetype6 libx11-6 libglib2.0-0t64
```

把 `Install package` 的 `pip install -e .` 改为：

```yaml
        pip install -e ".[gui]"
```

在 `Smoke test` 步骤之后新增：

```yaml
    - name: GUI smoke test (offscreen)
      env:
        QT_QPA_PLATFORM: offscreen
        EXPECTED_QT_PLATFORM: offscreen
        XDG_RUNTIME_DIR: ${{ runner.temp }}
      run: python tests/gui_smoke.py
```

`build-exe` job 不需修改（它装 `requirements.txt` 后走 `pip install -e .`，现有 Windows 冒烟保持）。

- [ ] **Step 2: 本地验证**

```bash
git diff --check
QT_QPA_PLATFORM=offscreen EXPECTED_QT_PLATFORM=offscreen XDG_RUNTIME_DIR=/tmp .venv/bin/python tests/gui_smoke.py
grep -n "workflow_dispatch:\|startsWith(github.ref, 'refs/tags/V')\|Qt runtime libraries\|pip install -e \"\.\[gui\]\"\|GUI smoke test (offscreen)" .github/workflows/python-app.yml
```

预期：`git diff --check` 无输出；冒烟输出 `GUI smoke OK, platform=offscreen`；grep 命中全部新增项。真实 CI 预跑需要先 push 分支后执行 `gh workflow run "Python application" --ref pyside6-gpl3`（列入手动验收清单）。

- [ ] **Step 3: 提交**

```bash
git add .github/workflows/python-app.yml
git commit -m "ci: install PySide6 GUI extra and run offscreen GUI smoke test"
```

---

### Task 7: 文档与注释同步

**Files:**
- Modify: `AGENTS.md:7,43,44,49,50,63,64`
- Modify: `stdf_reader/analysis.py:5`
- Modify: `stdf_reader/cli.py:60-61,94`

**Interfaces:**
- Consumes: Task 1-6 的最终事实（PySide6、GPL-3.0-or-later、薄包装、新依赖）
- Produces: 文档/注释与代码一致

- [ ] **Step 1: 更新 `AGENTS.md`**

- 第 7 行：`optional PyQt5 GUI` → `optional PySide6 GUI`；`Distributed on PyPI under GPL-2.0.` → `Distributed on PyPI under GPL-3.0-or-later.`
- 第 43 行：`so PyQt5 is not required` → `so PySide6 is not required`
- 第 44 行：`PyQt5 main window` → `PySide6 main window`
- 第 49 行：`forked PySTDF parser (GPL)` → `forked PySTDF parser (GPL-2.0-or-later)`
- 第 50 行改为：``- Root-level `STDF_Reader_GUI.py` is a thin wrapper around `stdf_reader.gui:main`, kept because the PyInstaller CI step and README build from it. `V4_2007.py` is unused.``
- 第 63 行：`**No PyQt5 in \`analysis.py\`.**` → `**No PySide6 in \`analysis.py\`.**`
- 第 64 行：`duck-types \`pyqtSignal\`` → `duck-types PySide6 \`Signal\``

- [ ] **Step 2: 更新注释**

- `stdf_reader/analysis.py` 第 5 行：`No GUI (PyQt5) dependencies.` → `No GUI (PySide6) dependencies.`
- `stdf_reader/cli.py`：
  - 第 60 行：`compatible with pyqtSignal(int).emit().` → `compatible with PySide6 Signal(int).emit().`
  - 第 61 行：`works without PyQt5.` → `works without PySide6.`
  - 第 94 行：`compatibility with pyqtSignal.connect().` → `compatibility with PySide6 Signal.connect().`

- [ ] **Step 3: 验证**

```bash
grep -rn "PyQt5\|pyqtSignal\|GPL-2\.0\|GPL v2\|qt5Agg" README.md AGENTS.md SKILL.md stdf_reader/*.py tests/gui_smoke.py || true
git diff --stat pystdf V4_2007.py
```

预期：第一条 grep 在 `README.md`/`AGENTS.md`/`SKILL.md`/`stdf_reader/*.py`/`tests/` 无命中（`pystdf/` 与 `V4_2007.py` 里的 GPL-2.0-or-later 头按要求保留，不在 grep 范围内）；第二条输出为空。

- [ ] **Step 4: 提交**

```bash
git add AGENTS.md stdf_reader/analysis.py stdf_reader/cli.py
git commit -m "docs: update docs and comments for PySide6 and GPL-3.0-or-later"
```

---

### Task 8: 最终打包与全量验证

**Files:**
- 无（仅验证；发现问题回到对应 Task 修复后再验证）

**Interfaces:**
- Consumes: Task 1-7 的全部改动
- Produces: 可交付的 `pyside6-gpl3` 分支；确认 wheel 元数据与许可文件正确

- [ ] **Step 1: 全量本地检查**

```bash
.venv/bin/python -m pip check
.venv/bin/python -m compileall -q stdf_reader pystdf
QT_QPA_PLATFORM=offscreen EXPECTED_QT_PLATFORM=offscreen .venv/bin/python tests/gui_smoke.py
git ls-files --error-unmatch LICENSE LICENSES/LGPL-3.0-only.txt THIRD_PARTY_NOTICES.md tests/gui_smoke.py
.venv/bin/python -c "import chardet; r = chardet.detect('中文编码测试'.encode('gbk')); assert r['encoding']; print('chardet OK:', r['encoding'])"
.venv/bin/python - <<'PY'
import importlib.metadata as md, pathlib
notice = pathlib.Path("THIRD_PARTY_NOTICES.md").read_text().lower()
missing = [(d.metadata["Name"], d.version) for d in md.distributions()
           if d.metadata["Name"].lower() not in notice
           and d.metadata["Name"].lower() not in ("stdf-reader", "pip")]
assert not missing, missing
print("THIRD_PARTY_NOTICES covers all installed distributions")
PY
for f in sample_stdf/demofile.stdf sample_stdf/a595.stdf sample_stdf/lot2.stdf sample_stdf/lot3.stdf; do
  mkdir -p /tmp/stdf_all && cp "$f" /tmp/stdf_all/
  PYTHONPATH="$PWD" .venv/bin/python -m stdf_reader.cli convert-csv "/tmp/stdf_all/$(basename "$f")" >/dev/null
done
ls -l /tmp/stdf_all/*_csv_log.csv
```

预期：`pip check` 通过；compileall 无输出；GUI smoke 输出 `GUI smoke OK, platform=offscreen`；`git ls-files` 命中 4 个文件（证明 `LICENSES/LGPL-3.0-only.txt` 已入库而不是仅存在于磁盘）；chardet 输出 `chardet OK: <encoding>`；`THIRD_PARTY_NOTICES covers all installed distributions`；4 个 sample STDF 都生成非空 `*_csv_log.csv`。

- [ ] **Step 2: 构建 wheel 并检查 PEP 639 元数据与许可文件**

```bash
rm -rf /tmp/stdf_wheel && mkdir -p /tmp/stdf_wheel
.venv/bin/python -m pip wheel --no-deps -w /tmp/stdf_wheel .
.venv/bin/python - <<'PY'
import glob, zipfile
whl = glob.glob("/tmp/stdf_wheel/stdf_reader-0.11.0-*.whl")
assert len(whl) == 1, whl
z = zipfile.ZipFile(whl[0])
names = z.namelist()
for suffix in ("licenses/LICENSE", "licenses/LICENSES/LGPL-3.0-only.txt", "licenses/THIRD_PARTY_NOTICES.md"):
    assert any(n.endswith(suffix) for n in names), suffix
meta = z.read(next(n for n in names if n.endswith(".dist-info/METADATA"))).decode()
assert "License-Expression: GPL-3.0-or-later" in meta, meta[:2000]
assert "Requires-Python: >=3.11" in meta
print("wheel OK:", whl[0])
PY
```

预期：打印 `wheel OK: /tmp/stdf_wheel/stdf_reader-0.11.0-*.whl`。

- [ ] **Step 3: 确认工作区状态与提交历史**

```bash
git status --short
git log --oneline master..HEAD
git diff --stat master..HEAD -- pystdf V4_2007.py
```

预期：`git status` 无未提交改动；`master..HEAD` 包含计划提交和 Task 1-7 的 7 个提交（如 Step 1/2 触发修复则多一个修复提交）；`pystdf`/`V4_2007.py` diff 为空。**不要 push、不要打 tag。**

---

## 手动验收清单（用户执行）

- [ ] 在有显示环境的 macOS 上运行 `.venv/bin/python -m stdf_reader.gui`：窗口居中显示（无边框窗口拖动正常）、标题 `STDF Reader 0.11.0`、左上角图标显示、关闭/最小化/About 按钮正常。
- [ ] 勾选/取消 6 个开关（limit / group / cherry-pick / ignore TNUM / ignore CHNUM / output one file），确认状态与联动（cherry-pick 启用输入框）生效。
- [ ] 下拉多选框 `ComboCheckBox`：展开、全选、半选、取消、输入正则筛选 `showPopup` 不崩溃，`QLineEdit` 文本正确。
- [ ] 通过 "Parse STD/STDF to .csv log" 打开 `sample_stdf/demofile.stdf`：进度条和状态文本更新、完成弹窗出现。
- [ ] 上传生成的 CSV → "Generate data analysis report"（xlsx 打开正常）、选择测试 → "Generate .pdf"、"Plot Selected Tests"（QtAgg 弹窗不卡死/不崩溃）。
- [ ] 手动 push 分支后执行 `gh workflow run "Python application" --ref pyside6-gpl3` 预跑 CI：`test` 三个 Python 版本和 `build-exe` 都通过，且 `publish-windows` 被跳过（确认 workflow_dispatch 不会误发 Release）。
- [ ] 打 `V0.11.0` tag 后等 CI：`test` job 三个 Python 版本均通过 offscreen 冒烟；Windows ZIP 可启动、图标正常、ZIP 内含 `LICENSE`、`LICENSES/` 与 `THIRD_PARTY_NOTICES.md`、`_internal/PySide6` 下有 `qwindows`/`qico`/`qsvg` 插件。
