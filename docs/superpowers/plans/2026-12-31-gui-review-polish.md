# STDF Reader GUI 终审打磨与残余边界修复计划（P4 Polish）

> **给 Claude Code 的执行说明**：前序 P0–P3 实施质量很高。本计划基于实机离屏渲染截图与全量代码走查，整理出最后 **4 项视觉打磨** 与 **5 项残余交互/边界修复**。请先读 `AGENTS.md`，继续遵守“右上角黄色 `button_about` 彩蛋原样不动”与“`analysis.py` 零 `PySide6` 依赖”两条硬约束，完成修改与测试后做一次收尾提交。

---

## 一、视觉与样式打磨（`APP_QSS` & 图标配色）

### V1. 修复主按钮图标撞色/隐身（`stdf_reader/gui.py:374-390`）
- **问题**：`stdf_upload_button` 与 `txt_upload_button` 均设置了 `objectName = 'primaryButton'`（蓝底 `#2563EB`、白字 `#FFFFFF`），但 `txt_upload_button` 的图标颜色是 `ICON_ANALYZE = '#2563EB'`，导致**蓝色上传图标在同色蓝底上完全隐身**；`stdf_upload_button` 蓝底配绿色图标对比度也偏低。
- **改法**：将 `stdf_upload_button` 和 `txt_upload_button` 两个 `#primaryButton` 的 `qta.icon(...)` 颜色统一改为 `color='#FFFFFF', color_active='#EFF6FF'`。其余白底次级按钮保持现有语义图标色不变。

### V2. 修复主界面 `QCheckBox` 勾选态缺少 `✓` 对勾及文字右缘紧贴相邻控件（`stdf_reader/gui.py:151-176`）
- **问题**：
  1. `APP_QSS` 重写了 `QCheckBox::indicator` 的 `background` 与 `border` 后，Qt 不再绘制原生对勾符号，勾选态渲染成了**没有 `✓` 的纯蓝实心方块**（且未处理 `:indeterminate`）。
  2. QSS 为 `QCheckBox` 设置 `font-weight: 500` 后，控件 `sizeHint` 右侧余量不足，导致 `Ignore Test Number`、`Enable Cherry-Pick`、`Plot against failure limits` 的末尾字母几乎紧贴右侧相邻控件（仅 0–1px 间距）。
- **改法**：
  1. 在 `QCheckBox` 样式中增加 `padding-right: 8px;` 拉开水平呼吸感。
  2. **二选一修复对勾显示**：
     - 方案 A（推荐，最稳健）：移除 `APP_QSS` 中覆盖原生绘制的 `QCheckBox::indicator*` 自定义块，交由 Qt 原生绘制清晰的带 `✓` / `-` 指示器（与目前 `ComboCheckBox` 弹窗内 `QListView` 的原生勾选效果一致）；
     - 方案 B：若保留自定义蓝底指示器，必须通过内联/打包资源（或自绘子类）为 `:checked` 绘制白色 `✓`、为 `:indeterminate` 绘制白色 `-`，并在离屏截图下验证 `✓` 清晰可见。

### V3. 修复进度条 `100%` 文字对比度与空闲外观（`stdf_reader/gui.py:218-229, 784-789`）
- **问题**：`QProgressBar::chunk` 背景为深蓝 `#2563EB`，而文字颜色为深灰 `#334155`，进度超过 50%（尤其 `100%`）时深灰字叠在深蓝底上难以辨认；初始 `value=0` 时纯白圆角框无文字，外观像一个空的 `QLineEdit`。
- **改法**：
  - 将 `QProgressBar` 背景改为柔和轨道灰（如 `#E2E8F0`，`border: none`），使空闲态明确呈现为进度槽而非文本输入框；
  - 将进度文字放到进度条外部或调整配色（例如 `QProgressBar` 文字设高对比色/加浅色轨道，或改用 `#93C5FD` / `#3B82F6` 搭配清晰文字，也可以关闭条内嵌字并在进度条左侧紧邻一个小号百分比 `QLabel`，只要保留 `self.progress_bar` 对象的数值行为兼容现有测试即可）。

