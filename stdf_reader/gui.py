###################################################

#######################
# IMPORTING LIBRARIES #
#######################

# import fix_qt_import_error
from PySide6.QtWidgets import *
from PySide6.QtGui import *
from PySide6.QtCore import *

from pystdf.Writers import *

from abc import ABC
import numpy as np
import pandas as pd
import time, datetime, logging, re, csv, sys
import xlsxwriter
import qtawesome as qta
import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from mpl_toolkits.mplot3d import Axes3D

# from numba import jit
from stdf_reader.Backend import Backend
from stdf_reader.FileRead import FileReaders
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
    background: #F8FAFC;
}
QWidget#centralWidget {
    background: #F8FAFC;
    color: #0F172A;
    font-family: -apple-system, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
}
QWidget#titleBar {
    background: #FFFFFF;
    border-bottom: 1px solid #E2E8F0;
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
    background: transparent;
    font-weight: 500;
}
QCheckBox::indicator {
    width: 15px;
    height: 15px;
    border-radius: 3px;
    border: 1px solid #CBD5E1;
    background: #FFFFFF;
}
QCheckBox::indicator:hover {
    border-color: #2563EB;
}
QCheckBox::indicator:checked {
    background: #2563EB;
    border: 1px solid #2563EB;
}
QCheckBox::indicator:disabled {
    background: #F1F5F9;
    border-color: #E2E8F0;
}
QLineEdit, QComboBox {
    background: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 3px 8px;
    min-height: 18px;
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
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 6px;
    color: #334155;
    font-size: 11px;
    text-align: center;
}
QProgressBar::chunk {
    background: #2563EB;
    border-radius: 5px;
}
QSizeGrip {
    background: transparent;
    border: none;
}
"""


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

        self.button_close = QPushButton(qta.icon('mdi.window-close'), '')
        self.button_about = QPushButton(qta.icon('mdi.window-maximize'), '')
        self.button_mini = QPushButton(qta.icon('mdi.window-minimize'), '')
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
            qta.icon('fa5s.file-csv', color=ICON_CONVERT, color_active=ICON_CONVERT_ACTIVE),
            'Parse STD/STDF to .csv log')
        self.stdf_upload_button.setObjectName('primaryButton')
        self.stdf_upload_button.setToolTip(
            'Browse for stdf to create .csv file. This is helpful when doing data analysis')
        self.stdf_upload_button.clicked.connect(self.open_parsing_dialog_csv)

        # Button to upload the .txt file to work with
        self.txt_upload_button = QPushButton(
            qta.icon('fa5s.file-upload', color=ICON_ANALYZE, color_active=ICON_ANALYZE_ACTIVE),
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
        self.select_stdf_rec_menu = QComboBox()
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
        layout.setContentsMargins(10, 10, 10, 10)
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
        layout.setContentsMargins(10, 10, 10, 10)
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
        layout.setContentsMargins(10, 10, 10, 10)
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
        layout.setContentsMargins(10, 10, 10, 10)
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
        self.resize(860, 440)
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
        step_1_layout.setContentsMargins(10, 12, 10, 10)
        step_1_layout.setSpacing(6)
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
        step_2_layout.setContentsMargins(10, 12, 10, 10)
        step_2_layout.setSpacing(6)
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
        self.progress_bar.setFixedWidth(180)
        self.progress_bar.setFixedHeight(18)
        status_layout.addWidget(
            self.progress_bar, 0, Qt.AlignmentFlag.AlignVCenter)
        self.size_grip = QSizeGrip(self)
        self.size_grip.setFixedSize(16, 16)
        status_layout.addWidget(
            self.size_grip, 0, Qt.AlignmentFlag.AlignBottom)

        central = QWidget()
        central.setObjectName('centralWidget')
        central.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(10, 8, 10, 10)
        root_layout.setSpacing(8)
        root_layout.addWidget(self.title_bar)
        root_layout.addLayout(steps_layout)
        root_layout.addWidget(self.tabs, 1)
        root_layout.addLayout(info_layout)
        root_layout.addLayout(status_layout)
        self.setCentralWidget(central)

        self.button_close.setStyleSheet(
            '''QPushButton{background:#F76677;border-radius:5px;border:none;padding:0;}QPushButton:hover{background:red;}''')
        self.button_about.setStyleSheet(
            '''QPushButton{background:#F7D674;border-radius:5px;border:none;padding:0;}QPushButton:hover{background:yellow;}''')
        self.button_mini.setStyleSheet(
            '''QPushButton{background:#6DDF6D;border-radius:5px;border:none;padding:0;}QPushButton:hover{background:green;}''')

        self.setStyleSheet(APP_QSS)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint)  # 隐藏边框
        self.center()

        # Window settings
        self.show()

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

    # Opens and reads a file to parse the data
    def open_parsing_dialog(self):
        self.status_text.setText('Parsing to .txt, please wait...')
        filterboi = 'STDF (*.stdf *.std)'
        filepath = QFileDialog.getOpenFileName(
            caption='Open STDF File', filter=filterboi, dir=self._last_dir)

        if filepath[0] == '':

            self.status_text.setText('Please select a file')
            pass

        else:

            self.status_text.update()
            FileReaders.process_file(filepath[0])
            self.status_text.setText(
                str(os.path.basename(filepath[0]) + '_parsed.txt created!'))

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
        self.threaded_xlsx_parser = XlsxParseThread(path)
        self.threaded_xlsx_parser.notify_status_text.connect(self.on_update_text)
        self._start_task(self.threaded_xlsx_parser, [self.stdf_upload_button_xlsx])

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
        self.threaded_single_rec_parser = SingleRecParseThread(path, rec_name)
        self.threaded_single_rec_parser.notify_status_text.connect(self.on_update_text)
        self._start_task(self.threaded_single_rec_parser, [self.stdf_upload_button_single_rec])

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
        self.threaded_diagnosis_parser = DiagParseThread(path)
        self.threaded_diagnosis_parser.notify_status_text.connect(self.on_update_text)
        self._start_task(self.threaded_diagnosis_parser, [self.convert_SDTFV42007_to_ASCII])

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
            if show_complete_popup:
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

    def set_progress_bar_max(self):
        self.progress_bar.setMaximum(100)
        QMessageBox.information(self, 'Go ahead, bro', 'Parse Complete !', QMessageBox.StandardButton.Ok)

    def closeEvent(self, event):
        self._save_preferences()
        for thread in list(getattr(self, '_active_threads', [])):
            thread.requestInterruption()
        for dialog in list(getattr(self, '_plot_dialogs', [])):
            dialog.close()
        super().closeEvent(event)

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
        for screen in screens:
            if screen.availableGeometry().contains(frame.center()):
                return
        primary = QApplication.primaryScreen() or screens[0]
        available = primary.availableGeometry()
        frame = self.frameGeometry()
        frame.moveCenter(available.center())
        self.move(frame.topLeft())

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
        # --- Original code below (kept as reference, unreachable) ---
        self.df_csv = pd.DataFrame()
        csv_data = pd.DataFrame()
        self.list_of_test_numbers_string = []
        self.tnumber_list = []
        self.tname_list = []
        self.test_info_list = []
        test_info_list = []
        i = 0
        for filename in self.file_paths:
            csv_data = pd.read_csv(filename, header=[0, 1, 2, 3, 4])

            # Extracts the test name for the selecting
            tmp_pd = csv_data.columns
            single_columns = tmp_pd.get_level_values(4).values.tolist()[:16]  # Get the part info
            tnumber_list = tmp_pd.get_level_values(4).values.tolist()[16:]
            tname_list = tmp_pd.get_level_values(0).values.tolist()[16:]
            test_info_list = list(set(tmp_pd.values.tolist()[16:]).union(test_info_list))
            list_of_test_numbers_string = [j + ' - ' + i for i, j in zip(tname_list, tnumber_list)]

            # Change the multi-level columns to single level columns
            single_columns = single_columns + list_of_test_numbers_string
            csv_data.columns = single_columns

            if self.cherry_pick_toggled:
                site_list = []
                text = self.selected_site_line_edit.text().strip()
                if self.cherry_pick_toggled and text:
                    site_list = text.replace('-', ' ').replace(';', ' ').replace(',', ' ').split()
                    if len(self.file_paths) != len(site_list):
                        QMessageBox.information(
                            self, 'Error', "File count mismatch with input site list!",
                            QMessageBox.StandardButton.Ok)
                        break
                site_index = int(site_list[i])
                csv_data = csv_data[csv_data['SITE_NUM'].isin([site_index])].copy()
            i += 1

            if self.df_csv.empty:
                self.df_csv = csv_data.copy()
            else:
                self.df_csv = pd.concat([self.df_csv, csv_data], sort=False,
                                        join='outer', ignore_index=True)
        # self.df_csv = pd.read_csv(self.file_path, header=[0, 1, 2, 3, 4])  # , dtype=str)
        # self.df_csv.replace(r'\(F\)','',regex=True, inplace=True)
        # self.df_csv.iloc[:,12:] = self.df_csv.iloc[:,12:].astype('float')

        # Extracts the test name for the selecting
        tmp_pd = self.df_csv.columns
        self.single_columns = tmp_pd.values.tolist()[:16]  # Get the part info
        # self.tnumber_list = tmp_pd.values.tolist()[16:]
        # self.tname_list = tmp_pd.values.tolist()[16:]
        self.test_info_list = test_info_list  # tmp_pd.values.tolist()[16:]
        self.list_of_test_numbers_string = tmp_pd.values.tolist()[
                                           16:]  # [j + ' - ' + i for i, j in zip(self.tname_list, self.tnumber_list)]
        # Change the multi-level columns to single level columns
        # self.single_columns = self.single_columns + self.list_of_test_numbers_string
        # self.df_csv.columns = self.single_columns

        if self.df_csv.shape[0] > 0:
            # Data cleaning, get rid of '(F)' and '(A)'
            self.df_csv.replace(r'\((F|A)\)', '', regex=True, inplace=True)
            self.df_csv.iloc[:, 16:] = self.df_csv.iloc[:, 16:].astype('float')
            # self.df_csv[self.df_csv.columns[16:]] = self.df_csv[self.df_csv.columns[16:]].astype('float')
            self.df_csv['X_COORD'] = self.df_csv['X_COORD'].astype(int)
            self.df_csv['Y_COORD'] = self.df_csv['Y_COORD'].astype(int)
            self.df_csv['SOFT_BIN'] = self.df_csv['SOFT_BIN'].astype(int)
            self.df_csv['HARD_BIN'] = self.df_csv['HARD_BIN'].astype(int)
            self.df_csv['LOT_ID'].fillna(value=9999, inplace=True)
            self.df_csv['WAFER_ID'].fillna(value=9999, inplace=True)
            self.df_csv['PART_ID'].fillna(value=9999, inplace=True)
            self.df_csv['BIN_DESC'].fillna(value='NA', inplace=True)

            # Extract the test name and test number list
            self.list_of_test_numbers = [x.split(" - ") for x in
                                         self.list_of_test_numbers_string]  # [list(z) for z in (zip(self.tnumber_list, self.tname_list))]
            self.tnumber_list = [x[0] for x in self.list_of_test_numbers]
            self.tname_list = [x[1] for x in self.list_of_test_numbers]

            # Get site array
            self.sdr_parse = self.df_csv['SITE_NUM'].unique()
            self.number_of_sites = len(self.sdr_parse)
        else:
            QMessageBox.information(
                self, 'Warning', "Empty line in loaded file!",
                QMessageBox.StandardButton.Ok)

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
        self.threaded_csv_parser = CsvParseThread(
            paths, self.ignore_TNUM_toggled, self.output_one_file_toggled,
            self.ignore_chnum_toggled)
        self.threaded_csv_parser.notify_progress_bar.connect(self.on_progress)
        self.threaded_csv_parser.notify_status_text.connect(self.on_update_text)
        self._start_task(self.threaded_csv_parser, [self.stdf_upload_button])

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

        if self.file_path.endswith(".txt"):
            pass
        elif self.file_path.endswith(".std"):
            pass
        elif self.file_path.endswith(".csv"):
            loaded = self.process_csv_file()
        else:
            loaded = False

        endt = time.time()
        print('读取时间：', endt - startt)
        logging.info('Debug message: ' + '读取时间：' + str(endt - startt))
        # sdr_parse = self.sdr_data[0].split("|")

        if not loaded:
            self.file_selected = False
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
            self.selected_site_line_edit.setEnabled(False)
            self.last_output_path = None
            self.open_output_folder_button.setEnabled(False)
            self._update_dataset_info()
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
        self.open_output_folder_button.setEnabled(True)
        self._update_dataset_info()
        return True

    # find out the duplicate test number with differnet test name
    def list_duplicates_of(self, seq, item, start_index):  # start_index is to reduce the complex
        start_at = -1
        locs = []
        while True:
            try:
                loc = seq.index(item, start_at + 1)
            except ValueError:
                break
            else:
                locs.append(start_index + loc)
                start_at = loc
                # Just find the first duplicate to reduce complex
                if len(locs) == 2:
                    break
        return locs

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
        # --- Original code below (kept as reference, unreachable) ---
        startt = time.time()
        data_summary = self.make_data_summary_report()
        endt = time.time()
        print('data summary Time: ', endt - startt)
        logging.info('Debug message: ' + 'data summary Time: ' + str(endt - startt))

        startt = time.time()
        duplicate_number_report = self.make_duplicate_num_report()
        self.progress_bar.setValue(82)
        endt = time.time()
        print('duplicate number Time: ', endt - startt)
        logging.info('Debug message: ' + 'duplicate number Time: ' + str(endt - startt))

        startt = time.time()
        bin_summary_list = self.make_bin_summary()
        self.progress_bar.setValue(85)
        endt = time.time()
        print('bin summary Time: ', endt - startt)
        logging.info('Debug message: ' + 'bin summary Time: ' + str(endt - startt))

        startt = time.time()
        wafer_map_list = self.make_wafer_map()
        self.progress_bar.setValue(88)
        endt = time.time()
        print('wafer map Time: ', endt - startt)
        logging.info('Debug message: ' + 'wafer map Time: ' + str(endt - startt))

        startt = time.time()

        # In case someone has the file open
        try:
            with pd.ExcelWriter(analysis_report_name, engine='xlsxwriter') as writer:
                workbook = writer.book
                # Light red fill for Bin 2XXX
                format_2XXX = workbook.add_format({'bg_color': '#FF0000'})
                # Orange fill for Bin 3XXX
                format_3XXX = workbook.add_format({'bg_color': '#FF6600'})
                # Dark red fill for Bin 4XXX
                format_4XXX = workbook.add_format({'bg_color': '#FFC7CE'})
                # Light yellow for Bin 6XXX
                format_6XXX = workbook.add_format({'bg_color': '#FFEB9C'})
                # Dark yellow for Bin 9XXX
                format_9XXX = workbook.add_format({'bg_color': '#9C6500'})
                # Green for Bin 1/1XXX
                format_1XXX = workbook.add_format({'bg_color': '#008000'})
                # Dark green for Bin 7XXX
                format_7XXX = workbook.add_format({'bg_color': '#C6EFCE'})
                # Add width and format for first column
                format1 = workbook.add_format({'align': 'left'})

                data_summary.to_excel(writer, sheet_name='Data Statistics')
                row_table, column_table = data_summary.shape
                worksheet = writer.sheets['Data Statistics']
                # Freeze pane on the top row
                worksheet.freeze_panes(1, 0)
                # Set the width and align
                worksheet.set_column('A:A', 25, format1)

                worksheet.conditional_format(1, 13, row_table, 13,
                                             {'type': 'cell', 'criteria': '<',
                                              'value': 3.3, 'format': format_4XXX})
                worksheet.conditional_format(1, 14, row_table, 14,
                                             {'type': 'cell', 'criteria': '<',
                                              'value': 1.33, 'format': format_4XXX})
                worksheet.conditional_format(1, 15, row_table, 15,
                                             {'type': 'cell', 'criteria': '<',
                                              'value': 1.33, 'format': format_4XXX})
                worksheet.conditional_format(1, 16, row_table, 16,
                                             {'type': 'cell', 'criteria': '<',
                                              'value': 1.33, 'format': format_4XXX})
                worksheet.autofilter(0, 0, row_table, column_table)
                self.progress_bar.setValue(89)
                duplicate_number_report.to_excel(writer, sheet_name='Duplicate Test Number')
                self.progress_bar.setValue(90)

                # Output Bin Summary Sheet
                start_row = 0
                for i in range(len(bin_summary_list)):
                    bin_summary = bin_summary_list[i]
                    row_table, column_table = bin_summary.shape
                    bin_summary.to_excel(writer, sheet_name='Bin Summary', startrow=start_row)

                    worksheet = writer.sheets['Bin Summary']
                    worksheet.conditional_format(start_row + 1, 0,
                                                 start_row + row_table, 0,
                                                 {'type': 'cell',
                                                  'criteria': 'between',
                                                  'minimum': 1,
                                                  'maximum': 1999,
                                                  'format': format_1XXX})
                    worksheet.conditional_format(start_row + 1, 0,
                                                 start_row + row_table, 0,
                                                 {'type': 'cell',
                                                  'criteria': 'between',
                                                  'minimum': 2000,
                                                  'maximum': 2999,
                                                  'format': format_2XXX})
                    worksheet.conditional_format(start_row + 1, 0,
                                                 start_row + row_table, 0,
                                                 {'type': 'cell',
                                                  'criteria': 'between',
                                                  'minimum': 3000,
                                                  'maximum': 3999,
                                                  'format': format_3XXX})
                    worksheet.conditional_format(start_row + 1, 0,
                                                 start_row + row_table, 0,
                                                 {'type': 'cell',
                                                  'criteria': 'between',
                                                  'minimum': 4000,
                                                  'maximum': 4999,
                                                  'format': format_4XXX})
                    worksheet.conditional_format(start_row + 1, 0,
                                                 start_row + row_table, 0,
                                                 {'type': 'cell',
                                                  'criteria': 'between',
                                                  'minimum': 6000,
                                                  'maximum': 6999,
                                                  'format': format_6XXX})
                    worksheet.conditional_format(start_row + 1, 0,
                                                 start_row + row_table, 0,
                                                 {'type': 'cell',
                                                  'criteria': 'between',
                                                  'minimum': 7000,
                                                  'maximum': 7999,
                                                  'format': format_7XXX})
                    worksheet.conditional_format(start_row + 1, 0,
                                                 start_row + row_table, 0,
                                                 {'type': 'cell',
                                                  'criteria': 'between',
                                                  'minimum': 9000,
                                                  'maximum': 9999,
                                                  'format': format_9XXX})
                    self.progress_bar.setValue(90 + int(i / len(bin_summary_list) * 5))
                    start_row = start_row + row_table + 3

                # Output Wafer Map Sheet: total wafer map and maps for each site
                start_row = 0
                for i in range(len(wafer_map_list)):
                    start_column = 0
                    for j in range(len(wafer_map_list[i])):
                        wafer_map = wafer_map_list[i][j]
                        row_table, column_table = wafer_map.shape
                        wafer_map.to_excel(writer, sheet_name='Wafer Map', startrow=start_row, startcol=start_column)

                        worksheet = writer.sheets['Wafer Map']
                        worksheet.conditional_format(start_row + 1, start_column + 1,
                                                     start_row + row_table, start_column + column_table,
                                                     {'type': 'cell',
                                                      'criteria': 'between',
                                                      'minimum': 1,
                                                      'maximum': 1999,
                                                      'format': format_1XXX})
                        worksheet.conditional_format(start_row + 1, start_column + 1,
                                                     start_row + row_table, start_column + column_table,
                                                     {'type': 'cell',
                                                      'criteria': 'between',
                                                      'minimum': 2000,
                                                      'maximum': 2999,
                                                      'format': format_2XXX})
                        worksheet.conditional_format(start_row + 1, start_column + 1,
                                                     start_row + row_table, start_column + column_table,
                                                     {'type': 'cell',
                                                      'criteria': 'between',
                                                      'minimum': 3000,
                                                      'maximum': 3999,
                                                      'format': format_3XXX})
                        worksheet.conditional_format(start_row + 1, start_column + 1,
                                                     start_row + row_table, start_column + column_table,
                                                     {'type': 'cell',
                                                      'criteria': 'between',
                                                      'minimum': 4000,
                                                      'maximum': 4999,
                                                      'format': format_4XXX})
                        worksheet.conditional_format(start_row + 1, start_column + 1,
                                                     start_row + row_table, start_column + column_table,
                                                     {'type': 'cell',
                                                      'criteria': 'between',
                                                      'minimum': 6000,
                                                      'maximum': 6999,
                                                      'format': format_6XXX})
                        worksheet.conditional_format(start_row + 1, start_column + 1,
                                                     start_row + row_table, start_column + column_table,
                                                     {'type': 'cell',
                                                      'criteria': 'between',
                                                      'minimum': 7000,
                                                      'maximum': 7999,
                                                      'format': format_7XXX})
                        worksheet.conditional_format(start_row + 1, start_column + 1,
                                                     start_row + row_table, start_column + column_table,
                                                     {'type': 'cell',
                                                      'criteria': 'between',
                                                      'minimum': 9000,
                                                      'maximum': 9999,
                                                      'format': format_9XXX})

                        start_column = start_column + column_table + 3
                        self.progress_bar.setValue(95 + int(i / len(bin_summary_list) * 5))
                    start_row = start_row + row_table + 3
                self.progress_bar.setValue(100)
                endt = time.time()
                print('XLSX 生成时间: ', endt - startt)
                logging.info('Debug message: ' + 'XLSX 生成时间: ' + str(endt - startt))
                self.status_text.setText(
                    str(os.path.basename(analysis_report_name) + " written successfully!"))
        except xlsxwriter.exceptions.FileCreateError:  # PermissionError:
            self.status_text.setText(
                str("Please close " + os.path.basename(analysis_report_name)))
            self.progress_bar.setValue(0)

    # Handler for the summary button to generate a csv table results file for all data
    def make_data_summary_report(self):
        table = pd.DataFrame()
        # Won't perform action unless there's actually a file
        if self.file_selected:
            self.progress_bar.setValue(0)
            print_data_flag = False
            if '_LOOP' in self.file_path.upper():
                print_data_flag = True
            table = self.get_summary_table(self.df_csv, self.test_info_list, self.number_of_sites,
                                           self.list_of_test_numbers, True, True, print_data_flag)
            self.progress_bar.setValue(80)
        else:
            self.status_text.setText('Please select a file')
        return table

    def make_duplicate_num_report(self):
        # Check the duplicate test number
        test_number_list = self.tnumber_list
        test_name_list = self.tname_list
        if len(test_number_list) != len(set(test_number_list)):
            for i in range(len(test_number_list)):
                dup_list = self.list_duplicates_of(test_number_list[i:], test_number_list[i], i)
                if len(dup_list) > 1:
                    self.list_of_duplicate_test_numbers.append(
                        [test_number_list[dup_list[0]], test_name_list[i], test_name_list[dup_list[1]]])
        # Log duplicate test number item from list, if exist
        log_csv = pd.DataFrame({'name': ['不错哟 !!!']})
        if len(self.list_of_duplicate_test_numbers) > 0:
            log_csv = pd.DataFrame(self.list_of_duplicate_test_numbers,
                                   columns=['Test Number', 'Test Name', 'Test Name'])
        return log_csv

    def make_bin_summary(self):
        all_bin_summary_list = []
        lot_id_list = self.df_csv['LOT_ID'].unique()
        coord_x_list = self.df_csv['X_COORD'].unique().tolist()
        coord_y_list = self.df_csv['Y_COORD'].unique().tolist()
        for lot_id in lot_id_list:
            single_lot_df = self.df_csv[self.df_csv['LOT_ID'].isin([lot_id])]
            wafer_id_list = single_lot_df['WAFER_ID'].unique()
            for wafer_id in wafer_id_list:
                single_wafer_df = single_lot_df[single_lot_df['WAFER_ID'].isin([wafer_id])]
                die_id = str(single_wafer_df['LOT_ID'].iloc[0]) + ' - ' + str(single_wafer_df['WAFER_ID'].iloc[0])
                if (len(coord_x_list) == 1 and coord_x_list[0] == -32768) and \
                   (len(coord_y_list) == 1 and coord_y_list[0] == -32768):
                    pass
                else:
                    retest_die_df = single_wafer_df[single_wafer_df['RC'].isin(['Retest'])]
                    retest_die_np = retest_die_df[['X_COORD', 'Y_COORD']].values
                    mask = (single_wafer_df.X_COORD.values == retest_die_np[:, None, 0]) & \
                           (single_wafer_df.Y_COORD.values == retest_die_np[:, None, 1]) & \
                           (single_wafer_df['RC'].isin(['First']).to_numpy())
                    single_wafer_df = single_wafer_df[~mask.any(axis=0)]
                bin_summary_pd = single_wafer_df.pivot_table('PART_ID', index=['SOFT_BIN', 'BIN_DESC'],
                                                             columns='SITE_NUM',
                                                             aggfunc='count', margins=True, fill_value=0).copy()
                # bin_summary_pd = sbin_counts.rename(index=self.sbin_description).copy()
                bin_summary_pd.index.rename([die_id, 'BIN_DESC'], inplace=True)
                bin_summary_pd["%Bin"] = (bin_summary_pd['All'] / bin_summary_pd['All'][:-1].sum())*100
                all_bin_summary_list.append(bin_summary_pd)
        # self.bin_summary_pd.to_csv(self.filename + '_bin_summary.csv')
        # f = open(self.file_path[:-11] + '_bin_summary.csv', 'w')
        # for temp_df in all_bin_summary_list:
        #     temp_df.to_csv(f, line_terminator='\n')
        #     f.write('\n')
        # f.close()
        return all_bin_summary_list

    def make_wafer_map(self):
        # Get wafer map
        all_wafer_map_list = []
        lot_id_list = self.df_csv['LOT_ID'].unique()
        for lot_id in lot_id_list:
            single_lot_df = self.df_csv[self.df_csv['LOT_ID'].isin([lot_id])]
            wafer_id_list = single_lot_df['WAFER_ID'].unique()
            for wafer_id in wafer_id_list:
                tmp_wafer_map_list = []
                single_wafer_df = single_lot_df[single_lot_df['WAFER_ID'].isin([wafer_id])]
                die_id = str(single_wafer_df['LOT_ID'].iloc[0]) + ' - ' + str(single_wafer_df['WAFER_ID'].iloc[0])
                wafer_map_df = single_wafer_df.pivot_table(values='SOFT_BIN', index='Y_COORD', columns='X_COORD',
                                                           aggfunc=lambda x: int(tuple(x)[-1]))
                wafer_map_df.index.name = die_id
                # Sort Y from low to high
                wafer_map_df.sort_index(axis=0, ascending=False, inplace=True)
                tmp_wafer_map_list.append(wafer_map_df)

                site_num_list = single_wafer_df['SITE_NUM'].unique()
                for site_num in site_num_list:
                    single_site_df = single_wafer_df[single_wafer_df['SITE_NUM'].isin([site_num])]
                    site_id = die_id + ' - Site ' + str(site_num)
                    single_site_wafer_map_df = single_site_df.pivot_table(values='SOFT_BIN',
                                                                          index='Y_COORD',
                                                                          columns='X_COORD',
                                                                          aggfunc=lambda x: int(tuple(x)[-1]))
                    single_site_wafer_map_df.index.name = site_id
                    # Sort Y from low to high
                    single_site_wafer_map_df.sort_index(axis=0, ascending=False, inplace=True)
                    tmp_wafer_map_list.append(single_site_wafer_map_df)
                all_wafer_map_list.append(tmp_wafer_map_list)
        # wafer_map_df.to_csv(self.filename + '_wafer_map.csv')
        # pd.concat(all_wafer_map_list).to_csv(self.filename + '_wafer_map.csv')
        # f = open(self.file_path[:-11] + '_wafer_map.csv', 'w')
        # for temp_df in all_wafer_map_list:
        #     temp_df.to_csv(f, line_terminator='\n')
        #     f.write('\n')
        # f.close()
        return all_wafer_map_list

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
        # --- Original code below (kept as reference, unreachable) ---
        correlation_table, file_list = self.make_correlation_table()
        wafer_map_cmp_list = self.make_wafer_map_cmp()
        meanShiftPivot_df = correlation_table.pivot_table(values='Mean Diff(max - min)', index=correlation_table.index, columns='Site',aggfunc='mean')
        self.progress_bar.setValue(95)

        # In case someone has the file open
        try:
            with pd.ExcelWriter(correlation_report_name, engine='xlsxwriter') as writer:
                workbook = writer.book
                # Light red fill for Bin 4XXX
                format_4XXX = workbook.add_format({'bg_color': '#FFC7CE'})
                # Add width and format for first column
                format1 = workbook.add_format({'align': 'left'})

                # Write correlation table
                correlation_table.to_excel(writer, sheet_name='2 STDF correlation table')
                row_table, column_table = correlation_table.shape
                worksheet = writer.sheets['2 STDF correlation table']

                # Freeze pane on the top row
                worksheet.freeze_panes(1, 0)
                # worksheet.split_panes(15, 8.43)

                # Set the width and align
                worksheet.set_column('A:A', 25, format1)

                # Highlight dif/limit > 5%
                worksheet.conditional_format(1, column_table - 1, row_table, column_table - 1,
                                             {'type': 'cell', 'criteria': '>=',
                                              'value': 0.05, 'format': format_4XXX})
                # Highlight dif/base > 10%
                worksheet.conditional_format(1, column_table, row_table, column_table,
                                             {'type': 'cell', 'criteria': '>=',
                                              'value': 0.1, 'format': format_4XXX})
                for i in range(1, row_table):
                    worksheet.conditional_format(i, 5, i, column_table - 3, {'type': '3_color_scale'})
                worksheet.write_string(row_table + 2, 0, 'Base: ' + file_list[0])
                worksheet.write_string(row_table + 3, 0, 'CMP: ' + file_list[1])
                worksheet.autofilter(0, 0, row_table, column_table)
                self.progress_bar.setValue(97)

                # Write wafer map compare
                wafer_map_cmp = wafer_map_cmp_list[0]
                bin_swap_table = wafer_map_cmp_list[1]
                wafer_map_cmp.to_excel(writer, sheet_name='2 STDF wafer map compare', startrow=0)
                row_table, column_table = wafer_map_cmp.shape
                bin_swap_table.to_excel(writer, sheet_name='2 STDF wafer map compare', startrow=row_table + 2)
                worksheet = writer.sheets['2 STDF wafer map compare']
                worksheet.conditional_format(1, 1, row_table, column_table,
                                             {'type': 'text', 'criteria': 'containing',
                                              'value': '-->', 'format': format_4XXX})

                # Write mean shift pivot table
                row_table, column_table = meanShiftPivot_df.shape
                meanShiftPivot_df.to_excel(writer, sheet_name='3 STDF mean shift')
                worksheet = writer.sheets['3 STDF mean shift']
                for i in range(column_table):
                    worksheet.conditional_format(1, 1+i, row_table, 1+i,
                                                 {'type': 'data_bar', 'data_bar_2010': True})
                ## insert the line chart
                chart = workbook.add_chart({'type': 'line'})
                chart.set_title({'name': 'Mean shift'})
                chart.set_x_axis({'name': 'Test Instance', 'position_axis': 'on_tick'})
                chart.set_y_axis({'name': 'Mean shift', 'position_axis': 'on_tick'})
                chart.set_style(10)
                for i in range(column_table):
                    chart.add_series({
                        'name': ["3 STDF mean shift", 0, 1 + i],
                        'categories': ["3 STDF mean shift", 1, 0, row_table, 0],
                        'values': ["3 STDF mean shift", 1, 1 + i, row_table, 1 + i],
                    })
                worksheet.insert_chart("D2", chart, {"x_offset": 25, "y_offset": 10})
                worksheet.set_column(0, column_table, 12)

            self.progress_bar.setValue(100)
            self.status_text.setText(
                str(os.path.basename(correlation_report_name) + " written successfully!"))
        except xlsxwriter.exceptions.FileCreateError:  # PermissionError:
            self.status_text.setText(
                str("Please close " + os.path.basename(correlation_report_name)))
            self.progress_bar.setValue(0)
        except IndexError:
            self.status_text.setText(
                str("Can not find 2 or more set data in csv file, please check your input!"))
            self.progress_bar.setValue(0)

    def make_correlation_table(self):
        parameters = ['Site', 'Units', 'LowLimit', 'HiLimit']
        file_list = self.df_csv['FILE_NAM'].unique()
        correlation_df = pd.DataFrame()
        if self.file_selected and len(file_list) > 1:
            table_list = []
            for file_name in file_list:
                tmp_df = self.df_csv[self.df_csv.FILE_NAM == file_name]
                table_list.append(self.get_summary_table(tmp_df, self.test_info_list, self.number_of_sites,
                                                         self.list_of_test_numbers, False, True, False))
            hiLimit_df = table_list[0].HiLimit.replace('n/a', 0).astype(float)
            lowlimit_df = table_list[0].LowLimit.replace('n/a', 0).astype(float)

            correlation_df = pd.concat([table_list[0].Site, table_list[0].Units, table_list[0].LowLimit,
                                        table_list[0].HiLimit], axis=1)

            for i in range(len(file_list)):
                correlation_df = pd.concat([correlation_df, table_list[i].Mean.astype('float')], axis=1)
                parameters = parameters + ['Mean(' + file_list[i] + ')']
            correlation_df.columns = parameters
            parameters = parameters + ['Mean Diff(max - min)', 'Mean Diff Over Limit(dif/delta limit)',
                                       'Mean Diff Over Base(dif/first file data)']
            # Add mean delta column, change to cmp - base
            ## mean_delta = correlation_df.iloc[:, 4:].max(axis=1) - correlation_df.iloc[:, 4:].min(axis=1)
            mean_delta = correlation_df.iloc[:, 5] - correlation_df.iloc[:, 4]
            mean_delta_over_limit = mean_delta / (hiLimit_df - lowlimit_df)
            # Assume table 0 is the base one
            mean_delta_over_base = mean_delta / table_list[0].Mean.astype(float)
            correlation_df = pd.concat([correlation_df, mean_delta, mean_delta_over_limit, mean_delta_over_base],
                                       axis=1)

            correlation_df.columns = parameters
            # csv_summary_name = str(self.file_path + "_correlation_table.csv")
            #
            # # In case someone has the file open
            # try:
            #     correlation_df.to_csv(path_or_buf=csv_summary_name)
            #     self.status_text.setText(
            #         str(csv_summary_name + " written successfully!"))
            #     self.progress_bar.setValue(100)
            # except PermissionError:
            #     self.status_text.setText(
            #         str("Please close " + csv_summary_name))
            #     self.progress_bar.setValue(0)
        else:
            self.status_text.setText('Please select a csv file with 2 stdf files\' data !!!')
            self.progress_bar.setValue(0)
        return correlation_df, file_list

    def make_wafer_map_cmp(self):
        # Get wafer map
        all_wafer_map_list = []
        file_list = self.df_csv['FILE_NAM'].unique()
        i = 0
        for file in file_list:
            single_file_df = self.df_csv[self.df_csv['FILE_NAM'].isin([file])]
            lot_id_list = single_file_df['LOT_ID'].unique()
            for lot_id in lot_id_list:
                single_lot_df = single_file_df[single_file_df['LOT_ID'].isin([lot_id])]
                wafer_id_list = single_lot_df['WAFER_ID'].unique()
                for wafer_id in wafer_id_list:
                    tmp_wafer_map_list = []
                    single_wafer_df = single_lot_df[single_lot_df['WAFER_ID'].isin([wafer_id])]
                    die_id = str(single_wafer_df['LOT_ID'].iloc[0]) + ' - ' + str(single_wafer_df['WAFER_ID'].iloc[0])
                    wafer_map_df = single_wafer_df.pivot_table(values='SOFT_BIN', index='Y_COORD', columns='X_COORD',
                                                               aggfunc=lambda x: int(tuple(x)[-1]))
                    wafer_map_df.index.name = die_id
                    # Sort Y from low to high
                    wafer_map_df.sort_index(axis=0, ascending=False, inplace=True)
                    tmp_wafer_map_list.append(wafer_map_df)
                    self.progress_bar.setValue(
                        80 + int(i / (len(file_list) + len(lot_id_list) + len(wafer_id_list)) * 10))

            all_wafer_map_list.append(tmp_wafer_map_list)
        cmp_result_list = []
        if len(all_wafer_map_list) >= 2:
            # Compare the First two wafer map in all_wafer_map_list
            base_df = all_wafer_map_list[0][0].fillna(value='')
            cmp_df = all_wafer_map_list[1][0].fillna(value='')
            df1_r, df1_c = base_df.shape
            df2_r, df2_c = cmp_df.shape

            if (df1_r != df2_r) or (df1_c != df2_c):
                result_df = pd.DataFrame({'name': ['Dimension Mismatch of First 2 Wafer Map !!!']})
                axis_df = pd.DataFrame({'name': ['这也没有 !!!']})
                # raise Exception('Dimension Mismatch!')
            else:
                result_df = base_df.copy()
                row_names = result_df.index.values
                col_names = result_df.columns.values
                axis_dic = {'Axis': [], 'Base Bin Number': [], 'CMP Bin Number': []}
                for i in range(df1_c):
                    result_df.iloc[:, i] = np.where(base_df.iloc[:, i] == cmp_df.iloc[:, i],
                                                    base_df.iloc[:, i], base_df.iloc[:, i].astype(str) + '-->' +
                                                    cmp_df.iloc[:, i].astype(str))
                    row_name = row_names[np.where(base_df.iloc[:, i] != cmp_df.iloc[:, i])]
                    col_name = int(col_names[i])
                    if len(row_name) == 0:
                        pass
                    else:
                        for j in row_name:
                            axis_list = [col_name, int(j)]
                            base_bin_num = base_df.loc[j, col_name]
                            cmp_bin_num = cmp_df.loc[j, col_name]

                            axis_dic['Axis'].append(axis_list)
                            axis_dic['Base Bin Number'].append(base_bin_num)
                            axis_dic['CMP Bin Number'].append(cmp_bin_num)
                            self.progress_bar.setValue(
                                90 + int(i / (df1_c + len(row_name)) * 5))
                axis_df = pd.DataFrame.from_dict(axis_dic, orient='index').T
            cmp_result_list = [result_df, axis_df]
        return cmp_result_list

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
        # --- Original code below (kept as reference, unreachable) ---
        self.s2s_correlation_report_df = self.make_s2s_correlation_table()
        self.progress_bar.setValue(95)
        # In case someone has the file open
        try:
            if self.s2s_correlation_report_df.empty:
                self.status_text.setText(
                    str('Only 1 Site Data Found in .csv file !!!'))
                self.progress_bar.setValue(0)
            else:
                with pd.ExcelWriter(s2s_correlation_report_name, engine='xlsxwriter') as writer:
                    workbook = writer.book
                    # Light red fill for Bin 4XXX
                    format_4XXX = workbook.add_format({'bg_color': '#FFC7CE'})
                    # Add width and format for first column
                    format1 = workbook.add_format({'align': 'left'})

                    # Write correlation table
                    self.s2s_correlation_report_df.to_excel(writer, sheet_name='Site2Site correlation table')
                    row_table, column_table = self.s2s_correlation_report_df.shape
                    worksheet = writer.sheets['Site2Site correlation table']
                    worksheet.conditional_format(1, column_table, row_table, column_table,
                                                 {'type': 'cell', 'criteria': '>=',
                                                  'value': 0.05, 'format': format_4XXX})
                    # Freeze pane on the top row
                    worksheet.freeze_panes(1, 0)
                    # Set the width and align
                    worksheet.set_column('A:A', 25, format1)
                    for i in range(1, row_table):
                        worksheet.conditional_format(i, 3, i, column_table - 2, {'type': '3_color_scale'})
                    worksheet.autofilter(0, 0, row_table, column_table)
                    self.progress_bar.setValue(100)
                self.status_text.setText(
                    str(os.path.basename(s2s_correlation_report_name) + " written successfully!"))
                self.select_s2s_test_menu.setEnabled(True)
                self.generate_heatmap_button.setEnabled(True)
        except xlsxwriter.exceptions.FileCreateError:  # PermissionError:
            self.status_text.setText(
                str("Please close " + os.path.basename(s2s_correlation_report_name)))
            self.progress_bar.setValue(0)
        pass

    def make_s2s_correlation_table(self):
        correlation_df = pd.DataFrame()
        self.process_csv_file()
        if self.file_selected:
            table = self.get_summary_table(self.df_csv, self.test_info_list, self.number_of_sites,
                                           self.list_of_test_numbers, False, False, False)
            site_list = table.Site.unique()
            if len(site_list) > 1:
                # Initial table with Hi/Low Limit
                correlation_df = pd.concat(
                    [table[table.Site == site_list[0]].LowLimit, table[table.Site == site_list[0]].HiLimit], axis=1)
                columns = ['LowLimit', 'HiLimit']

                # Add mean value from each site
                for site in site_list:
                    if site != None:
                        tmp = table[table.Site == site].Mean.astype('float')
                        #tmp = tmp.reset_index()
                        tmp = tmp[~tmp.index.duplicated()]
                        correlation_df = correlation_df[~correlation_df.index.duplicated()]
                        correlation_df = pd.concat([correlation_df, tmp], axis=1)
                        #correlation_df = correlation_df.append(tmp, sort=False)

                        columns = columns + ['Mean(site' + site + ')']

                # Add mean delta column
                mean_delta = correlation_df.iloc[:, 2:].max(axis=1) - correlation_df.iloc[:, 2:].min(axis=1)
                correlation_df = pd.concat([correlation_df, mean_delta], axis=1)
                columns = columns + ['Mean Delta(Max - Min)']

                # Add mean delta over limit column
                hiLimit_df = correlation_df.HiLimit.replace('n/a', 0).astype(float)
                lowlimit_df = correlation_df.LowLimit.replace('n/a', 0).astype(float)
                mean_delta_over_limit = mean_delta / (hiLimit_df - lowlimit_df)
                correlation_df = pd.concat([correlation_df, mean_delta_over_limit], axis=1)
                columns = columns + ['Mean Delta OVer Limit']

                correlation_df.columns = columns
                # csv_summary_name = str(self.file_path + "_correlation_table_s2s.csv")

                return correlation_df
                # # In case someone has the file open
                # try:
                #     correlation_df.to_csv(path_or_buf=csv_summary_name)
                #     self.status_text.setText(
                #         str(csv_summary_name + " written successfully!"))
                #     self.progress_bar.setValue(100)
                # except PermissionError:
                #     self.status_text.setText(
                #         str("Please close " + csv_summary_name + "_correlation.csv"))
                #     self.progress_bar.setValue(0)
            else:
                self.status_text.setText('Only 1 site data found in csv file !!!')
                self.progress_bar.setValue(0)
        else:
            self.status_text.setText('Please select a file')
        return correlation_df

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
        # --- Original code below (kept as reference, unreachable) ---
        tmp_df = self.df_csv.iloc[:, :16]
        if len(self.selected_subcsv_tests) >= 1:
            for i in range(len(self.selected_subcsv_tests)):
                tmp_df = pd.concat([tmp_df, self.df_csv[self.selected_subcsv_tests[i]]], axis=1, sort=False, join='outer')

            # Set multiple level columns for csv table
            tname_list = []
            tnumber_list = []
            hilimit_list = []
            lolimit_list = []
            unit_vect_nam_list = []
            tmplist = tmp_df.columns.values.tolist()
            for i in range(len(tmplist)):
                if len(str(tmplist[i]).split(' - ')) == 1:
                    tname_list.append('')
                    tnumber_list.append(str(tmplist[i]))
                    hilimit_list.append('')
                    lolimit_list.append('')
                    unit_vect_nam_list.append('')
                else:
                    # Find the limits
                    tmp_tuple = str(tmplist[i]).split(' - ')
                    low_lim = Backend.get_plot_min(self.test_info_list, tmp_tuple, 0)
                    hi_lim = Backend.get_plot_max(self.test_info_list, tmp_tuple, 0)
                    units = Backend.get_units(self.test_info_list, tmp_tuple, 0)
                    if units.startswith('Unnamed'):
                        units = ''
                    tname_list.append(tmp_tuple[1])
                    tnumber_list.append(tmp_tuple[0])
                    hilimit_list.append(hi_lim)
                    lolimit_list.append(low_lim)
                    unit_vect_nam_list.append(units)
            tmp_df.columns = [tname_list, hilimit_list, lolimit_list, unit_vect_nam_list, tnumber_list]
            # In case file is open
            try:
                tmp_df.to_csv(sub_csv_name, index=False)
                self.status_text.setText(
                    str(os.path.basename(sub_csv_name) + " written successfully!"))
                self.progress_bar.setValue(100)
            except PermissionError:
                self.status_text.setText(
                    str("Please close " + os.path.basename(sub_csv_name)))
                self.progress_bar.setValue(0)
        else:
            self.status_text.setText('Please select one or more tests and try again!')
            self.progress_bar.setValue(0)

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

    # Get the summary results for all sites/each site in each test
    def get_summary_table(self, all_test_data, test_info_list, num_of_sites, test_list, merge_sites, output_them_both, print_data):

        parameters = ['TNum', 'Site', 'Units', 'Runs', 'Fails', 'LowLimit', 'HiLimit',
                      'Min', 'Mean', 'Max', 'Range', 'STD', 'Cp', 'Cpl', 'Cpu', 'Cpk']

        summary_results = []

        df_csv = all_test_data

        sdr_parse = self.sdr_parse

        # Extract test data per site for later usage, to improve time performance
        if (not merge_sites) or output_them_both:
            # parameters[0] = 'Site'
            site_test_data_dic = {}
            for j in sdr_parse:
                site_test_data_dic[str(j)] = df_csv[df_csv.SITE_NUM == j]

        for i in range(0, len(test_list)):
            # merge all sites data
            all_data_array = df_csv.iloc[:, i + 16].to_numpy('float64')
            ## Get rid of all no-string value to NaN, and replace to None
            # all_data_array = pd.to_numeric(df_csv.iloc[:, i + 12], errors='coerce').to_numpy()
            try:
                all_data_array = all_data_array[~np.isnan(all_data_array)]
            except Exception as e:
                print(e)
            if float('-inf') in all_data_array or float('inf') in all_data_array:
                logging.warning("Found inf/-inf in data log!!!")
                print("Warning: Found inf/-inf in data log!!!")
                # all_data_array = np.nan_to_num(all_data_array)
                all_data_array = all_data_array[~np.isinf(all_data_array)]

            ## Get rid of (F) and conver to float on series
            # all_data_array = df_csv.iloc[:, i + 12].str.replace(r'\(F\)', '').astype(float).to_numpy()

            units = Backend.get_units(test_info_list, test_list[i], num_of_sites)

            minimum = Backend.get_plot_min(test_info_list, test_list[i], num_of_sites)

            maximum = Backend.get_plot_max(test_info_list, test_list[i], num_of_sites)

            if merge_sites or output_them_both:
                summary_results.append([test_list[i][0]] + Backend.site_array(
                    all_data_array, minimum, maximum, 'ALL', units))
            if (not merge_sites) or output_them_both:
                for j in sdr_parse:
                    site_test_data_df = site_test_data_dic[str(j)]
                    site_test_data = site_test_data_df.iloc[:, i + 16].to_numpy('float64')

                    ## Get rid of (F) and conver to float on series
                    # site_test_data = pd.to_numeric(site_test_data_df.iloc[:, i + 12], errors='coerce').to_numpy()
                    # Series.dropna() can remove NaN, but slower than numpy.isnan
                    site_test_data = site_test_data[~np.isnan(site_test_data)]
                    site_test_data = site_test_data[~np.isinf(site_test_data)]
                    # Add loop data in analysis report
                    if print_data: #'_LOOP' in self.file_path.upper():
                        summary_results.append([test_list[i][0]] + Backend.site_array(
                            site_test_data, minimum, maximum, j, units) + site_test_data.tolist())
                    else:
                        summary_results.append([test_list[i][0]] + Backend.site_array(
                            site_test_data, minimum, maximum, j, units))
            self.progress_bar.setValue(20 + int(i / len(test_list) * 50))
        test_names = []

        for i in range(0, len(test_list)):
            # add for split multi-site
            if merge_sites or output_them_both:
                test_names.append(test_list[i][1])
            if (not merge_sites) or output_them_both:
                for j in range(0, len(sdr_parse)):
                    test_names.append(test_list[i][1])

            self.progress_bar.setValue(70 + int(i / len(test_list) * 10))

        if print_data: #'_LOOP' in self.file_path.upper():
            # 获取最大子列表的长度
            max_length = max(len(sublist) for sublist in summary_results)
            for i in range(0, max_length - 16):
                parameters += ['LOOP' + str(i)]

        table = pd.DataFrame(
            summary_results, columns=parameters, index=test_names)

        self.progress_bar.setValue(80)

        return table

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

            self.threaded_task = PdfWriterThread(file_path=self.file_path, all_data=self.df_csv,
                                                 ptr_data=self.test_info_list,
                                                 number_of_sites=self.number_of_sites,
                                                 selected_tests=self.selected_tests, limits_toggled=self.limits_toggled,
                                                 list_of_test_numbers=self.list_of_test_numbers,
                                                 site_list=self.sdr_parse, group_by_file=self.group_toggled)

            self.threaded_task.notify_progress_bar.connect(self.on_progress)
            self.threaded_task.notify_status_text.connect(self.on_update_text)
            self._start_task(
                self.threaded_task,
                [self.generate_pdf_button, self.select_test_menu, self.limit_toggle],
                show_complete_popup=False)
        else:
            self.status_text.setText('Please select a file')

    def plot_list_of_tests_on_one_figure(self):
        self.selected_tests = self.select_test_menu.Selectlist()
        if not self.selected_tests:
            self.status_text.setText('Please select at least one test!')
            return

        site_test_data_dic = {}
        for site in self.sdr_parse:
            site_test_data_dic[str(site)] = self.df_csv[self.df_csv.SITE_NUM == site]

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
            for site_index, site in enumerate(self.sdr_parse):
                site_test_data = site_test_data_dic[str(site)][selected_test].to_numpy('float64')
                values = site_test_data[~np.isnan(site_test_data)].tolist()
                label = str(site) + ' - ' + test_label + unit_suffix
                ax.plot(range(len(values)), values,
                        marker=marker_list[site_index % len(marker_list)],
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

    def restore_menu(self):
        self.generate_pdf_button.setEnabled(True)
        self.select_test_menu.setEnabled(True)
        self.limit_toggle.setEnabled(True)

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
        index = self.sourceModel().index(source_row, 0, source_parent)
        value = str(index.data(Qt.ItemDataRole.DisplayRole) or '')
        if self._filter_regex is not None:
            return self._filter_regex.search(value) is not None
        return self._filter_text.lower() in value.lower()


class ComboCheckBox(QComboBox):
    """Searchable multi-select combo box backed by a persistent item model."""

    popupAboutToBeShown = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.items = ['ALL DATA']
        self.Selectedrow_num = 0
        self._updating = False

        self._model = QStandardItemModel(self)
        self._proxy = _ComboFilterProxyModel(self)
        self._proxy.setSourceModel(self._model)

        self.qLineEdit = QLineEdit(self)
        self.qLineEdit.setPlaceholderText('Select tests...')
        self.qLineEdit.setReadOnly(True)
        self.setEditable(True)
        self.setLineEdit(self.qLineEdit)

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
        self._list_view.setUniformItemSizes(True)
        layout.addWidget(self._list_view, 1)

        self._popup = popup
        self.search_line_edit.textChanged.connect(self._apply_filter)
        self._select_all_button.clicked.connect(self.select_all)
        self._select_filtered_button.clicked.connect(self.select_filtered)
        self._clear_button.clicked.connect(self.clear)
        popup.installEventFilter(self)

    def eventFilter(self, watched, event):
        if (watched is self._popup
                and event.type() == QEvent.Type.KeyPress
                and event.key() == Qt.Key.Key_Escape):
            self.hidePopup()
            return True
        return super().eventFilter(watched, event)

    def loadItems(self, items):
        self._popup.hide()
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
        if self._popup.isVisible():
            self.hidePopup()
            return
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
            self._popup.hide()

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
    nice = Application()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
