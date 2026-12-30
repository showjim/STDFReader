# STDF Reader GUI 改进计划（Claude Code 执行版）

> **执行说明（给 Claude Code）**：动手前请先阅读仓库根目录的 `AGENTS.md`。按 **P0 → P1 → P2 → P3** 分阶段执行，每个阶段独立 commit，并在每阶段结束后运行第 7 节的验证命令。

---

## 0. 硬约束与不动项

1. **保留彩蛋（严禁修改）**：右上角黄色按钮 `self.button_about`（使用 `mdi.window-maximize` 图标，点击触发 `aboutecho` 弹出 About 对话框，见 `stdf_reader/gui.py:78-82, 446-450`）是作者有意设计的彩蛋。**保留其图标、配色与点击行为**，仅可修正弹窗内的拼写 `verion` → `version`。
2. **`analysis.py` 零 GUI 依赖**：`stdf_reader/analysis.py` 不得导入 `PySide6`，其 matplotlib 后端必须保持 `Agg`。
3. **CSV 数据契约不变**：5 行多级表头 + 前 16 列固定元数据保持不变，不修改 `FileRead.py` 的输出结构。
4. **冒烟测试兼容**：`tests/gui_smoke.py` 中现有的信号/属性断言必须继续通过，并在每个阶段补充新行为的无头（offscreen）测试断言。
5. **不改版本号、不打 Git Tag**（`V*` tag 会触发发版工作流）。

---

## 1. 现状问题与精确代码定位

| 编号 | 类别 | 现象与根因 | 代码位置 |
|---|---|---|---|
| B1 | Bug | `plot_list_of_tests` 末尾调用 `self.main_window()`，每次点生成 PDF 都会重建 `QTabWidget` 并重复设置布局 | `gui.py:1800` |
| B2 | Bug | 4 个解析线程的 `finished` 均绑定 `set_progress_bar_max`，取消选文件、未找到记录或抛异常时仍弹窗 `"Parse Complete !"` | `gui.py:520,540,559,575,580-582` |
| B3 | Bug | 文件对话框取消后（`filepath[0]` 为空）仍实例化并启动后台 `QThread`；`make_csv_transpose` 用 `len(filepath) >= 1` 判断 `getOpenFileName` 返回的二元组（恒为 2），取消即触发 `FileNotFoundError` | `gui.py:512-523, 535-542, 553-561, 571-578, 1668-1677` |
| B4 | Bug | `setEnabled(False)` 后在 `thread.start()` 下一行立刻 `setEnabled(True)`，防重入完全失效；重复点击还会覆盖同名线程属性导致运行中 `QThread` 被 GC 崩溃 | `gui.py:511-523, 536-542, 555-561, 572-578` |
| B5 | Bug | `process_csv_file()` 校验失败（站点数量不匹配、`int(s)` 转换异常或 `load_csv_data` 抛 `ValueError`）返回后，`open_text()` 依然设置 `file_selected = True` 并启用全部报表按钮 | `gui.py:644-669, 779-825` |
| B6 | Bug | 输出文件名硬编码切片 `self.file_path[:-11]`（假设输入必以 `_csv_log.csv` 结尾），若用户加载重命名后的短文件名（如 `a.csv`）会导致输出路径损坏 | `gui.py:850, 1186, 1598` |
| B7 | Bug | `MyExceptHook.handle_exception` 捕获异常后直接 `sys.exit(0)`，界面静默闪退且无错误提示 | `gui.py:1990-1999` |
| B8 | Bug | 趋势图 `plot_list_of_tests_on_one_figure` 循环内反复覆盖 `units`（只剩最后一个测试项单位），未选测试项时仍弹空白图；S2S 热力图用 `x.split(' - ')[1]` 在测试名含 `' - '` 时截断，未选 ≥2 项时崩溃 | `gui.py:1532-1595, 1804-1840` |
| B9 | Bug | `PdfWriterThread` 写文件遇到 `PermissionError` 时 `while not written: time.sleep(1)` 死循环，关闭主窗口后后台线程无法退出 | `Threads.py:134-147` |
| B10 | 警告 | `QMainWindow` 上直接调用 `self.setLayout(layout)`（无效且触发 Qt 控制台警告）；多处用 `split('/')[-1]` 而非 `os.path.basename` | `gui.py:368`、全文件 |
| U1 | 视觉 | `setFixedSize(750, 350)` < `minimumSizeHint(780, 351)`，配合 32 列网格硬切分导致 `"Ignore Test Numl"`、`"Generate .pdf from selected tests"` 文字截断 | `gui.py:275, 279, 363-424` |
| U2 | 视觉 | 混用 `Times` 衬线字体、`Qt.GlobalColor.lightGray` 背景、`setWindowOpacity(0.95)` 与高饱和杂色图标（黄色 `mdi.sitemap` 几乎不可见） | `gui.py:66, 86, 206, 437-441` |
| U3 | 交互 | 全窗口响应鼠标左键拖拽移动（`mousePressEvent` 未限制在标题栏高度），易与子控件交互冲突 | `gui.py:461-476` |
| U4 | 交互 | `selected_site_line_edit` 用 `setText("Input selected site list here")` 充当占位符并做字符串相等判断 | `gui.py:183, 647` |
| U5 | 交互 | 不支持拖拽文件入窗；加载 CSV 后不显示文件名/颗数/站点数/测试项数；生成耗时 Excel 报表在主线程同步阻塞 UI | `gui.py:758-829, 848, 1184, 1406` |
| U6 | 性能 | `ComboCheckBox.showPopup` 每次弹出都销毁重建全部 `QCheckBox`，上千测试项时明显卡顿；正则过滤用 `re.match`（仅前缀匹配）且残留 `print` | `gui.py:1855-1988` |
| U7 | 架构 | 运行时反复调用 `matplotlib.use('Agg')` / `matplotlib.use('QtAgg')` 并用 `plt.show()` 弹窗；`gui.py` 内残留约 900 行 `return` 之后的不可达参考代码 | `gui.py:22, 669-756, 875-1074, 1207-1290, 1435-1472, 1533, 1615-1661, 1777, 1805` |

