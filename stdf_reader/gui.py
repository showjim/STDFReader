###################################################

#######################
# IMPORTING LIBRARIES #
#######################

from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame,
    QGraphicsDropShadowEffect, QGraphicsPathItem, QGraphicsScene,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListView, QMainWindow,
    QMessageBox, QProgressBar, QPushButton, QSizeGrip, QSizePolicy,
    QStyle, QStyledItemDelegate, QStyleOptionViewItem, QTabWidget,
    QVBoxLayout, QWidget,
)
from PySide6.QtGui import (
    QColor, QDesktopServices, QFontMetrics, QIcon, QImage, QPainter,
    QPainterPath, QPen, QPixmap, QStandardItem, QStandardItemModel,
)
from PySide6.QtCore import (
    QEvent, QPoint, QPointF, QRectF, QSettings, QSortFilterProxyModel, Qt,
    QTimer, QUrl, Signal,
)

from abc import ABC
import numpy as np
import pandas as pd
import time, datetime, logging, re, sys
import xlsxwriter
import qtawesome as qta
import os
import matplotlib
matplotlib.use('Agg')
from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from mpl_toolkits.mplot3d import Axes3D

# from numba import jit
from stdf_reader.Backend import Backend
from stdf_reader.Threads import (PdfWriterThread, CsvParseThread, XlsxParseThread,
                                 DiagParseThread, SingleRecParseThread, FuncThread)
from stdf_reader import analysis as stdf_analysis
from stdf_reader import __version__ as Version

pathname = os.path.dirname(__file__)


def _output_stem(file_path):
    """Return the output base path for reports generated from ``file_path``."""
    if not file_path:
        return ''
    suffix = '_csv_log.csv'
    if file_path.lower().endswith(suffix):
        return file_path[:-len(suffix)]
    return os.path.splitext(file_path)[0]


ICON_CONVERT = '#16A34A'
ICON_CONVERT_ACTIVE = '#15803D'
ICON_ANALYZE = '#2563EB'
ICON_ANALYZE_ACTIVE = '#1D4ED8'
ICON_PLOT = '#DC2626'
ICON_PLOT_ACTIVE = '#B91C1C'
ICON_TOOL = '#334155'
ICON_TOOL_ACTIVE = '#0F172A'

APP_QSS = """
QMainWindow {
    background: transparent;
}
QDialog {
    background: #F8FAFC;
    color: #0F172A;
    font-family: -apple-system, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
}
QWidget#centralWidget {
    background: transparent;
    color: #0F172A;
    font-family: -apple-system, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
}
QFrame#windowFrame {
    background: #F8FAFC;
    color: #0F172A;
    border: 1px solid #94A3B8;
    border-radius: 8px;
    font-family: -apple-system, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
}
QFrame#windowFrame[windowActive="false"] {
    border-color: #CBD5E1;
}
QWidget#titleBar {
    background: #F1F5F9;
    border-top-left-radius: 7px;
    border-top-right-radius: 7px;
    border-bottom: 1px solid #CBD5E1;
}
QLabel#windowTitle {
    color: #0F172A;
    font-size: 14px;
    font-weight: 600;
}
QLabel#statusText {
    color: #475569;
    font-weight: 500;
}
QLabel#datasetInfoLabel {
    color: #64748B;
    font-size: 12px;
}
QLabel#comboArrow {
    background: transparent;
    border: none;
}
QGroupBox {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 6px;
    margin-top: 12px;
    padding: 8px 12px 8px 12px;
    color: #334155;
    font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    padding: 0 6px;
    background: #F8FAFC;
    color: #334155;
}
QPushButton {
    background: #FFFFFF;
    color: #1E293B;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 3px 10px;
    min-height: 18px;
    font-weight: 500;
}
QPushButton:hover {
    background: #F1F5F9;
    border-color: #94A3B8;
}
QPushButton:pressed {
    background: #E2E8F0;
}
QPushButton:disabled {
    background: #F1F5F9;
    color: #94A3B8;
    border-color: #E2E8F0;
}
QPushButton#primaryButton {
    background: #2563EB;
    color: #FFFFFF;
    border: 1px solid #1D4ED8;
}
QPushButton#primaryButton:hover {
    background: #1D4ED8;
}
QPushButton#primaryButton:pressed {
    background: #1E40AF;
}
QPushButton#primaryButton:disabled {
    background: #BFDBFE;
    color: #EFF6FF;
    border-color: #BFDBFE;
}
QCheckBox {
    color: #334155;
    spacing: 6px;
    font-weight: 500;
    padding-right: 8px;
}
QLineEdit, QComboBox {
    background: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 3px 8px;
    min-height: 18px;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border: none;
    background: transparent;
}
QComboBox::down-arrow {
    image: none;
}
QLineEdit:focus, QComboBox:focus {
    border: 1px solid #2563EB;
}
QLineEdit:disabled, QComboBox:disabled {
    background: #F1F5F9;
    color: #94A3B8;
    border-color: #E2E8F0;
}
QTabWidget::pane {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 6px;
    top: -1px;
}
QTabWidget::tab-bar {
    left: 0px;
    alignment: left;
}
QTabBar::tab {
    background: #E2E8F0;
    color: #475569;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 5px 12px;
    margin-right: 4px;
    font-weight: 500;
}
QTabBar::tab:selected {
    background: #FFFFFF;
    color: #0F172A;
    font-weight: 600;
}
QTabBar::tab:hover:!selected {
    background: #CBD5E1;
}
QProgressBar {
    background: #E2E8F0;
    border: none;
    border-radius: 6px;
    color: #0F172A;
    font-size: 11px;
    font-weight: 600;
    text-align: center;
}
QProgressBar::chunk {
    background: #60A5FA;
    border-radius: 5px;
}
QSizeGrip {
    background: transparent;
    border: none;
}
"""


class StyledComboBox(QComboBox):
    """Rounded combo box with a painted chevron overlay for the drop-down."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._arrow_label = QLabel(self)
        self._arrow_label.setObjectName('comboArrow')
        self._arrow_label.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._arrow_label.setPixmap(
            qta.icon('mdi.chevron-down', color='#64748B').pixmap(14, 14))
        self._arrow_label.setFixedSize(16, 16)
        self._arrow_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._arrow_label.raise_()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._arrow_label.move(self.width() - 20,
                               (self.height() - 16) // 2)
        self._arrow_label.raise_()


class _ShadowContainer(QWidget):
    """Translucent outer wrapper that paints a cached true Gaussian drop shadow.

    Instead of attaching QGraphicsDropShadowEffect directly to window_frame
    (which forces Qt to rasterize child widgets offscreen and softens ClearType
    fonts on Windows high-DPI displays), the Gaussian blur is rendered once per
    (size, dpr, active) into a cached QPixmap via an offscreen QGraphicsScene
    and blitted behind window_frame.
    """

    SHADOW_MARGINS = (18, 12, 18, 20)  # left, top, right, bottom
    CORNER_RADIUS = 8.0

    def __init__(self, parent=None):
        super().__init__(parent)
        self._frame = None
        self._active = True
        self._shadow_cache_key = None
        self._shadow_pixmap = None
        self.setObjectName('centralWidget')
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def set_frame(self, frame):
        self._frame = frame
        self._shadow_cache_key = None

    def set_active(self, active):
        active = bool(active)
        if self._active != active:
            self._active = active
            self._shadow_cache_key = None
            self.update()

    def _ensure_shadow_pixmap(self, frame_rect):
        w, h = self.width(), self.height()
        dpr = max(1.0, float(self.devicePixelRatioF()))
        key = (w, h, round(dpr, 2), self._active,
               frame_rect.x(), frame_rect.y(),
               frame_rect.width(), frame_rect.height())
        if self._shadow_cache_key == key and self._shadow_pixmap is not None:
            return self._shadow_pixmap

        img = QImage(
            max(1, int(round(w * dpr))),
            max(1, int(round(h * dpr))),
            QImage.Format.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(dpr)
        img.fill(Qt.GlobalColor.transparent)

        scene = QGraphicsScene(0, 0, w, h)
        path = QPainterPath()
        path.addRoundedRect(frame_rect, self.CORNER_RADIUS, self.CORNER_RADIUS)
        item = QGraphicsPathItem(path)
        item.setPen(Qt.PenStyle.NoPen)
        item.setBrush(QColor(15, 23, 42, 255))

        effect = QGraphicsDropShadowEffect()
        if self._active:
            effect.setBlurRadius(18.0)
            effect.setOffset(0.0, 4.0)
            effect.setColor(QColor(15, 23, 42, 95))
        else:
            effect.setBlurRadius(14.0)
            effect.setOffset(0.0, 2.5)
            effect.setColor(QColor(15, 23, 42, 50))
        item.setGraphicsEffect(effect)
        scene.addItem(item)

        painter = QPainter(img)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        try:
            scene.render(painter, QRectF(0, 0, w, h), QRectF(0, 0, w, h))
            # Clear the interior behind window_frame so only the soft outer
            # Gaussian shadow remains and never bleeds through rounded corners.
            inner_path = QPainterPath()
            inner_path.addRoundedRect(
                frame_rect.adjusted(1.0, 1.0, -1.0, -1.0),
                max(0.0, self.CORNER_RADIUS - 1.0),
                max(0.0, self.CORNER_RADIUS - 1.0))
            painter.setCompositionMode(
                QPainter.CompositionMode.CompositionMode_Clear)
            painter.fillPath(inner_path, Qt.GlobalColor.transparent)
        finally:
            painter.end()

        self._shadow_pixmap = QPixmap.fromImage(img)
        self._shadow_cache_key = key
        return self._shadow_pixmap

    def paintEvent(self, event):
        if self._frame is None:
            return
        frame_rect = QRectF(self._frame.geometry())
        if frame_rect.isEmpty() or self.width() <= 0 or self.height() <= 0:
            return

        shadow = self._ensure_shadow_pixmap(frame_rect)
        painter = QPainter(self)
        try:
            painter.drawPixmap(0, 0, shadow)
        finally:
            painter.end()


class TitleBar(QWidget):
    """Custom title bar that is the only region allowed to drag the window."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._drag_position = None
        self.setObjectName('titleBar')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(36)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_position = (
                event.globalPosition().toPoint() - self.window().frameGeometry().topLeft())
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if (self._drag_position is not None
                and event.buttons() & Qt.MouseButton.LeftButton):
            self.window().move(event.globalPosition().toPoint() - self._drag_position)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_position = None
        event.accept()