### V4. 标签栏左对齐与 `QComboBox` 下拉箭头圆角统一（`stdf_reader/gui.py:177-217`）
- **问题**：
  1. macOS 下 `QTabWidget::tab-bar` 默认居中悬浮，未与上方 `Step 1` 卡片左缘对齐。
  2. `QComboBox` 自定义圆角边框后未定义 `QComboBox::drop-down`，右侧下拉按钮回退成了老式直角灰框。
- **改法**：
  - 在 `APP_QSS` 中增加 `QTabWidget::tab-bar { left: 0px; alignment: left; }`；
  - 为 `QComboBox::drop-down` 补齐无边框圆角样式（`subcontrol-origin: padding; subcontrol-position: top right; width: 24px; border: none; background: transparent;`），若自定义 `drop-down` 隐藏了原生箭头，可用 `qta.icon('mdi.chevron-down')` 或保留原生箭头绘制确保下拉三角清晰可见。

---

## 二、残余交互与边界逻辑修复

### F1. 修复 Cherry-Pick 校验失败后站点输入框被锁死（`stdf_reader/gui.py:1248-1285` & `tests/gui_smoke.py:1487`）
- **问题**：勾选 `Enable Cherry-Pick` 后，若用户输入了错误的站点数导致 `_load_csv_files` 返回 `False`，失败清理分支第 1281 行执行了 `self.selected_site_line_edit.setEnabled(False)`——此时 `cherry_pick_toggle` 仍是勾选状态，但输入框被锁死，用户必须先取消勾选再重新勾选才能改输入。
- **改法**：
  1. 将 `stdf_reader/gui.py:1281` 的 `self.selected_site_line_edit.setEnabled(False)` 改为 `self.selected_site_line_edit.setEnabled(self.cherry_pick_toggled)`。
  2. 同步更新 `tests/gui_smoke.py:1487` 中的断言（当时 `cherry_pick_toggle` 为 `True`，失败后 `selected_site_line_edit.isEnabled()` 应保持 `True`）。
  3. 顺手删除 `stdf_reader/gui.py:1248-1251` 遗留的 `if lower_path.endswith(".txt"): pass / elif lower_path.endswith(".std"): pass` 死分支，只保留 `if lower_path.endswith(".csv"): loaded = self.process_csv_file()`，其余后缀一律走 `loaded = False; unsupported = True`（并补充 `.txt`/`.std` 传入 `_load_csv_files` 返回 `False` 的测试断言）。

### F2. 补齐所有转换/输出路径对 `Open Output Folder` 的启用（`stdf_reader/gui.py` & `stdf_reader/Threads.py`）
- **问题**：目前仅 Step 2 加载 CSV 与生成 Excel/子 CSV 调用了 `self._remember_output(...)`；若用户只用 Step 1 转 CSV、Tab 3 导出 XLSX / Diagnosis ASCII / Single Record、或生成 PDF，`Open Output Folder` 按钮不会更新最近输出路径（未加载 CSV 时甚至一直处于灰色禁用态）。
- **改法**：
  - 为 `CsvParseThread`、`XlsxParseThread`、`SingleRecParseThread`、`DiagParseThread`、`PdfWriterThread` 保存实际生成的 `self.output_path`（例如 `CsvParseThread` 保存最后一个或汇总 CSV 路径，`SingleRecParseThread` 仅在确实写出文件 `output` 非空时保存，未找到记录不保存）。
  - 在 `_parse_stdf_to_csv`、`open_parsing_dialog_xlsx`、`open_parsing_single_rec`、`open_parsing_diagnosis_ascii`、`plot_list_of_tests` 的 `_start_task(..., on_done=...)` 中，当 `thread.output_path` 非空时调用 `self._remember_output(thread.output_path)`。

### F3. 让 `Plot Selected Tests` 支持 `Plot tendency by file`，并在生成 PDF 时同步禁用 `group_toggle`（`stdf_reader/gui.py:1654, 1659-1728`）
- **问题**：
  1. `Data Analysis` 页下方的 `Plot tendency by file`（`self.group_toggled`）目前只影响 `Generate .pdf`，右侧 `Plot Selected Tests`（`plot_list_of_tests_on_one_figure`）始终按 `SITE_NUM` 分组而忽略该复选框。
  2. `plot_list_of_tests` 启动 `PdfWriterThread` 时禁用了 `limit_toggle`，却漏了 `group_toggle`。