---

## 2. 阶段 P0：核心 Bug 修复（最高优先级）

> [!IMPORTANT]
> P0 只修 Bug、不改视觉风格，确保行为正确且可回归测试。

### P0-1 修复布局重复重建与无效 `setLayout`（B1, B10）
- 删除 `gui.py:1800` `plot_list_of_tests()` 中的 `self.main_window()` 调用。
- 删除 `gui.py:368` `main_window()` 中的 `self.setLayout(layout)`（保留 `widget = QWidget(); widget.setLayout(layout); self.setCentralWidget(widget)`）。
- 将 `gui.py` 和 `Threads.py` 中用于取文件名的 `.split('/')[-1]` 统一替换为 `os.path.basename(...)`。

### P0-2 修复文件对话框取消判空与后台线程生命周期（B2, B3, B4, B9）
1. **选文件即判空**：
   - `open_parsing_dialog_csv`：`paths = filepath[0]`，若 `not paths` 则设置状态栏 `'Please select a file'` 并直接 `return`。
   - `open_parsing_dialog_xlsx` / `open_parsing_single_rec` / `open_parsing_diagnosis_ascii` / `make_csv_transpose`：取 `path = filepath[0]`，若 `not path` 则设置状态栏 `'Please select a file'` 并直接 `return`（修复 `make_csv_transpose` 的 `len(filepath) >= 1` bug）。
2. **线程信号规范化（`stdf_reader/Threads.py`）**：
   - 为 `CsvParseThread`、`XlsxParseThread`、`SingleRecParseThread`、`DiagParseThread`、`PdfWriterThread` 统一增加 `notify_error = Signal(str)` 和 `notify_done = Signal(str)`（传输出路径或完成消息），在 `run()` 顶层用 `try ... except Exception as exc:` 捕获异常后记录 `logging.exception(...)` 并 `self.notify_error.emit(str(exc))`。
   - `PdfWriterThread` 中：若 `len(self.selected_tests) == 0`，提前在主线程拦截提示而不启动线程；`PermissionError` 循环增加 `if self.isInterruptionRequested(): return` 或最多重试若干次后通过 `notify_error` 报错退出，并在 `closeEvent` 中对活跃线程调用 `requestInterruption()`。
3. **统一启动辅助方法 `Application._start_task(thread, disable_widgets, show_complete_popup=True)`**：
   - 启动前禁用 `disable_widgets`，将 `thread` 存入 `self._active_threads: list[QThread]` 防止 GC。
   - 连接 `notify_done` → 恢复进度条 `setMaximum(100)` / `setValue(100)`、更新状态栏（仅在 `notify_done` 时弹窗或状态栏提示完成）。
   - 连接 `notify_error` → 恢复进度条、状态栏提示失败，并弹 `QMessageBox.critical(self, "Error", msg)`。
   - 连接 `finished` → 重新启用 `disable_widgets`，从 `self._active_threads` 移除并 `thread.deleteLater()`。
   - 删除原先在 `thread.start()` 后立刻 `setEnabled(True)` 的错误代码。