class PlotDialog(QDialog):
    """Non-modal Qt dialog that embeds one or more matplotlib figures."""

    def __init__(self, plots, parent=None):
        super().__init__(parent)
        if (isinstance(plots, tuple) and len(plots) == 2
                and isinstance(plots[0], str)
                and isinstance(plots[1], Figure)):
            plots = [plots]
        self.plots = list(plots)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setModal(False)
        self.setWindowTitle(
            self.plots[0][0] if len(self.plots) == 1 else 'STDF Reader Plots')
        self.resize(900, 650)
        self.setStyleSheet(APP_QSS)

        self.canvases = []
        self.toolbars = []
        self.tabs = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        if len(self.plots) > 1:
            self.tabs = QTabWidget(self)
            layout.addWidget(self.tabs, 1)
            for title, figure in self.plots:
                self.tabs.addTab(self._build_canvas_page(figure), title)
        else:
            layout.addWidget(self._build_canvas_page(self.plots[0][1]), 1)

        button_row = QHBoxLayout()
        button_row.addStretch(1)
        close_button = QPushButton('Close', self)
        close_button.clicked.connect(self.close)
        button_row.addWidget(close_button)
        layout.addLayout(button_row)

    def _build_canvas_page(self, figure):
        page = QWidget(self)
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)
        canvas = FigureCanvasQTAgg(figure)
        toolbar = NavigationToolbar2QT(canvas, page)
        self.canvases.append(canvas)
        self.toolbars.append(toolbar)
        page_layout.addWidget(toolbar)
        page_layout.addWidget(canvas, 1)
        canvas.draw()
        return page


###################################################

########################
# QT GUI FUNCTIONALITY #
########################