- **改法**：
  1. `plot_list_of_tests` 的 `disable_widgets` 列表补上 `self.group_toggle`。
  2. `plot_list_of_tests_on_one_figure` 中参考 `PdfWriterThread`：若 `self.group_toggled` 为真且 `'FILE_NAM' in self.df_csv.columns`，按 `self.df_csv['FILE_NAM'].unique()` 分组绘制曲线并生成图例；否则按 `self.sdr_parse`（`SITE_NUM`）分组。

### F4. 修复 `ComboCheckBox` 搜索过滤误匹配 `ALL DATA` 及重复点击重开弹窗（`stdf_reader/gui.py:1747-1755, 1976-2006`）
- **问题**：
  1. 搜索框输入 `"a"` 或 `"data"` 时，第 0 行 `ALL DATA` 会被过滤出来；此时点击 `ALL DATA` 会把所有隐藏的未匹配测试项也一并全选（过滤状态下用户已有专门的 `Select Filtered` 按钮）。
  2. 弹窗打开状态下点击 `ComboCheckBox` 本体想收起弹窗时，`Qt.WindowType.Popup` 会在鼠标按下瞬间先自动隐藏弹窗，紧接着组合框触发 `showPopup()` 判定 `isVisible() == False`，导致弹窗闪一下又立刻重新弹开。
- **改法**：
  1. `_ComboFilterProxyModel.filterAcceptsRow` 中：当 `self._filter_text` 非空且 `source_row == 0` 时直接 `return False`（搜索词清空时 `ALL DATA` 正常显示）。
  2. 为 `_popup` 记录最近一次非主动 `hidePopup()` 触发的自动 `Hide` 事件时间戳（在 `hidePopup()` 中设标志位区分程序主动关闭与外部鼠标点击引起的 `Qt.Popup` 自动失焦关闭）：若 `showPopup()` 距离自动失焦关闭小于 `0.15s`，则跳过本次重新弹出，从而确保直接调用 `combo.showPopup(); combo.hidePopup(); combo.showPopup()` 的自动化测试不受影响，同时真实用户点击下拉框本体能正常收起弹窗。

### F5. `make_s2s_correlation_heatmap` 增加异常恢复保护（`stdf_reader/gui.py:1517-1579`）
- **问题**：第 1517–1518 行禁用了 `select_s2s_test_menu` 与 `generate_heatmap_button`，若后续索引或绘图抛异常（例如存在同名不同号测试项或空相关性矩阵），没有 `try...finally` 恢复启用态，控件会永久卡死。
- **改法**：将绘图逻辑包裹在 `try ... finally:` 中确保 `self.select_s2s_test_menu.setEnabled(True)` 与 `self.generate_heatmap_button.setEnabled(True)` 必定执行；若捕获异常则记录日志并通过状态栏/`QMessageBox.warning` 友好提示。

---

## 三、验证清单

修改完成后请依次执行：

```bash
source .venv/bin/activate

# 1. 运行扩充后的无头 GUI 冒烟测试（为 V1-V4 / F1-F5 新增回归断言）
QT_QPA_PLATFORM=offscreen EXPECTED_QT_PLATFORM=offscreen python tests/gui_smoke.py

# 2. CLI 回归校验（清理临时生成文件）
stdf-reader --help
stdf-reader extract-record sample_stdf/demofile.stdf --type MIR && rm -f sample_stdf/demofile.stdf_MIR_Rec.csv

# 3. 确认 analysis.py 零 PySide6 依赖
! grep -rn "PySide6" stdf_reader/analysis.py
```

并用一段离屏截图脚本（`QT_QPA_PLATFORM=offscreen` + `window.grab().save(...)`）渲染主窗口核查：
1. Step 1 与 Step 2 两个蓝色主按钮上的白色图标清晰可见；
2. 主窗口已勾选的 `QCheckBox` 有清晰的 `✓` 标记，且复选框文字与右侧相邻控件有充足间距；
3. 4 个 Tab 页签靠左对齐，`QComboBox` 右侧下拉箭头与圆角边框浑然一体，进度条 `0%` 与 `100%` 状态均清晰美观；
4. 右上角红/黄/绿三颗按钮及黄色 About 彩蛋完好无损。