### P0-3 修复 CSV 加载失败状态与文件名切片（B5, B6）
- **`process_csv_file()` 返回 `bool`**：
  - 将 `[int(s) for s in site_list]` 放入 `try/except ValueError`，非法整数弹窗提示并返回 `False`。
  - 文件数与站点数不匹配、`load_csv_data` 抛异常、或 `self.df_csv.empty` 时均返回 `False`；成功返回 `True`。
  - `open_text()` 中若 `not self.process_csv_file():` 则恢复 `self.txt_upload_button.setEnabled(True)`、重置进度条并 `return`，**绝不**将 `self.file_selected` 置为 `True` 或启用下游按钮。
- **新增路径辅助函数 `_output_stem(file_path: str) -> str`**：
  - 若路径以 `_csv_log.csv`（不区分大小写）结尾则去掉 `_csv_log.csv`，否则用 `os.path.splitext(file_path)[0]`。
  - 替换 `gui.py:850, 1186, 1598` 中的 `self.file_path[:-11]`（同时检查 `generate_s2s_correlation_report` 中 `self.file_path + "_s2s_..."` 拼接成了 `xxx.csv_s2s_...`，一并改为基于 `_output_stem`）。
  - `generate_s2s_correlation_report` 中删除多余的 `self.process_csv_file()` 重复加载调用（`self.df_csv` 在 Step 2 已加载）。

### P0-4 修复全局异常钩子闪退（B7）
- 修改 `MyExceptHook.handle_exception`：记录 `logging.error(...)` 后**不要** `sys.exit(0)`。
- 若 `QApplication.instance()` 存在，通过 `QTimer.singleShot(0, ...)` 在主线程弹出 `QMessageBox.critical`，展示简明错误信息与 `app.log` 所在路径，允许用户继续操作或自行关闭窗口。

### P0-5 修复绘图边界条件与单位覆盖（B8）
- `plot_list_of_tests_on_one_figure`：
  - 若 `not self.selected_tests`，状态栏提示 `'Please select at least one test!'` 并 `return`。
  - 收集所有选中测试的 `units` 集合（忽略空串）：若集合大小为 1 则 `ylabel` 用该单位；若 >1 则 `ylabel` 设为 `'Mixed Units'` 并在每条曲线的 `label` 末尾附上 `[unit]`。
- `make_s2s_correlation_heatmap`：
  - 若 `len(self.selected_s2s_tests) < 2`，状态栏提示 `'Please select at least 2 tests for Site2Site correlation!'`，恢复按钮状态并 `return`。
  - 将 `[x.split(' - ')[1] for x in self.selected_s2s_tests]` 改为 `[x.split(' - ', 1)[1] for x in self.selected_s2s_tests]`，防止测试名本身包含 `' - '` 时出错。

---

## 3. 阶段 P1：视觉布局与核心交互升级

### P1-1 可缩放布局与消除文字截断（U1, U3）
- 移除 `setFixedSize`，改为 `self.setMinimumSize(820, 420)` + `self.resize(860, 440)`。
- 重构 `main_window()` 布局：放弃 32 列 `QGridLayout` 硬编码列宽，改为清晰的纵向 `QVBoxLayout`：
  1. **顶部自定义 `TitleBar` 容器（固定高度 36px）**：左侧图标 + 标题 `STDF Reader <Version>`，中间弹簧，右侧最小化 / **黄色 About 彩蛋按钮（保持原图标与配色）** / 关闭按钮。**仅在 `TitleBar` 上处理鼠标拖拽移动窗口**（解决全窗拖拽冲突 U3）。
  2. **Step 1 & Step 2 并排 `QHBoxLayout`**：两个 `QGroupBox` 等宽或按 `sizePolicy` 自适应，内部用 `QVBoxLayout` + `QHBoxLayout` 放置复选框与主操作按钮，彻底消除 `"Ignore Test Numl"` 截断。
  3. **中部 `QTabWidget`**：各 Tab 内按钮与复选框设置合理间距与 `SizePolicy`，确保 `"Generate .pdf from selected tests"` 完整显示。
  4. **底部状态栏行（`QHBoxLayout`）**：左侧 `status_text`，右侧紧凑 `progress_bar`（开启百分比文本显示）+ 无边框缩放手柄 `QSizeGrip(self)`（使无边框窗口可拖拽右下角调整大小）。