# These are the functions for the QMainWindow/widget application objects that run the whole interface
class Application(QMainWindow):  # QWidget):

    # Construct me
    def __init__(self, restore_settings=True):
        super().__init__()
        # Force Qt Light color scheme so native controls (checkboxes, disabled
        # icons, dialogs) match our light APP_QSS even when macOS/Windows is in
        # Dark Mode.
        app_instance = QApplication.instance()
        if app_instance is not None:
            hints = app_instance.styleHints()
            if hasattr(hints, 'setColorScheme'):
                hints.setColorScheme(Qt.ColorScheme.Light)

        self._settings = (QSettings('stdf-reader', 'stdf-reader-gui')
                          if restore_settings else None)
        self._last_dir = ''

        # Have to read the imported .txt file but I'm not totally sure how
        self.data = None
        self.number_of_sites = None
        self.list_of_test_numbers = []
        self.list_of_test_numbers_string = []
        self.tnumber_list = []
        self.tname_list = []

        self.test_info_list = []
        self.df_csvs = []
        self.df_csv = pd.DataFrame()
        self.sdr_parse = []
        self.list_of_duplicate_test_numbers = []
        self.s2s_correlation_report_df = pd.DataFrame()
        self.file_paths = []
        self._active_threads = []
        self._plot_dialogs = []
        self._close_pending = False
        self._quit_after_close = False
        self.last_output_path = None
        self.setAcceptDrops(True)

        # exitAct = QAction(QIcon('exit.png'), '&Exit', self)
        # exitAct.setShortcut('Ctrl+Q')
        # exitAct.triggered.connect(qApp.quit)
        # aboutAct = QAction(QIcon('about.png'), '&About', self)
        # aboutAct.triggered.connect(self.aboutecho)
        #
        # menubar = self.menuBar()
        # fileMenu = menubar.addMenu('&File')
        # helpMenu = menubar.addMenu('&Help')
        # fileMenu.addAction(exitAct)
        # helpMenu.addAction(aboutAct)

        # Set icon for window, the img path should be full absolute path for compiling
        self.pix = QPixmap(os.path.join(pathname, 'img', 'icon.ico'))
        icon = QIcon()
        icon.addPixmap(self.pix, QIcon.Mode.Normal, QIcon.State.Off)
        self.setWindowIcon(icon)

        # Set the window title
        self.window_title = QLabel()
        self.window_title.setText('STDF Reader ' + Version)
        self.window_title.setObjectName('windowTitle')
        self.window_title.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.window_title_img = QLabel()
        self.window_title_img.setPixmap(self.pix)
        self.window_title_img.setScaledContents(True)
        self.window_title_img.setFixedSize(20, 20)
        self.window_title_img.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self.button_close = QPushButton(
            qta.icon('mdi.window-close', color='#0F172A'), '')
        self.button_about = QPushButton(
            qta.icon('mdi.window-maximize', color='#0F172A'), '')
        self.button_mini = QPushButton(
            qta.icon('mdi.window-minimize', color='#0F172A'), '')
        for button in (self.button_close, self.button_about, self.button_mini):
            button.setFixedSize(26, 26)
            button.setToolTip('')
        self.button_close.clicked.connect(self.close)
        self.button_about.clicked.connect(self.aboutecho)
        self.button_mini.clicked.connect(self.showMinimized)

        self.status_text = QLabel()
        self.status_text.setText('Welcome!')
        self.status_text.setObjectName('statusText')

        self.step_1 = QGroupBox('Step 1: Convert to CSV')

        self.step_2 = QGroupBox('Step 2: Upload CSV for Analysis')
        # self.step_2.setTitle('Step 2: Upload CSV for Analysis')

        # Button to parse to .csv
        self.stdf_upload_button = QPushButton(
            qta.icon('fa5s.file-csv', color='#FFFFFF', color_active='#EFF6FF'),
            'Parse STD/STDF to .csv log')
        self.stdf_upload_button.setObjectName('primaryButton')
        self.stdf_upload_button.setToolTip(
            'Browse for stdf to create .csv file. This is helpful when doing data analysis')
        self.stdf_upload_button.clicked.connect(self.open_parsing_dialog_csv)

        # Button to upload the .txt file to work with
        self.txt_upload_button = QPushButton(
            qta.icon('fa5s.file-upload', color='#FFFFFF', color_active='#EFF6FF'),
            'Upload parsed .csv file')
        self.txt_upload_button.setObjectName('primaryButton')
        self.txt_upload_button.setToolTip(
            'Browse for the .csv file containing the parsed STDF data')
        self.txt_upload_button.clicked.connect(self.open_text)

        # Generates a summary of the loaded text
        self.generate_summary_button = QPushButton(
            qta.icon('mdi.google-analytics', color=ICON_ANALYZE, color_active=ICON_ANALYZE_ACTIVE),
            'Generate data analysis report')
        self.generate_summary_button.setToolTip(
            'Generate a .xlsx data analysis report for the uploaded parsed .csv')
        self.generate_summary_button.clicked.connect(self.generate_analysis_report)

        # Selects a test result for the desired
        self.select_test_menu = ComboCheckBox()  # ComboCheckBox() # QComboBox()
        self.select_test_menu.setToolTip(
            'Select the tests to produce the PDF results for')

        # Button to generate the test results for the desired tests from the selected menu
        self.generate_pdf_button = QPushButton(
            qta.icon('fa5s.file-pdf', color=ICON_PLOT, color_active=ICON_PLOT_ACTIVE),
            'Generate .pdf from selected tests')
        self.generate_pdf_button.setToolTip(
            'Generate a .pdf file with the selected tests from the parsed .txt')
        self.generate_pdf_button.clicked.connect(self.plot_list_of_tests)

        self.limit_toggle = QCheckBox('Plot against failure limits', self)
        self.limit_toggle.setChecked(True)
        self.limit_toggle.checkStateChanged.connect(self.toggler)
        self.limits_toggled = True

        self.group_toggle = QCheckBox('Plot tendency by file', self)
        self.group_toggle.setChecked(False)
        self.group_toggle.checkStateChanged.connect(self.group_by_file)
        self.group_toggled = False

        self.plot_tests_button = QPushButton(
            qta.icon('mdi.trending-up', color=ICON_PLOT, color_active=ICON_PLOT_ACTIVE),
            'Plot Selected Tests')
        self.plot_tests_button.setToolTip('Plot Selected Tests\' Trendency')
        self.plot_tests_button.clicked.connect(self.plot_list_of_tests_on_one_figure)

        # Generates a correlation report for all sites of the loaded data
        self.generate_correlation_button = QPushButton(
            qta.icon('mdi.file-compare', color=ICON_ANALYZE, color_active=ICON_ANALYZE_ACTIVE),
            'Generate correlation report of multiple stdf files')
        self.generate_correlation_button.setToolTip(
            'Generate a .xlsx correlation report of 2 stdf files for the uploaded parsed .csv')
        self.generate_correlation_button.clicked.connect(self.generate_correlation_report)

        # toggle for enable cherry pick of site data
        self.cherry_pick_toggle = QCheckBox('Enable Cherry-Pick', self)
        self.cherry_pick_toggle.setChecked(False)
        self.cherry_pick_toggle.checkStateChanged.connect(self.enable_cherry_pick_flag)
        self.cherry_pick_toggled = False
        # Input the selected site list, split by comma
        self.selected_site_line_edit = QLineEdit()
        self.selected_site_line_edit.setPlaceholderText("e.g. 0, 1 (one site per file)")
        self.selected_site_line_edit.setToolTip("Input the selected site list for each file, split by comma, one site per file")

        # toggle for enable analyse log with setting "Ignore Test Number"
        self.ignore_TNUM_toggle = QCheckBox('Ignore Test Number', self)
        self.ignore_TNUM_toggle.setChecked(False)
        self.ignore_TNUM_toggle.checkStateChanged.connect(self.enable_ignore_tnum_flag)
        self.ignore_TNUM_toggled = False

        # toggle for enable analyse log with setting "Ignore Test Number"
        self.ignore_chnum_toggle = QCheckBox('Ignore Channel Number', self)
        self.ignore_chnum_toggle.setChecked(False)
        self.ignore_chnum_toggle.checkStateChanged.connect(self.enable_ignore_chnum_flag)
        self.ignore_chnum_toggled = False

        # toggle for enable analyse log with setting "output converted csv as one file"
        self.output_one_file_toggle = QCheckBox('Output as one file', self)
        self.output_one_file_toggle.setChecked(True)
        self.output_one_file_toggle.checkStateChanged.connect(self.enable_output_one_file_flag)
        self.output_one_file_toggled = True

        # Generates a correlation report for site2site compare
        self.generate_correlation_button_s2s = QPushButton(
            qta.icon('mdi.sitemap', color=ICON_ANALYZE, color_active=ICON_ANALYZE_ACTIVE),
            'Generate correlation of Site2Site')
        self.generate_correlation_button_s2s.setToolTip(
            'Generate an Site2Site correlation report')
        self.generate_correlation_button_s2s.clicked.connect(self.generate_s2s_correlation_report)

        # Selects a test result for s2s correlation
        self.select_s2s_test_menu = ComboCheckBox()  # ComboCheckBox() # QComboBox()
        self.select_s2s_test_menu.setToolTip(
            'Select the tests to produce the heatmap results for site-to-site correlation')

        # Button to generate the s2s test results for the desired tests from the selected s2s menu
        self.generate_heatmap_button = QPushButton(
            qta.icon('mdi.chart-scatter-plot', color=ICON_PLOT, color_active=ICON_PLOT_ACTIVE),
            'Generate heatmap from selected Site2Site tests')
        self.generate_heatmap_button.setToolTip(
            'Generate a heatmap with the selected s2s tests from the parsed .csv')
        self.generate_heatmap_button.clicked.connect(
            lambda: self.make_s2s_correlation_heatmap(self.s2s_correlation_report_df))

        # Button to parse to atdf .xlsx
        self.stdf_upload_button_xlsx = QPushButton(
            qta.icon('fa5s.file-excel', color=ICON_CONVERT, color_active=ICON_CONVERT_ACTIVE),
            'Parse STD/STDF to .xlsx table')
        self.stdf_upload_button_xlsx.setToolTip(
            'Browse for a file ending in .std to create a parsed .xlsx file')
        self.stdf_upload_button_xlsx.clicked.connect(self.open_parsing_dialog_xlsx)

        # Selects STDF record to extract
        self.select_stdf_rec_menu = StyledComboBox()
        self.select_stdf_rec_menu.setToolTip('Select the single record to extract')
        self.select_stdf_rec_menu.addItems(['DTR', 'GDR', 'TSR', 'GDR_ZIP', 'MIR'])
        self.rec_name = 'DTR'
        self.select_stdf_rec_menu.currentTextChanged.connect(self.get_rec_name)  # 条目发生改变，发射信号，传递条目内容
        #self.select_stdf_rec_menu.textHighlighted.connect(self.get_rec_name)  # 在下拉列表中，鼠标移动到某个条目时发出信号，传递条目内容
        # Button to parse a single record type to atdf .csv
        self.stdf_upload_button_single_rec = QPushButton(
            qta.icon('mdi.selection-search', color=ICON_CONVERT, color_active=ICON_CONVERT_ACTIVE),
            'Parse STD/STDF to .csv table')
        self.stdf_upload_button_single_rec.setToolTip(
            'Browse for a file ending in .std to create a parsed .csv file')
        self.stdf_upload_button_single_rec.clicked.connect(self.open_parsing_single_rec)


        # Selects tests for extracting sub-CSV
        self.select_test_for_subcsv_menu = ComboCheckBox()
        self.select_test_for_subcsv_menu.setToolTip('Select the tests to produce the sub-CSV for analysis')

        # Extract a sub-CSV log
        self.extract_subcsv = QPushButton(
            qta.icon('fa5s.file-csv', color=ICON_CONVERT, color_active=ICON_CONVERT_ACTIVE),
            'Extract a sub-CSV log for chosen tests')
        self.extract_subcsv.setToolTip('Extract a sub-CSV log for chosen tests')
        self.extract_subcsv.clicked.connect(self.make_subcsv_for_chosen_tests)

        # Convert STR/PSR to ASCII log
        self.convert_SDTFV42007_to_ASCII = QPushButton(
            qta.icon('fa5s.file-csv', color=ICON_CONVERT, color_active=ICON_CONVERT_ACTIVE),
            'Convert Diagnosis STDFV4-2007.1 to ASCII log')
        self.convert_SDTFV42007_to_ASCII.setToolTip('Convert STR/PSR to Mentor like ASCII log')
        self.convert_SDTFV42007_to_ASCII.clicked.connect(self.open_parsing_diagnosis_ascii)

        # Transpose CSV log
        self.transpose_csv_btn = QPushButton(
            qta.icon('mdi6.table-column-width', color=ICON_CONVERT, color_active=ICON_CONVERT_ACTIVE),
            'Convert table rows to columns')
        self.transpose_csv_btn.setToolTip('Convert table rows to columns')
        self.transpose_csv_btn.clicked.connect(self.make_csv_transpose)

        self.progress_bar = QProgressBar()
        self.dataset_info_label = QLabel(
            'No CSV loaded — drop .stdf or .csv files anywhere')
        self.dataset_info_label.setObjectName('datasetInfoLabel')
        self.open_output_folder_button = QPushButton(
            qta.icon('fa5s.folder-open', color=ICON_TOOL, color_active=ICON_TOOL_ACTIVE),
            'Open Output Folder')
        self.open_output_folder_button.setToolTip(
            'Open the folder of the loaded CSV or the last generated output')
        self.open_output_folder_button.setEnabled(False)
        self.open_output_folder_button.clicked.connect(self._open_output_folder)

        for button in (
                self.stdf_upload_button, self.txt_upload_button,
                self.generate_summary_button, self.generate_pdf_button,
                self.plot_tests_button, self.generate_correlation_button,
                self.generate_correlation_button_s2s, self.generate_heatmap_button,
                self.stdf_upload_button_xlsx, self.stdf_upload_button_single_rec,
                self.extract_subcsv, self.convert_SDTFV42007_to_ASCII,
                self.transpose_csv_btn):
            button.setSizePolicy(
                QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self.file_path = None
        self.text_file_location = self.file_path
        self.setWindowTitle('STDF Reader ' + Version)

        self.selected_tests = []

        self.file_selected = False

        self.threaded_task = PdfWriterThread(file_path=self.file_path, all_data=self.df_csv,
                                             ptr_data=self.test_info_list, number_of_sites=self.number_of_sites,
                                             selected_tests=self.selected_tests, limits_toggled=self.limits_toggled,
                                             list_of_test_numbers=self.list_of_test_numbers, site_list=self.sdr_parse,
                                             group_by_file=self.group_toggled)

        self.threaded_task.notify_progress_bar.connect(self.on_progress)
        self.threaded_task.notify_status_text.connect(self.on_update_text)

        self.threaded_csv_parser = CsvParseThread(file_path=self.file_path)
        self.threaded_csv_parser.notify_status_text.connect(
            self.on_update_text)

        self.threaded_xlsx_parser = XlsxParseThread(file_path=self.file_path)
        self.threaded_xlsx_parser.notify_status_text.connect(self.on_update_text)

        self.threaded_single_rec_parser = SingleRecParseThread(self.file_path, self.rec_name)
        self.threaded_single_rec_parser.notify_status_text.connect(self.on_update_text)

        self.threaded_diagnosis_parser = DiagParseThread(file_path=self.file_path)
        self.threaded_diagnosis_parser.notify_status_text.connect(self.on_update_text)

        self.generate_pdf_button.setEnabled(False)
        self.select_test_menu.setEnabled(False)
        self.generate_summary_button.setEnabled(False)
        self.limit_toggle.setEnabled(False)
        self.group_toggle.setEnabled(False)
        self.plot_tests_button.setEnabled(False)

        self.generate_correlation_button.setEnabled(False)
        self.generate_correlation_button_s2s.setEnabled(False)
        self.select_s2s_test_menu.setEnabled(False)
        self.generate_heatmap_button.setEnabled(False)

        self.select_test_for_subcsv_menu.setEnabled(False)
        self.extract_subcsv.setEnabled(False)

        self.selected_site_line_edit.setEnabled(False)

        self.main_window()
        self._restore_preferences()

    # Tab for data analysis
    def tab_data_analysis(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(6)
        layout.addWidget(self.generate_summary_button)
        layout.addWidget(self.select_test_menu)
        button_row = QHBoxLayout()
        button_row.setSpacing(8)
        button_row.addWidget(self.generate_pdf_button, 1)
        button_row.addWidget(self.plot_tests_button, 1)
        layout.addLayout(button_row)
        toggle_row = QHBoxLayout()
        toggle_row.setSpacing(16)
        toggle_row.addWidget(self.limit_toggle)
        toggle_row.addWidget(self.group_toggle)
        toggle_row.addStretch(1)
        layout.addLayout(toggle_row)
        layout.addStretch(1)
        self.data_analysis_tab.setLayout(layout)

    # Tab for data correlation
    def tab_data_correlation(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(6)
        button_row = QHBoxLayout()
        button_row.setSpacing(8)
        button_row.addWidget(self.generate_correlation_button, 1)
        button_row.addWidget(self.generate_correlation_button_s2s, 1)
        layout.addLayout(button_row)
        layout.addWidget(self.select_s2s_test_menu)
        heatmap_row = QHBoxLayout()
        heatmap_row.addWidget(self.generate_heatmap_button, 1)
        layout.addLayout(heatmap_row)
        layout.addStretch(1)
        self.correlation_tab.setLayout(layout)

    # Tab for ATDF / export & extract
    def tab_atdf(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(6)
        export_row = QHBoxLayout()
        export_row.setSpacing(8)
        export_row.addWidget(self.stdf_upload_button_xlsx, 1)
        export_row.addWidget(self.convert_SDTFV42007_to_ASCII, 1)
        layout.addLayout(export_row)
        record_row = QHBoxLayout()
        record_row.setSpacing(8)
        record_row.addWidget(self.select_stdf_rec_menu)
        record_row.addWidget(self.stdf_upload_button_single_rec, 1)
        layout.addLayout(record_row)
        layout.addStretch(1)
        self.to_atdf_tab.setLayout(layout)

    # Tab for tools
    def tab_tools(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(6)
        layout.addWidget(self.select_test_for_subcsv_menu)
        tools_row = QHBoxLayout()
        tools_row.setSpacing(8)
        tools_row.addWidget(self.extract_subcsv, 1)
        tools_row.addWidget(self.transpose_csv_btn, 1)
        layout.addLayout(tools_row)
        layout.addStretch(1)
        self.tools_tab.setLayout(layout)

    # Main interface method
    def main_window(self):
        self.setMinimumSize(820, 420)
        self.resize(896, 476)
        self.setWindowTitle('STDF Reader ' + Version)

        self.title_bar = TitleBar()
        title_layout = QHBoxLayout(self.title_bar)
        title_layout.setContentsMargins(10, 0, 6, 0)
        title_layout.setSpacing(8)
        title_layout.addWidget(self.window_title_img)
        title_layout.addWidget(self.window_title)
        title_layout.addStretch(1)
        title_layout.addWidget(self.button_mini)
        title_layout.addWidget(self.button_about)
        title_layout.addWidget(self.button_close)

        steps_layout = QHBoxLayout()
        steps_layout.setSpacing(10)

        step_1_layout = QVBoxLayout()
        step_1_layout.setContentsMargins(4, 6, 4, 4)
        step_1_layout.setSpacing(4)
        step_1_checks = QHBoxLayout()
        step_1_checks.setSpacing(12)
        step_1_checks.addWidget(self.ignore_TNUM_toggle)
        step_1_checks.addWidget(self.ignore_chnum_toggle)
        step_1_checks.addStretch(1)
        step_1_layout.addLayout(step_1_checks)
        step_1_layout.addWidget(self.output_one_file_toggle)
        step_1_layout.addWidget(self.stdf_upload_button)
        self.step_1.setLayout(step_1_layout)
        self.step_1.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        step_2_layout = QVBoxLayout()
        step_2_layout.setContentsMargins(4, 6, 4, 4)
        step_2_layout.setSpacing(4)
        cherry_row = QHBoxLayout()
        cherry_row.setSpacing(8)
        cherry_row.addWidget(self.cherry_pick_toggle)
        cherry_row.addWidget(self.selected_site_line_edit, 1)
        step_2_layout.addLayout(cherry_row)
        step_2_layout.addWidget(self.txt_upload_button)
        step_2_layout.addStretch(1)
        self.step_2.setLayout(step_2_layout)
        self.step_2.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        steps_layout.addWidget(self.step_1, 1)
        steps_layout.addWidget(self.step_2, 1)

        self.tabs = QTabWidget(self)
        self.data_analysis_tab = QWidget()
        self.correlation_tab = QWidget()
        self.to_atdf_tab = QWidget()
        self.tools_tab = QWidget()
        self.tab_data_analysis()
        self.tab_data_correlation()
        self.tab_atdf()
        self.tab_tools()
        self.tabs.addTab(self.data_analysis_tab, 'Data Analysis')
        self.tabs.addTab(self.correlation_tab, 'Data Correlation')
        self.tabs.addTab(self.to_atdf_tab, 'Export / Extract')
        self.tabs.addTab(self.tools_tab, 'Tools')
        self.tabs.setTabToolTip(
            2, 'Export STDF to XLSX / ASCII or extract a single record type')
        self.tabs.setTabToolTip(
            3, 'Extract a sub-CSV or transpose a CSV table')

        info_layout = QHBoxLayout()
        info_layout.setContentsMargins(2, 0, 2, 0)
        info_layout.setSpacing(8)
        self.dataset_info_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        info_layout.addWidget(self.dataset_info_label, 1)
        info_layout.addWidget(self.open_output_folder_button)

        status_layout = QHBoxLayout()
        status_layout.setContentsMargins(2, 0, 2, 2)
        status_layout.setSpacing(10)
        self.status_text.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        status_layout.addWidget(self.status_text, 1)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setMinimum(0)
        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat('%p%')
        self.progress_bar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.progress_bar.setFixedWidth(180)
        self.progress_bar.setFixedHeight(18)
        status_layout.addWidget(
            self.progress_bar, 0, Qt.AlignmentFlag.AlignVCenter)
        self.size_grip = QSizeGrip(self)
        self.size_grip.setFixedSize(16, 16)
        status_layout.addWidget(
            self.size_grip, 0, Qt.AlignmentFlag.AlignBottom)

        central = _ShadowContainer(self)
        self.window_frame = QFrame(central)
        self.window_frame.setObjectName('windowFrame')
        self.window_frame.setProperty('windowActive', True)
        self.window_frame.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground, True)
        central.set_frame(self.window_frame)

        outer_layout = QVBoxLayout(central)
        outer_layout.setContentsMargins(*_ShadowContainer.SHADOW_MARGINS)
        outer_layout.setSpacing(0)
        outer_layout.addWidget(self.window_frame)

        frame_layout = QVBoxLayout(self.window_frame)
        frame_layout.setContentsMargins(1, 1, 1, 1)
        frame_layout.setSpacing(0)
        frame_layout.addWidget(self.title_bar)

        body = QWidget(self.window_frame)
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(10, 6, 10, 8)
        body_layout.setSpacing(6)
        body_layout.addLayout(steps_layout)
        body_layout.addWidget(self.tabs, 1)
        body_layout.addLayout(info_layout)
        body_layout.addLayout(status_layout)
        frame_layout.addWidget(body, 1)

        self.setCentralWidget(central)

        self.button_close.setStyleSheet(
            '''QPushButton{background:#F76677;border-radius:5px;border:none;padding:0;}QPushButton:hover{background:red;}''')
        self.button_about.setStyleSheet(
            '''QPushButton{background:#F7D674;border-radius:5px;border:none;padding:0;}QPushButton:hover{background:yellow;}''')
        self.button_mini.setStyleSheet(
            '''QPushButton{background:#6DDF6D;border-radius:5px;border:none;padding:0;}QPushButton:hover{background:green;}''')

        self.setStyleSheet(APP_QSS)
        self.setWindowFlags(
            self.windowFlags()
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint)  # 隐藏边框并禁用 macOS 重复外框阴影
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.center()

        # Window settings
        self.show()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange:
            self._update_window_active_style()

    def _update_window_active_style(self):
        active = self.isActiveWindow()
        if hasattr(self, 'window_frame'):
            self.window_frame.setProperty('windowActive', active)
            style = self.window_frame.style()
            style.unpolish(self.window_frame)
            style.polish(self.window_frame)
            self.window_frame.update()
        central = self.centralWidget()
        if isinstance(central, _ShadowContainer):
            central.set_active(active)

    def aboutecho(self):
        QMessageBox.information(
            self, 'About', 'Author：Chao Zhou \n version ' + Version + ' \n 感谢您的使用！ \n zhouchao486@gmail.com ',
            QMessageBox.StandardButton.Ok)

    # Centers the window
    def center(self):
        window = self.frameGeometry()
        screen = self.screen() or QApplication.primaryScreen()
        if screen is not None:
            center_point = screen.availableGeometry().center()
            window.moveCenter(center_point)
            self.move(window.topLeft())

    # Opens and reads a file to parse the data to an csv
    def open_parsing_dialog_csv(self):
        # I can not figure out the process when parsing STDF, so...
        self.progress_bar.setMinimum(0)
        self.progress_bar.setValue(0)

        # Move QFileDialog out of QThread, in case of error under win 7
        self.status_text.setText('Parsing to .csv file, please wait...')
        filterboi = 'STDF (*.stdf *.std);;GZ (*.stdf.gz *.std.gz)'
        # the native file-dialog automatically sorts the selected files (which may not be the case on all platforms).
        # However, Qt's built-in file-dialog doesn't have this behaviour
        filepath = QFileDialog.getOpenFileNames(
            caption='Open STDF or GZ File', filter=filterboi,
            dir=self._last_dir, options=QFileDialog.Option.DontUseNativeDialog)

        paths = filepath[0]
        if not paths:
            self.status_text.setText('Please select a file')
            return

        self.status_text.update()
        self._parse_stdf_to_csv(paths)

    # Opens and reads a file to parse the data to an xlsx
    def open_parsing_dialog_xlsx(self):
        self.progress_bar.setMinimum(0)
        self.progress_bar.setValue(0)

        self.status_text.setText('Parsing to .xlsx file, please wait...')
        filterboi = 'STDF (*.stdf *.std)'
        filepath = QFileDialog.getOpenFileName(
            caption='Open STDF File', filter=filterboi, dir=self._last_dir)

        path = filepath[0]
        if not path:
            self.status_text.setText('Please select a file')
            return

        self.status_text.update()
        self._remember_last_dir(path)
        self.progress_bar.setMaximum(0)
        thread = XlsxParseThread(path)
        self.threaded_xlsx_parser = thread
        thread.notify_status_text.connect(self.on_update_text)

        def _done(_message):
            if thread.output_path:
                self._remember_output(thread.output_path)

        self._start_task(
            thread, [self.stdf_upload_button_xlsx], on_done=_done)

    def open_parsing_single_rec(self):
        self.progress_bar.setMinimum(0)
        self.progress_bar.setValue(0)

        self.status_text.setText('Parsing to .csv file, please wait...')
        filterboi = 'STDF (*.stdf *.std)'
        filepath = QFileDialog.getOpenFileName(
            caption='Open STDF File', filter=filterboi, dir=self._last_dir)
        rec_name = self.rec_name

        path = filepath[0]
        if not path:
            self.status_text.setText('Please select a file')
            return

        self.status_text.update()
        self._remember_last_dir(path)
        self.progress_bar.setMaximum(0)
        thread = SingleRecParseThread(path, rec_name)
        self.threaded_single_rec_parser = thread
        thread.notify_status_text.connect(self.on_update_text)

        def _done(_message):
            if thread.output_path:
                self._remember_output(thread.output_path)

        self._start_task(
            thread, [self.stdf_upload_button_single_rec], on_done=_done)

    # Convert STDF V4 2007.1 to Mentor like log
    def open_parsing_diagnosis_ascii(self):
        self.progress_bar.setMinimum(0)
        self.progress_bar.setValue(0)
        self.status_text.setText('Parsing Diagnosis file to .csv, please wait...')
        filterboi = 'STDF (*.stdf *.std);;GZ (*.stdf.gz *.std.gz)'
        filepath = QFileDialog.getOpenFileName(
            caption='Open STDF or GZ File', filter=filterboi, dir=self._last_dir)

        path = filepath[0]
        if not path:
            self.status_text.setText('Please select a file')
            return

        self.status_text.update()
        self._remember_last_dir(path)
        self.progress_bar.setMaximum(0)
        thread = DiagParseThread(path)
        self.threaded_diagnosis_parser = thread
        thread.notify_status_text.connect(self.on_update_text)

        def _done(_message):
            if thread.output_path:
                self._remember_output(thread.output_path)

        self._start_task(
            thread, [self.convert_SDTFV42007_to_ASCII], on_done=_done)

    def _start_task(self, thread, disable_widgets, show_complete_popup=True, on_done=None):
        """Start a worker thread with uniform progress, error, and cleanup handling."""
        if disable_widgets is None:
            disable_widgets = []
        elif not isinstance(disable_widgets, (list, tuple, set)):
            disable_widgets = [disable_widgets]
        for widget in disable_widgets:
            widget.setEnabled(False)
        self._active_threads.append(thread)

        def _on_done(message):
            self.progress_bar.setMaximum(100)
            self.progress_bar.setValue(100)
            if message:
                self.status_text.setText(message)
            if on_done is not None:
                on_done(message)
            if show_complete_popup and message:
                QMessageBox.information(
                    self, 'Go ahead, bro', 'Parse Complete !',
                    QMessageBox.StandardButton.Ok)

        def _on_error(message):
            self.progress_bar.setMaximum(100)
            self.progress_bar.setValue(0)
            self.status_text.setText('Failed: ' + str(message))
            QMessageBox.critical(self, 'Error', str(message))

        def _on_finished():
            for widget in disable_widgets:
                widget.setEnabled(True)
            if thread in self._active_threads:
                self._active_threads.remove(thread)
            thread.deleteLater()

        thread.notify_done.connect(_on_done)
        thread.notify_error.connect(_on_error)
        thread.finished.connect(_on_finished)
        thread.start()

    def _running_threads(self):
        running = []
        for thread in list(getattr(self, '_active_threads', [])):
            is_running = getattr(thread, 'isRunning', None)
            if is_running is None or is_running():
                running.append(thread)
        return running

    def _retry_close_once(self):
        if self._running_threads():
            return
        if getattr(self, '_close_pending', False):
            self._close_pending = False
            self._quit_after_close = True
            self.close()

    def closeEvent(self, event):
        running = self._running_threads()
        if running:
            was_pending = getattr(self, '_close_pending', False)
            self._close_pending = True
            for thread in running:
                thread.requestInterruption()
                if not was_pending:
                    thread.finished.connect(self._retry_close_once)
            self.status_text.setText(
                'Waiting for background tasks to finish...')
            self.hide()
            event.ignore()
            if not self._running_threads():
                QTimer.singleShot(0, self._retry_close_once)
            return
        self._close_pending = False
        self._save_preferences()
        for dialog in list(getattr(self, '_plot_dialogs', [])):
            dialog.close()
        super().closeEvent(event)
        if event.isAccepted() and getattr(self, '_quit_after_close', False):
            self._quit_after_close = False
            application = QApplication.instance()
            if application is not None:
                application.quit()

    def _settings_bool(self, key, default):
        value = self._settings.value(key, default)
        if isinstance(value, str):
            return value.strip().lower() in ('1', 'true', 'yes', 'on')
        return bool(value)

    def _restore_preferences(self):
        if self._settings is None:
            return
        geometry = self._settings.value('window/geometry')
        if geometry is not None:
            self.restoreGeometry(geometry)
            self._ensure_on_screen()
        last_dir = self._settings.value('paths/last_dir', '')
        self._last_dir = str(last_dir) if last_dir else ''
        self.limit_toggle.setChecked(
            self._settings_bool('toggles/limit', True))
        self.group_toggle.setChecked(
            self._settings_bool('toggles/group', False))
        self.ignore_TNUM_toggle.setChecked(
            self._settings_bool('toggles/ignore_tnum', False))
        self.ignore_chnum_toggle.setChecked(
            self._settings_bool('toggles/ignore_chnum', False))
        self.output_one_file_toggle.setChecked(
            self._settings_bool('toggles/output_one_file', True))
        self.cherry_pick_toggle.setChecked(
            self._settings_bool('toggles/cherry_pick', False))

    def _save_preferences(self):
        if self._settings is None:
            return
        self._settings.setValue('window/geometry', self.saveGeometry())
        self._settings.setValue('paths/last_dir', self._last_dir)
        self._settings.setValue('toggles/limit', self.limit_toggle.isChecked())
        self._settings.setValue('toggles/group', self.group_toggle.isChecked())
        self._settings.setValue(
            'toggles/ignore_tnum', self.ignore_TNUM_toggle.isChecked())
        self._settings.setValue(
            'toggles/ignore_chnum', self.ignore_chnum_toggle.isChecked())
        self._settings.setValue(
            'toggles/output_one_file', self.output_one_file_toggle.isChecked())
        self._settings.setValue(
            'toggles/cherry_pick', self.cherry_pick_toggle.isChecked())
        self._settings.sync()

    def _ensure_on_screen(self):
        screens = QApplication.screens()
        if not screens:
            return
        frame = self.frameGeometry()
        target = None
        for screen in screens:
            available = screen.availableGeometry()
            if available.intersects(frame):
                target = available
                break
        if target is None:
            target = (QApplication.primaryScreen() or screens[0]).availableGeometry()

        max_width = max(target.width(), self.minimumWidth())
        max_height = max(target.height(), self.minimumHeight())
        new_width = min(self.width(), max_width)
        new_height = min(self.height(), max_height)
        if new_width != self.width() or new_height != self.height():
            self.resize(new_width, new_height)

        frame = self.frameGeometry()
        max_x = max(target.left(), target.right() - frame.width() + 1)
        max_y = max(target.top(), target.bottom() - frame.height() + 1)
        new_x = min(max(frame.left(), target.left()), max_x)
        new_y = min(max(frame.top(), target.top()), max_y)
        if new_x != frame.left() or new_y != frame.top():
            self.move(new_x, new_y)

    def _remember_last_dir(self, paths):
        if isinstance(paths, str):
            paths = [paths]
        for path in paths or []:
            if path:
                self._last_dir = os.path.dirname(os.path.abspath(path))
                return

    def _show_plot_dialog(self, plots):
        dialog = PlotDialog(plots, self)
        self._plot_dialogs.append(dialog)

        def _remove_dialog(_result=None, d=dialog):
            if d in self._plot_dialogs:
                self._plot_dialogs.remove(d)

        dialog.finished.connect(_remove_dialog)
        dialog.show()
        return dialog

    # Checks if the toggle by limits mark is checked or not
    def toggler(self, state):

        if state == Qt.CheckState.Checked:
            self.limits_toggled = True
        else:
            self.limits_toggled = False

    # Checks if the plot rhe tendency group by file or not
    def group_by_file(self, state):

        if state == Qt.CheckState.Checked:
            self.group_toggled = True
        else:
            self.group_toggled = False

    def enable_cherry_pick_flag(self, state):

        if state == Qt.CheckState.Checked:
            self.cherry_pick_toggled = True
            self.selected_site_line_edit.setEnabled(True)
        else:
            self.cherry_pick_toggled = False
            self.selected_site_line_edit.setEnabled(False)

    def enable_ignore_tnum_flag(self, state):

        if state == Qt.CheckState.Checked:
            self.ignore_TNUM_toggled = True
        else:
            self.ignore_TNUM_toggled = False

    def enable_ignore_chnum_flag(self, state):

        if state == Qt.CheckState.Checked:
            self.ignore_chnum_toggled = True
        else:
            self.ignore_chnum_toggled = False

    def enable_output_one_file_flag(self, state):

        if state == Qt.CheckState.Checked:
            self.output_one_file_toggled = True
        else:
            self.output_one_file_toggled = False

    def _to_stdf_data(self):
        """Create a StdfData object from current GUI state for use with analysis module."""
        data = stdf_analysis.StdfData()
        data.df_csv = self.df_csv
        data.test_info_list = self.test_info_list
        data.list_of_test_numbers = self.list_of_test_numbers
        data.list_of_test_numbers_string = self.list_of_test_numbers_string
        data.tnumber_list = self.tnumber_list
        data.tname_list = self.tname_list
        data.sdr_parse = self.sdr_parse
        data.number_of_sites = self.number_of_sites
        data.file_path = self.file_path
        return data

    def process_csv_file(self):
        cherry_pick_sites = None
        if self.cherry_pick_toggled:
            text = self.selected_site_line_edit.text().strip()
            if text:
                raw_sites = text.replace('-', ' ').replace(';', ' ').replace(',', ' ').split()
                if len(self.file_paths) != len(raw_sites):
                    QMessageBox.information(
                        self, 'Error', "File count mismatch with input site list!",
                        QMessageBox.StandardButton.Ok)
                    return False
                try:
                    cherry_pick_sites = [int(s) for s in raw_sites]
                except ValueError:
                    QMessageBox.information(
                        self, 'Warning', "Invalid site number in site list: " + text,
                        QMessageBox.StandardButton.Ok)
                    return False
        try:
            data = stdf_analysis.load_csv_data(self.file_paths, cherry_pick_sites)
        except Exception as e:
            logging.exception("Failed to load CSV data")
            QMessageBox.information(self, 'Warning', str(e), QMessageBox.StandardButton.Ok)
            return False
        self.df_csv = data.df_csv
        self.test_info_list = data.test_info_list
        self.list_of_test_numbers_string = data.list_of_test_numbers_string
        self.list_of_test_numbers = data.list_of_test_numbers
        self.tnumber_list = data.tnumber_list
        self.tname_list = data.tname_list
        self.sdr_parse = data.sdr_parse
        self.number_of_sites = data.number_of_sites
        if self.df_csv is None or self.df_csv.empty:
            QMessageBox.information(
                self, 'Warning', "No data found in the loaded CSV file!",
                QMessageBox.StandardButton.Ok)
            return False
        return True

    def _update_dataset_info(self):
        if not self.file_selected or self.df_csv is None or self.df_csv.empty:
            self.dataset_info_label.setText(
                'No CSV loaded — drop .stdf or .csv files anywhere')
            return
        n_files = len(self.file_paths)
        if n_files > 1:
            loaded_desc = f"{os.path.basename(self.file_paths[0])} (+{n_files - 1} more)"
        else:
            loaded_desc = os.path.basename(self.file_path or '')
        n_parts = len(self.df_csv)
        n_sites = len(self.sdr_parse) if self.sdr_parse is not None else 0
        n_tests = len(self.list_of_test_numbers_string)
        self.dataset_info_label.setText(
            f"Loaded: {loaded_desc}  |  {n_parts} parts · {n_sites} sites · {n_tests} tests")

    def _remember_output(self, output_path):
        if not output_path:
            return
        self.last_output_path = output_path
        self.open_output_folder_button.setEnabled(True)

    def _open_output_folder(self):
        if self.last_output_path:
            base = self.last_output_path
        elif self.file_path:
            base = self.file_path
        else:
            base = os.getcwd()
        folder = os.path.dirname(base) or os.getcwd()
        QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

    def _parse_stdf_to_csv(self, paths):
        paths = [p for p in paths if p]
        if not paths:
            self.status_text.setText('Please select a file')
            return
        self._remember_last_dir(paths)
        self.progress_bar.setMinimum(0)
        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(0)
        self.status_text.setText('Parsing to .csv file, please wait...')
        thread = CsvParseThread(
            paths, self.ignore_TNUM_toggled, self.output_one_file_toggled,
            self.ignore_chnum_toggled)
        self.threaded_csv_parser = thread
        thread.notify_progress_bar.connect(self.on_progress)
        thread.notify_status_text.connect(self.on_update_text)

        def _done(_message):
            if thread.output_path:
                self._remember_output(thread.output_path)

        self._start_task(thread, [self.stdf_upload_button], on_done=_done)

    def _handle_dropped_paths(self, paths):
        paths = [p for p in paths if p]
        if not paths:
            self.status_text.setText('No files dropped')
            return
        stdf_extensions = ('.stdf', '.std', '.stdf.gz', '.std.gz')
        lowered = [p.lower() for p in paths]
        if all(p.endswith(stdf_extensions) for p in lowered):
            self._parse_stdf_to_csv(paths)
        elif all(p.endswith('.csv') for p in lowered):
            self._load_csv_files(paths)
        else:
            self.status_text.setText(
                'Unsupported file type. Drop .stdf, .std, .stdf.gz, .std.gz, or .csv files.')

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        mime = event.mimeData()
        if not mime.hasUrls():
            event.ignore()
            return
        paths = [url.toLocalFile() for url in mime.urls() if url.isLocalFile()]
        event.acceptProposedAction()
        self._handle_dropped_paths(paths)

    # Opens and reads a file to parse the data. Much of this is what was done in main() from the text version
    def open_text(self):
        # Only accepts text files
        filterboi = 'CSV Table (*.csv)'
        # filepath = QFileDialog.getOpenFileName(
        #     caption='Open .csv File', filter=filterboi)
        filepath = QFileDialog.getOpenFileNames(
            caption='Open .csv File', filter=filterboi, dir=self._last_dir,
            options=QFileDialog.Option.DontUseNativeDialog)

        paths = filepath[0]
        if not paths:
            self.status_text.setText('Please select a file')
            return
        self._load_csv_files(paths)

    def _load_csv_files(self, paths):
        paths = [p for p in paths if p]
        if not paths:
            self.status_text.setText('Please select a file')
            return False
        self._remember_last_dir(paths)
        self.file_paths = list(paths)
        self.file_path = paths[0]
        self.txt_upload_button.setEnabled(False)

        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(0)
        # initial key data variables
        self.df_csv = pd.DataFrame()
        self.list_of_test_numbers = []
        self.list_of_duplicate_test_numbers = []
        startt = time.time()
        loaded = True
        unsupported = False
        lower_path = self.file_path.lower()

        if lower_path.endswith(".csv"):
            loaded = self.process_csv_file()
        else:
            loaded = False
            unsupported = True

        endt = time.time()
        print('读取时间：', endt - startt)
        logging.info('Debug message: ' + '读取时间：' + str(endt - startt))
        # sdr_parse = self.sdr_data[0].split("|")

        if not loaded:
            self.file_selected = False
            self.df_csv = pd.DataFrame()
            self.test_info_list = []
            self.list_of_test_numbers = []
            self.list_of_test_numbers_string = []
            self.tnumber_list = []
            self.tname_list = []
            self.sdr_parse = []
            self.number_of_sites = None
            self.selected_tests = []
            self.s2s_correlation_report_df = pd.DataFrame()
            self.txt_upload_button.setEnabled(True)
            self.progress_bar.setMaximum(100)
            self.progress_bar.setValue(0)
            for widget in (
                    self.generate_pdf_button, self.select_test_menu,
                    self.generate_summary_button, self.limit_toggle,
                    self.group_toggle, self.plot_tests_button,
                    self.generate_correlation_button,
                    self.generate_correlation_button_s2s,
                    self.select_s2s_test_menu, self.generate_heatmap_button,
                    self.select_test_for_subcsv_menu, self.extract_subcsv):
                widget.setEnabled(False)
            self.selected_site_line_edit.setEnabled(self.cherry_pick_toggled)
            self.last_output_path = None
            self.open_output_folder_button.setEnabled(False)
            self._update_dataset_info()
            if unsupported:
                self.status_text.setText(
                    'Unsupported file type. Drop .stdf, .std, .stdf.gz, '
                    '.std.gz, or .csv files.')
            else:
                self.status_text.setText('Failed to load CSV file')
            return False

        self.progress_bar.setValue(35)

        self.file_selected = True

        self.select_test_menu.loadItems(self.list_of_test_numbers_string)
        self.select_s2s_test_menu.loadItems(self.list_of_test_numbers_string)
        self.select_test_for_subcsv_menu.loadItems(self.list_of_test_numbers_string)

        self.selected_tests = []

        # log parsed document, if duplicate test number exist, show warning !
        if len(self.list_of_duplicate_test_numbers) > 0:
            self.status_text.setText(
                'Parsed .csv uploaded! But Duplicate Test Number Found! Please Check \'duplicate_test_number.csv\'')
        else:
            self.status_text.setText('Parsed .csv uploaded!')

        self.progress_bar.setValue(100)
        self.txt_upload_button.setEnabled(True)
        self.generate_pdf_button.setEnabled(True)
        self.select_test_menu.setEnabled(True)
        self.generate_summary_button.setEnabled(True)
        self.limit_toggle.setEnabled(True)
        self.group_toggle.setEnabled(True)
        self.plot_tests_button.setEnabled(True)

        self.generate_correlation_button.setEnabled(True)
        self.generate_correlation_button_s2s.setEnabled(True)
        self.select_s2s_test_menu.setEnabled(False)
        self.generate_heatmap_button.setEnabled(False)

        self.select_test_for_subcsv_menu.setEnabled(True)
        self.extract_subcsv.setEnabled(True)
        self.selected_site_line_edit.setEnabled(self.cherry_pick_toggled)
        self.open_output_folder_button.setEnabled(True)
        self._update_dataset_info()
        return True

    # Create a xlsx report including Data Statistics, Duplicate Test Number and Wafer Map
    def generate_analysis_report(self):
        nowTime = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
        analysis_report_name = str(
            _output_stem(self.file_path) + "_analysis_report_" + nowTime + ".xlsx")
        self.status_text.setText(
            str(os.path.basename(analysis_report_name) + " is generating..."))
        self.progress_bar.setMinimum(0)
        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(0)
        data = self._to_stdf_data()

        def _work(progress_cb):
            try:
                stdf_analysis.generate_analysis_report(
                    data, analysis_report_name, progress_cb)
            except xlsxwriter.exceptions.FileCreateError:
                raise RuntimeError(
                    "Please close " + os.path.basename(analysis_report_name))

        task = FuncThread(_work)
        task.notify_progress_bar.connect(self.on_progress)

        def _done(_message):
            self.status_text.setText(
                str(os.path.basename(analysis_report_name) + " written successfully!"))
            self._remember_output(analysis_report_name)

        self._start_task(
            task, [self.generate_summary_button],
            show_complete_popup=False, on_done=_done)
        return
    def generate_correlation_report(self):
        nowTime = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
        correlation_report_name = str(
            _output_stem(self.file_path) + "_correlation_report_" + nowTime + ".xlsx")
        self.status_text.setText(
            str(os.path.basename(correlation_report_name) + " is generating..."))
        self.progress_bar.setMinimum(0)
        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(0)
        data = self._to_stdf_data()

        def _work(progress_cb):
            try:
                stdf_analysis.generate_correlation_report(
                    data, correlation_report_name, progress_cb)
            except xlsxwriter.exceptions.FileCreateError:
                raise RuntimeError(
                    "Please close " + os.path.basename(correlation_report_name))
            except (IndexError, ValueError):
                raise RuntimeError(
                    "Can not find 2 or more set data in csv file, please check your input!")

        task = FuncThread(_work)
        task.notify_progress_bar.connect(self.on_progress)

        def _done(_message):
            self.status_text.setText(
                str(os.path.basename(correlation_report_name) + " written successfully!"))
            self._remember_output(correlation_report_name)

        self._start_task(
            task, [self.generate_correlation_button],
            show_complete_popup=False, on_done=_done)
        return

    def generate_s2s_correlation_report(self):
        nowTime = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
        s2s_correlation_report_name = str(
            _output_stem(self.file_path) + "_s2s_correlation_table" + nowTime + ".xlsx")
        self.status_text.setText(
            str(os.path.basename(s2s_correlation_report_name) + " is generating..."))
        self.progress_bar.setMinimum(0)
        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(0)
        data = self._to_stdf_data()

        def _work(progress_cb):
            try:
                return stdf_analysis.generate_s2s_correlation_report(
                    data, s2s_correlation_report_name, progress_cb)
            except xlsxwriter.exceptions.FileCreateError:
                raise RuntimeError(
                    "Please close " + os.path.basename(s2s_correlation_report_name))

        task = FuncThread(_work)
        task.notify_progress_bar.connect(self.on_progress)

        def _done(_message):
            self.s2s_correlation_report_df = (
                task.result if task.result is not None else pd.DataFrame())
            if not self.s2s_correlation_report_df.empty:
                self.status_text.setText(
                    str(os.path.basename(s2s_correlation_report_name) + " written successfully!"))
                self.select_s2s_test_menu.setEnabled(True)
                self.generate_heatmap_button.setEnabled(True)
                self._remember_output(s2s_correlation_report_name)
            else:
                self.status_text.setText('Only 1 Site Data Found in .csv file !!!')
                self.progress_bar.setValue(0)

        self._start_task(
            task, [self.generate_correlation_button_s2s],
            show_complete_popup=False, on_done=_done)
        return

    def make_s2s_correlation_heatmap(self, correlation_df):
        self.selected_s2s_tests = self.select_s2s_test_menu.Selectlist()
        if len(self.selected_s2s_tests) < 2:
            self.status_text.setText(
                'Please select at least 2 tests for Site2Site correlation!')
            self.select_s2s_test_menu.setEnabled(True)
            self.generate_heatmap_button.setEnabled(True)
            return

        self.select_s2s_test_menu.setEnabled(False)
        self.generate_heatmap_button.setEnabled(False)
        try:
            s2s_test_list = [x.split(' - ', 1)[1] for x in self.selected_s2s_tests]
            df = correlation_df.iloc[:, 2:-2]
            df = df.loc[s2s_test_list]
            corr_data = df.corr()

            # Plot the heatmap of corr
            fig_corr = Figure(figsize=(8, 6))
            ax = fig_corr.add_subplot(111)
            ax.set_yticks(range(len(corr_data.columns)))
            ax.set_yticklabels(corr_data.columns)
            ax.set_xticks(range(len(corr_data.columns)))
            ax.set_xticklabels(corr_data.columns, rotation='vertical')

            im = ax.imshow(corr_data, cmap='RdYlGn')
            fig_corr.colorbar(im, ax=ax)
            # annotate heatmap
            valfmt = matplotlib.ticker.StrMethodFormatter("{x:.2f}")
            for i in range(corr_data.shape[0]):
                for j in range(corr_data.shape[1]):
                    ax.text(j, i, valfmt(corr_data.iloc[i, j]),
                            va='center', ha='center')
            ax.set_title('Correlogram of Each Site')

            # Plot the trending of each site
            fig_trend = Figure(figsize=(8, 6))
            ax_3d = fig_trend.add_subplot(111, projection='3d')
            ax_3d.set_xlabel("Test Index")
            ax_3d.set_xticks(range(len(df.index.to_list())))
            ax_3d.set_ylabel("Site")
            ax_3d.set_yticks(range(len(df.columns)))
            ax_3d.set_yticklabels(df.columns)
            ax_3d.set_zlabel("Data Value")
            site_num = np.linspace(0, len(df.columns) - 1, len(df.columns))
            row, col = df.shape
            test_index = np.linspace(0, row - 1, row)
            X, Z = np.meshgrid(test_index, site_num)
            for i in range(col):
                Y = df.iloc[:, i].to_list()
                ax_3d.plot(xs=X[i], ys=Y, zs=Z[i], zdir='y', label="test")
            tmpList = [str(i) + ":" + v for i, v in enumerate(df.index.to_list())]
            textstr = '\n'.join(tmpList)
            props = dict(boxstyle='round', facecolor='wheat', alpha=0.5)
            ax_3d.text2D(0.05, 0.95, textstr, transform=ax_3d.transAxes, fontsize=10,
                         verticalalignment='top', bbox=props)
            ax_3d.set_title('Trending of Each Site')
            # Adjust the 3D axes scale
            ax_3d.get_proj = lambda: np.dot(
                Axes3D.get_proj(ax_3d), np.diag([1.2, 1, 1, 1]))

            self._show_plot_dialog([
                ('2D Correlogram', fig_corr),
                ('3D Site Trending', fig_trend),
            ])
        except Exception as exc:
            logging.exception("Site-to-site heatmap generation failed")
            message = 'Failed to generate Site2Site heatmap: ' + str(exc)
            self.status_text.setText(message)
            QMessageBox.warning(
                self, 'Warning', message, QMessageBox.StandardButton.Ok)
        finally:
            self.select_s2s_test_menu.setEnabled(True)
            self.generate_heatmap_button.setEnabled(True)

    def make_subcsv_for_chosen_tests(self):
        sub_csv_name = str(_output_stem(self.file_path) + "_extract_tests.csv")
        self.selected_subcsv_tests = self.select_test_for_subcsv_menu.Selectlist()
        if len(self.selected_subcsv_tests) >= 1:
            data = self._to_stdf_data()
            try:
                stdf_analysis.extract_sub_csv(data, self.selected_subcsv_tests, sub_csv_name)
                self.status_text.setText(
                    str(os.path.basename(sub_csv_name) + " written successfully!"))
                self.progress_bar.setValue(100)
                self._remember_output(sub_csv_name)
            except PermissionError:
                self.status_text.setText(
                    str("Please close " + os.path.basename(sub_csv_name)))
                self.progress_bar.setValue(0)
        else:
            self.status_text.setText('Please select one or more tests and try again!')
            self.progress_bar.setValue(0)
        return

    def make_csv_transpose(self):
        self.progress_bar.setMinimum(0)
        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(0)

        self.status_text.setText('Transposing CSV file, please wait...')
        filterboi = 'CSV (*.csv)'
        filepath = QFileDialog.getOpenFileName(
            caption='Open CSV File', filter=filterboi, dir=self._last_dir)

        path = filepath[0]
        if not path:
            self.status_text.setText('Please select a file')
            return

        self.status_text.update()
        self._remember_last_dir(path)
        task = FuncThread(lambda progress_cb: stdf_analysis.transpose_csv(path))
        task.notify_progress_bar.connect(self.on_progress)

        def _done(_message):
            self.status_text.setText('Transposing CSV file, done.')
            self._remember_output(path + '_transposed.csv')

        self._start_task(
            task, [self.transpose_csv_btn],
            show_complete_popup=False, on_done=_done)

    # Given a set of data for each test, the full set of ptr data, the number of sites, and the list of names/tests
    # for the set of data needed, expect each item in this set of data to be plotted in a new figure test_info_list
    # should be an array of arrays of arrays with the same length as test_list, which is an array of tuples with each
    # tuple representing the test number and name of the test data in that specific trial
    def plot_list_of_tests(self):
        if self.file_selected:
            self.selected_tests = self.select_test_menu.Selectlist()
            if not self.selected_tests:
                self.status_text.setText('Please select at least one test!')
                QMessageBox.information(
                    self, 'Warning', 'Please select at least one test!',
                    QMessageBox.StandardButton.Ok)
                return

            thread = PdfWriterThread(file_path=self.file_path, all_data=self.df_csv,
                                     ptr_data=self.test_info_list,
                                     number_of_sites=self.number_of_sites,
                                     selected_tests=self.selected_tests,
                                     limits_toggled=self.limits_toggled,
                                     list_of_test_numbers=self.list_of_test_numbers,
                                     site_list=self.sdr_parse,
                                     group_by_file=self.group_toggled)
            self.threaded_task = thread
            thread.notify_progress_bar.connect(self.on_progress)
            thread.notify_status_text.connect(self.on_update_text)

            def _done(_message):
                if thread.output_path:
                    self._remember_output(thread.output_path)

            self._start_task(
                thread,
                [self.generate_pdf_button, self.select_test_menu,
                 self.limit_toggle, self.group_toggle],
                show_complete_popup=False, on_done=_done)
        else:
            self.status_text.setText('Please select a file')

    def plot_list_of_tests_on_one_figure(self):
        self.selected_tests = self.select_test_menu.Selectlist()
        if not self.selected_tests:
            self.status_text.setText('Please select at least one test!')
            return

        if self.group_toggled and 'FILE_NAM' in self.df_csv.columns:
            group_labels = self.df_csv['FILE_NAM'].unique()
            group_data_dic = {
                str(label): self.df_csv[self.df_csv.FILE_NAM == label]
                for label in group_labels
            }
        else:
            group_labels = self.sdr_parse
            group_data_dic = {
                str(site): self.df_csv[self.df_csv.SITE_NUM == site]
                for site in self.sdr_parse
            }

        selected_test_tuples = []
        selected_units = []
        for test_name in self.selected_tests:
            test_tuple = test_name.split(' - ', 1)
            selected_test_tuples.append(test_tuple)
            selected_units.append(
                Backend.get_units(self.test_info_list, test_tuple, self.number_of_sites))
        non_empty_units = {unit for unit in selected_units if unit}
        mixed_units = len(non_empty_units) > 1
        if mixed_units:
            ylabel = 'Mixed Units'
        elif len(non_empty_units) == 1:
            ylabel = next(iter(non_empty_units))
        else:
            ylabel = ''

        marker_list = ['o', '+', 'x', '*', '.', 'v', 's', 'p', 'D', 'd', '^', '1']
        figure = Figure(figsize=(9, 5))
        ax = figure.add_subplot(111)

        for test_index, selected_test in enumerate(self.selected_tests):
            test_tuple = selected_test_tuples[test_index]
            test_unit = selected_units[test_index]
            test_label = test_tuple[1] if len(test_tuple) > 1 else selected_test
            unit_suffix = ' [' + test_unit + ']' if mixed_units and test_unit else ''
            for group_index, group_label in enumerate(group_labels):
                group_data = group_data_dic[str(group_label)]
                values_series = group_data[selected_test].to_numpy('float64')
                values = values_series[~np.isnan(values_series)].tolist()
                label = str(group_label) + ' - ' + test_label + unit_suffix
                ax.plot(range(len(values)), values,
                        marker=marker_list[group_index % len(marker_list)],
                        alpha=0.6, label=label)

            if self.limits_toggled and len(self.selected_tests) == 1:
                low = Backend.get_plot_min(
                    self.test_info_list, test_tuple, self.number_of_sites)
                high = Backend.get_plot_max(
                    self.test_info_list, test_tuple, self.number_of_sites)
                if low not in (float('-inf'), float('inf')):
                    ax.axhline(low, color=ICON_PLOT, linestyle='--',
                               linewidth=1, label='Low Limit')
                if high not in (float('-inf'), float('inf')):
                    ax.axhline(high, color=ICON_PLOT, linestyle='--',
                               linewidth=1, label='High Limit')

        ax.set_xlabel("Trials")
        ax.set_ylabel(ylabel)
        ax.set_title("Trendline")
        ax.grid(color='0.9', linestyle='--', linewidth=1)
        ax.legend(loc='lower left', bbox_to_anchor=(0, 1.02))
        figure.tight_layout()
        self._show_plot_dialog([('Trendline', figure)])

    def on_progress(self, i):
        self.progress_bar.setValue(i)

    def on_update_text(self, txt):
        self.status_text.setText(txt)

    def get_rec_name(self, txt):
        self.rec_name = txt

class _ComboFilterProxyModel(QSortFilterProxyModel):
    """Case-insensitive substring/regex filter for the ComboCheckBox popup."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._filter_text = ''
        self._filter_regex = None

    def setFilterText(self, text):
        self._filter_text = (text or '').strip()
        self._filter_regex = None
        if self._filter_text:
            try:
                self._filter_regex = re.compile(
                    self._filter_text, re.IGNORECASE)
            except re.error:
                self._filter_regex = None
        self.invalidateFilter()

    def filterAcceptsRow(self, source_row, source_parent):
        if not self._filter_text:
            return True
        if source_row == 0:
            return False
        index = self.sourceModel().index(source_row, 0, source_parent)
        value = str(index.data(Qt.ItemDataRole.DisplayRole) or '')
        if self._filter_regex is not None:
            return self._filter_regex.search(value) is not None
        return self._filter_text.lower() in value.lower()


class _ComboItemDelegate(QStyledItemDelegate):
    """Toggle a checkable item when anywhere in its row is clicked.

    The check indicator is painted manually instead of using the native
    ``PE_IndicatorItemViewItemCheck`` primitive: under QWindows11Style the
    popup's white QListView background bleeds into the native indicator,
    making its checked/partial fill white and hiding the white checkmark.
    """

    _CHECK_SIZE = 15.0
    _CHECK_RADIUS = 3.5
    _BLUE = QColor('#2563EB')
    _BORDER = QColor('#94A3B8')
    _TEXT = QColor('#0F172A')
    _WHITE = QColor('#FFFFFF')

    def paint(self, painter, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        widget = opt.widget
        style = widget.style() if widget is not None else QApplication.style()

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        try:
            # Keep row selection (#EFF6FF) and hover backgrounds from the
            # stylesheet/active style.
            style.drawPrimitive(
                QStyle.PrimitiveElement.PE_PanelItemViewItem,
                opt, painter, widget)

            check_rect = style.subElementRect(
                QStyle.SubElement.SE_ItemViewItemCheckIndicator,
                opt, widget)
            text_rect = style.subElementRect(
                QStyle.SubElement.SE_ItemViewItemText, opt, widget)
            # Match QCommonStyle's horizontal text inset.
            text_margin = style.pixelMetric(
                QStyle.PixelMetric.PM_FocusFrameHMargin, None, widget) + 1
            text_rect = text_rect.adjusted(
                text_margin, 0, -text_margin, 0)

            self._paint_text(painter, opt, text_rect)
            if (opt.features
                    & QStyleOptionViewItem.ViewItemFeature.HasCheckIndicator):
                self._paint_check_indicator(painter, opt.checkState, check_rect)
        finally:
            painter.restore()

    def _paint_text(self, painter, opt, text_rect):
        if not opt.text or text_rect.width() <= 0:
            return
        text = QFontMetrics(opt.font).elidedText(
            opt.text, opt.textElideMode, text_rect.width())
        painter.setFont(opt.font)
        painter.setPen(self._TEXT)
        painter.drawText(
            text_rect,
            int(opt.displayAlignment | Qt.AlignmentFlag.AlignVCenter),
            text)

    def _paint_check_indicator(self, painter, state, check_rect):
        size = self._CHECK_SIZE
        center = QRectF(check_rect).center()
        box = QRectF(center.x() - size / 2, center.y() - size / 2, size, size)

        border_pen = QPen(
            self._BORDER if state == Qt.CheckState.Unchecked else self._BLUE,
            1.2)
        border_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(border_pen)
        painter.setBrush(
            self._WHITE if state == Qt.CheckState.Unchecked else self._BLUE)
        painter.drawRoundedRect(box, self._CHECK_RADIUS, self._CHECK_RADIUS)

        if state == Qt.CheckState.Unchecked:
            return

        glyph_pen = QPen(self._WHITE, 1.8)
        glyph_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        glyph_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(glyph_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        left, top = box.left(), box.top()
        if state == Qt.CheckState.PartiallyChecked:
            mid_y = top + size / 2
            painter.drawLine(QPointF(left + 4.5, mid_y),
                             QPointF(left + 10.5, mid_y))
        else:
            painter.drawPolyline([
                QPointF(left + 3.5, top + 7.8),
                QPointF(left + 6.4, top + 10.6),
                QPointF(left + 11.4, top + 5.0),
            ])

    def editorEvent(self, event, model, option, index):
        if (event.type() == QEvent.Type.MouseButtonRelease
                and event.button() == Qt.MouseButton.LeftButton):
            state = index.data(Qt.ItemDataRole.CheckStateRole)
            if state is not None:
                state = Qt.CheckState(state)
                new_state = (Qt.CheckState.Unchecked
                             if state == Qt.CheckState.Checked
                             else Qt.CheckState.Checked)
                return model.setData(
                    index, new_state, Qt.ItemDataRole.CheckStateRole)
        return super().editorEvent(event, model, option, index)


class ComboCheckBox(StyledComboBox):
    """Searchable multi-select combo box backed by a persistent item model."""

    popupAboutToBeShown = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.items = ['ALL DATA']
        self.Selectedrow_num = 0
        self._updating = False
        self._popup_hiding = False
        self._last_auto_hide_time = 0.0

        self._model = QStandardItemModel(self)
        self._proxy = _ComboFilterProxyModel(self)
        self._proxy.setSourceModel(self._model)

        self.qLineEdit = QLineEdit(self)
        self.qLineEdit.setPlaceholderText('Select tests...')
        self.qLineEdit.setReadOnly(True)
        self.setEditable(True)
        self.setLineEdit(self.qLineEdit)
        self._arrow_label.raise_()

        self._build_popup()
        self._model.itemChanged.connect(self._on_item_changed)
        self.loadItems([])

    def _build_popup(self):
        popup = QFrame(
            self, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        popup.setObjectName('comboPopup')
        popup.setFrameShape(QFrame.Shape.StyledPanel)
        popup.setMinimumWidth(320)
        popup.setStyleSheet(APP_QSS + """
QFrame#comboPopup {
    background: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
}
QListView {
    background: #FFFFFF;
    border: none;
    outline: 0;
}
QListView::item {
    padding: 3px 6px;
}
QListView::item:hover:!selected {
    background: #F5F5F5;
}
QListView::item:selected {
    background: #EFF6FF;
    color: #0F172A;
}
""")

        layout = QVBoxLayout(popup)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        self.search_line_edit = QLineEdit(popup)
        self.search_line_edit.setPlaceholderText('Search tests...')
        self.search_line_edit.setClearButtonEnabled(True)
        layout.addWidget(self.search_line_edit)

        buttons_row = QHBoxLayout()
        buttons_row.setSpacing(6)
        self._select_all_button = QPushButton('Select All', popup)
        self._select_filtered_button = QPushButton('Select Filtered', popup)
        self._clear_button = QPushButton('Clear', popup)
        buttons_row.addWidget(self._select_all_button)
        buttons_row.addWidget(self._select_filtered_button)
        buttons_row.addWidget(self._clear_button)
        buttons_row.addStretch(1)
        layout.addLayout(buttons_row)

        self._list_view = QListView(popup)
        self._list_view.setModel(self._proxy)
        self._list_view.setItemDelegate(_ComboItemDelegate(self._list_view))
        self._list_view.setUniformItemSizes(True)
        layout.addWidget(self._list_view, 1)

        self._popup = popup
        self.search_line_edit.textChanged.connect(self._apply_filter)
        self._select_all_button.clicked.connect(self.select_all)
        self._select_filtered_button.clicked.connect(self.select_filtered)
        self._clear_button.clicked.connect(self.clear)
        popup.installEventFilter(self)

    def eventFilter(self, watched, event):
        if watched is self._popup:
            if (event.type() == QEvent.Type.KeyPress
                    and event.key() == Qt.Key.Key_Escape):
                self.hidePopup()
                return True
            if (event.type() == QEvent.Type.Hide
                    and not self._popup_hiding):
                self._last_auto_hide_time = time.monotonic()
        return super().eventFilter(watched, event)

    def loadItems(self, items):
        self.hidePopup()
        self.items = ['ALL DATA'] + list(items or [])
        self._updating = True
        try:
            self._model.clear()
            all_item = QStandardItem('ALL DATA')
            all_item.setFlags(
                Qt.ItemFlag.ItemIsEnabled
                | Qt.ItemFlag.ItemIsSelectable
                | Qt.ItemFlag.ItemIsUserCheckable)
            all_item.setCheckState(Qt.CheckState.Unchecked)
            self._model.appendRow(all_item)
            self._all_item = all_item
            for name in self.items[1:]:
                item = QStandardItem(name)
                item.setFlags(
                    Qt.ItemFlag.ItemIsEnabled
                    | Qt.ItemFlag.ItemIsSelectable
                    | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Unchecked)
                self._model.appendRow(item)
        finally:
            self._updating = False
        self.search_line_edit.clear()
        self._proxy.setFilterText('')
        self.Selectedrow_num = 0
        self._update_display()

    def _apply_filter(self, text):
        self._proxy.setFilterText(text)

    def _selected_items(self):
        selected = []
        for row in range(1, self._model.rowCount()):
            item = self._model.item(row)
            if item.checkState() == Qt.CheckState.Checked:
                selected.append(item.text())
        return selected

    def _sync_all_state_locked(self):
        total = self._model.rowCount() - 1
        selected_count = sum(
            1 for row in range(1, self._model.rowCount())
            if self._model.item(row).checkState() == Qt.CheckState.Checked)
        if total > 0 and selected_count == total:
            state = Qt.CheckState.Checked
        elif selected_count == 0:
            state = Qt.CheckState.Unchecked
        else:
            state = Qt.CheckState.PartiallyChecked
        if self._all_item.checkState() != state:
            self._all_item.setCheckState(state)

    def _on_item_changed(self, item):
        if self._updating:
            return
        self._updating = True
        try:
            if item is self._all_item:
                target = (Qt.CheckState.Unchecked
                          if item.checkState() == Qt.CheckState.Unchecked
                          else Qt.CheckState.Checked)
                if item.checkState() == Qt.CheckState.PartiallyChecked:
                    item.setCheckState(Qt.CheckState.Checked)
                for row in range(1, self._model.rowCount()):
                    self._model.item(row).setCheckState(target)
            else:
                self._sync_all_state_locked()
        finally:
            self._updating = False
        self._update_display()

    def _update_display(self):
        selected = self._selected_items()
        self.Selectedrow_num = len(selected)
        total = self._model.rowCount() - 1
        if total > 0 and len(selected) == total:
            display = 'ALL DATA'
        elif not selected:
            display = ''
        elif len(selected) == 1:
            display = selected[0]
        else:
            preview = ', '.join(selected[:2])
            if len(selected) > 2:
                preview += ', ...'
            display = f"{len(selected)} tests selected: {preview}"
        self.qLineEdit.setText(display)

    def _set_all_check_state(self, state):
        self._updating = True
        try:
            for row in range(1, self._model.rowCount()):
                self._model.item(row).setCheckState(state)
            self._all_item.setCheckState(state)
        finally:
            self._updating = False
        self._update_display()

    def select_all(self):
        self._set_all_check_state(Qt.CheckState.Checked)

    def select_filtered(self):
        self._updating = True
        try:
            for row in range(1, self._model.rowCount()):
                source_index = self._model.index(row, 0)
                if self._proxy.mapFromSource(source_index).isValid():
                    self._model.item(row).setCheckState(Qt.CheckState.Checked)
            self._sync_all_state_locked()
        finally:
            self._updating = False
        self._update_display()

    def showPopup(self):
        now = time.monotonic()
        if now - self._last_auto_hide_time < 0.15:
            self._last_auto_hide_time = 0.0
            return
        if self._popup.isVisible():
            self.hidePopup()
            return
        self._last_auto_hide_time = 0.0
        self.popupAboutToBeShown.emit()
        self.search_line_edit.clear()
        self._apply_filter('')
        self._list_view.scrollToTop()

        popup_height = 360
        width = max(self.width(), self._popup.minimumWidth())
        pos = self.mapToGlobal(QPoint(0, self.height()))
        screen = self.screen() or QApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            x = min(max(pos.x(), available.left()),
                    max(available.left(), available.right() - width))
            y = min(pos.y(), max(available.top(),
                                 available.bottom() - popup_height))
            pos = QPoint(x, y)
        self._popup.resize(width, popup_height)
        self._popup.move(pos)
        self._popup.show()
        self._popup.raise_()
        self.search_line_edit.setFocus()

    def hidePopup(self):
        if self._popup.isVisible():
            self._popup_hiding = True
            try:
                self._popup.hide()
            finally:
                self._popup_hiding = False

    def Selectlist(self):
        selected = self._selected_items()
        self.Selectedrow_num = len(selected)
        return selected

    def clear(self):
        self._set_all_check_state(Qt.CheckState.Unchecked)


class MyExceptHook(ABC):
    @staticmethod
    def handle_exception(exc_type, exc_value, exc_traceback):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return

        logging.error("Uncaught exception", exc_info=(exc_type, exc_value, exc_traceback))
        if QApplication.instance() is not None:
            log_path = os.path.join(pathname, 'app.log')
            message = (
                "An unexpected error occurred:\n\n"
                + str(exc_value)
                + "\n\nDetails have been written to:\n"
                + log_path
            )
            QTimer.singleShot(0, lambda: QMessageBox.critical(
                None, 'Unexpected Error', message, QMessageBox.StandardButton.Ok))


# Execute me
def main():
    global pathname
    # initialize the log settings
    if getattr(sys, 'frozen', False):
        # For PyInstaller, use _MEIPASS for bundled data files
        # This handles both onedir and onefile modes
        if hasattr(sys, '_MEIPASS'):
            pathname = sys._MEIPASS
        else:
            pathname = os.path.dirname(sys.executable)
    else:
        pathname = os.path.dirname(__file__)
    logging.basicConfig(filename=os.path.join(pathname, 'app.log'), level=logging.INFO,
                        format='%(asctime)s - %(levelname)s - %(message)s')
    sys.excepthook = MyExceptHook.handle_exception
    app = QApplication(sys.argv)
    hints = app.styleHints()
    if hasattr(hints, 'setColorScheme'):
        hints.setColorScheme(Qt.ColorScheme.Light)
    nice = Application()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