### P1-2 视觉主题收敛（U2）
- 移除 `setWindowOpacity(0.95)`、移除 `Qt.GlobalColor.lightGray` 强制调色板、移除 `QFont("Times", ...)`（改用系统默认 UI 字体，仅用 `font-weight: 600` 区分层级）。
- 编写干净的模块级 `APP_QSS` 浅色现代工程风样式表（白/浅灰分层卡片 `#F8FAFC` / `#FFFFFF`、细边框 `#E2E8F0`、圆角 `6px`、主按钮品牌蓝/次按钮中性描边、禁用态清晰对比）。
- 统一 `qtawesome` 图标配色（例如转换类 `#16A34A`、分析类 `#2563EB`、PDF/绘图 `#DC2626`、其余工具统一深石板色 `#334155`，替换看不清的纯黄色 `color='yellow'`）。
- **再次确认**：右上角红/黄/绿三个按钮样式保留现有圆角彩色风格与彩蛋行为。

### P1-3 占位符、拖拽导入与数据摘要条（U4, U5）
- **`setPlaceholderText`**：`selected_site_line_edit` 改用 `setPlaceholderText("e.g. 0, 1 (one site per file)")`，清空默认 `setText`，删除所有与 `"Input selected site list here"` 的字符串比较（只判断 `text.strip()` 是否非空）。
- **拖拽文件支持（Drag & Drop）**：
  - 主窗口开启 `self.setAcceptDrops(True)`，实现 `dragEnterEvent` 与 `dropEvent`。
  - 抽取 `_parse_stdf_to_csv(paths: list[str])` 与 `_load_csv_files(paths: list[str])`：
    - 拖入 `.stdf` / `.std` / `.stdf.gz` / `.std.gz` → 自动调用 `_parse_stdf_to_csv(paths)`。
    - 拖入 `.csv` → 自动调用 `_load_csv_files(paths)`。
    - 混拖或不支持后缀 → 状态栏提示支持的文件格式。
- **已加载数据集摘要与一键打开输出目录**：
  - 在 Step 2 或状态栏上方增加一行紧凑的数据集信息标签 `dataset_info_label`（未加载时显示 `"No CSV loaded — drop .stdf or .csv files anywhere"`；加载后显示如 `"Loaded: demofile_csv_log.csv (+1 more)  |  240 parts · 4 sites · 128 tests"`）。
  - 增加一个轻量按钮 `"Open Output Folder"`（有最近输出路径或已加载文件时启用，用 `QDesktopServices.openUrl(QUrl.fromLocalFile(folder))` 打开所在目录）。
- **Tab 命名微调**：`'To ATDF'` → `'Export / Extract'`（保留 tooltip 说明含 XLSX / ASCII / 单 Record 提取），`'Some Tools'` → `'Tools'`。
- **耗时 Excel 报表异步化**：新增通用 `FuncThread(QThread)`（接收 `callable` 与进度回调），将 `generate_analysis_report`、`generate_correlation_report`、`generate_s2s_correlation_report`、`make_csv_transpose` 放入后台线程执行，避免大 CSV 生成报表时界面假死。

---

## 4. 阶段 P2：核心控件与绘图架构重构

### P2-1 重构 `ComboCheckBox` 为高性能可搜索多选框（U6）
- **保留兼容接口**：必须保留 `loadItems(items)`、`Selectlist()`、`clear()`，并尽量保持 `tests/gui_smoke.py` 的兼容（若移除 `self.qCheckBox` 列表改为 `QStandardItemModel`，需同步优雅更新 `tests/gui_smoke.py:57-70` 的断言并覆盖全选/部分选/清空/搜索过滤四种场景）。
- **内部实现**：
  - 使用 `QStandardItemModel`（第 0 项 `'ALL DATA'`，其余项 `Qt.ItemFlag.ItemIsUserCheckable`）+ `QSortFilterProxyModel`（或自定义弹出 `QFrame`/`QMenu` 内含顶部搜索 `QLineEdit`、`Select All` / `Select Filtered` / `Clear` 快捷按钮 + `QListView`）。
  - **禁止**在 `showPopup()` 中重建模型或控件，使 5,000+ 测试项弹出延迟降至毫秒级。
  - 搜索框支持大小写不敏感子串或正则（`re.search`，正则语法未完成时自动回退普通子串匹配），不再使用仅匹配前缀的 `re.match`；删除 `print(new_tests_list)`。
  - 选中多项时文本框显示如 `"3 tests selected: 1001 - VDD, ..."`（单选时显示测试全名，全选显示 `"ALL DATA"`，未选为空并带 placeholder `"Select tests..."`）。

### P2-2 内嵌 Qt 绘图对话框，彻底移除运行时 `matplotlib.use()`（U7）
- 新建 `PlotDialog(QDialog)`（位于 `gui.py` 或新模块 `stdf_reader/widgets.py`）：
  - 使用 `from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT` 和 `from matplotlib.figure import Figure`（面向对象 API，不碰全局 `plt` 状态机，也不调 `matplotlib.use('QtAgg')`）。
  - 支持传入单个或多个 `(title, Figure)`（多个 Figure 时在 `PlotDialog` 内用 `QTabWidget` 切换，刚好承载 S2S 热力图的 `"2D Correlogram"` 与 `"3D Site Trending"` 两张图）。
  - 设置 `Qt.WidgetAttribute.WA_DeleteOnClose`，主窗口用列表持有打开的非模态对话框引用并在关闭信号时移除。
- 改造 `plot_list_of_tests_on_one_figure` 与 `make_s2s_correlation_heatmap`：
  - 直接在 `Figure` / `Axes` 对象上绘图（趋势图每站点画 `ax.plot(range(len(arr)), arr, label=...)`，如勾选 `limits_toggled` 且仅选了 1 个测试项，可一并画出上下限虚线）。
  - 删除 `gui.py` 中所有函数内的 `matplotlib.use(...)` 与 `plt.show()`，保证模块顶层 `matplotlib.use('Agg')` 恒定不变（满足 `tests/gui_smoke.py:32` 的断言）。

---

## 5. 阶段 P3：工程化与代码清理

### P3-1 `QSettings` 偏好持久化
- 使用 `QSettings("stdf-reader", "stdf-reader-gui")` 记住：
  - 窗口尺寸与位置（启动时校验仍在可用屏幕范围内）。
  - 上次打开文件的目录（传给 `QFileDialog`）。
  - 常用复选框状态？（**注意**：`tests/gui_smoke.py` 对初始复选框状态有交互测试，持久化恢复若影响测试，可通过构造参数 `Application(restore_settings=True)` 控制，或在 `gui_smoke.py` 中显式测试默认状态）。

### P3-2 清理死代码与通配导入（单独一个 Commit）
- 逐函数核对后，删除 `gui.py` 中 `# --- Original code below (kept as reference, unreachable) ---` 之后的不可达代码块，以及从未被任何方法调用的残留死方法（如 `open_parsing_dialog`、`make_data_summary_report`、`make_duplicate_num_report`、`make_bin_summary`、`make_wafer_map`、`make_correlation_table`、`make_wafer_map_cmp`、`make_s2s_correlation_table`、`get_summary_table`、`list_duplicates_of`——删除前全仓 `grep` 确认零调用）。
- 将 `from PySide6.QtWidgets import *`、`from PySide6.QtGui import *`、`from PySide6.QtCore import *`、`from pystdf.Writers import *` 替换为显式导入（注意保留 `tests/gui_smoke.py` 访问的 `gui.QApplication`、`gui.Version`、`gui.matplotlib`、`gui.Application`、`gui.ComboCheckBox` 导出名）。
- 同步更新 `AGENTS.md` 中关于 `GUI dead-code pattern` 的说明。

---

## 6. 推荐提交拆分

1. `fix(gui): fix layout rebuild, thread lifecycle, cancel crashes, and path slicing (P0)`
2. `feat(gui): resizable layout, modern QSS theme, drag-and-drop, and async reports (P1)`
3. `refactor(gui): model-based searchable ComboCheckBox and embedded Qt PlotDialog (P2)`
4. `chore(gui): persist preferences with QSettings and remove unreachable legacy code (P3)`

---

## 7. 阶段验证清单（每阶段必跑）

```bash
source .venv/bin/activate

# 1. CLI 与基础解析不受影响
stdf-reader --help
stdf-reader extract-record sample_stdf/demofile.stdf --type MIR

# 2. 无头 GUI 冒烟测试（确保无 Qt layout 警告、断言全绿）
QT_QPA_PLATFORM=offscreen EXPECTED_QT_PLATFORM=offscreen python tests/gui_smoke.py

# 3. 确认 analysis.py 未引入 PySide6
! grep -rn "PySide6" stdf_reader/analysis.py
```

此外，在 P1 和 P2 完成后，运行一段简短的 offscreen 截图脚本（遍历 4 个 Tab 并 `window.grab().save(...)`），检查生成的 PNG：
- 没有任何按钮或复选框文字出现截断；
- 右上角红/黄/绿三颗按钮完好，点击 `window.button_about` 依然触发 `aboutecho`；
- 模拟加载由 `sample_stdf/demofile.stdf` 转换出的 CSV，验证 `dataset_info_label` 正确展示颗数、站点数与测试项数，且 `PlotDialog` 在 offscreen 模式下实例化不报错。
