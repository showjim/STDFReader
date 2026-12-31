# -*- coding:utf-8 -*-
"""Headless GUI smoke test for the PySide6 migration.

Run with:
    QT_QPA_PLATFORM=offscreen EXPECTED_QT_PLATFORM=offscreen python tests/gui_smoke.py
"""
import contextlib
import csv
import logging
import os
import subprocess
import sys
import tempfile
import threading
import time

from PySide6.QtCore import Qt, QSize, QRect, QUrl, QMimeData, QPoint
from PySide6.QtGui import QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QStyle, QStyleOptionViewItem

from stdf_reader import Threads, gui


def wait_until(app, predicate, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    app.processEvents()
    return predicate()


@contextlib.contextmanager
def patched_attr(obj, name, value):
    saved = getattr(obj, name)
    setattr(obj, name, value)
    try:
        yield
    finally:
        setattr(obj, name, saved)


def same_path(left, right):
    """Compare filesystem paths independent of separator style/case."""
    return (os.path.normcase(os.path.normpath(os.path.abspath(left)))
            == os.path.normcase(os.path.normpath(os.path.abspath(right))))


class FakeSignal:
    def __init__(self):
        self.slots = []

    def connect(self, slot):
        self.slots.append(slot)

    def emit(self, *args):
        for slot in list(self.slots):
            slot(*args)


class FakeQSettings:
    """In-memory QSettings stand-in so tests never touch user preferences."""

    store = {}
    writes = []

    def __init__(self, organization, application):
        self.organization = organization
        self.application = application

    def value(self, key, default=None):
        return FakeQSettings.store.get(key, default)

    def setValue(self, key, value):
        FakeQSettings.store[key] = value
        FakeQSettings.writes.append((key, value))

    def sync(self):
        pass


class FakeThread:
    """Signal-compatible stand-in for QThread tasks in synchronous tests."""

    def __init__(self, *args, **kwargs):
        self.notify_progress_bar = FakeSignal()
        self.notify_status_text = FakeSignal()
        self.notify_done = FakeSignal()
        self.notify_error = FakeSignal()
        self.finished = FakeSignal()
        self.output_path = None
        self.started = False
        self.deleted = False
        self.interrupted = False

    def start(self):
        self.started = True

    def deleteLater(self):
        self.deleted = True

    def requestInterruption(self):
        self.interrupted = True

    def isInterruptionRequested(self):
        return self.interrupted


def write_synthetic_csv(path, n_parts=4, sites=(0, 1),
                        tests=(("1000", "VDD", "5.5", "4.5", "V"),
                               ("1001", "IDD", "2.0", "0.0", "A"))):
    meta = ["FILE_NAM", "TESTER_NAM", "START_T", "PGM_NAM", "JOB_NAM",
            "LOT_ID", "WAFER_ID", "SITE_NUM", "X_COORD", "Y_COORD",
            "PART_ID", "RC", "HARD_BIN", "SOFT_BIN", "BIN_DESC", "TEST_T"]
    with open(path, "w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow([""] * 16 + [t[1] for t in tests])
        writer.writerow([""] * 16 + [t[2] for t in tests])
        writer.writerow([""] * 16 + [t[3] for t in tests])
        writer.writerow([""] * 16 + [t[4] for t in tests])
        writer.writerow(meta + [t[0] for t in tests])
        for part in range(n_parts):
            site = sites[part % len(sites)]
            values = []
            for ti, _ in enumerate(tests):
                values.append(round(1.0 + ti * 0.5 + part * 0.1, 3))
            row = ["synth.stdf", "tester", "2026/01/01-00:00:00", "pgm",
                   "job", "LOT1", "WAFER1", site, part % 3, part // 3,
                   part + 1, "First", 1, 1, "PASS", 0.0] + values
            writer.writerow(row)


def test_p0_output_stem():
    assert hasattr(gui, "_output_stem"), "gui._output_stem is missing"
    assert gui._output_stem("/tmp/run_csv_log.csv") == "/tmp/run"
    assert gui._output_stem("/tmp/run_CSV_LOG.CSV") == "/tmp/run"
    assert gui._output_stem("/tmp/a.csv") == "/tmp/a"
    assert gui._output_stem("/tmp/noext") == "/tmp/noext"


def test_p0_thread_signals_and_errors():
    for cls in (Threads.PdfWriterThread, Threads.CsvParseThread,
                Threads.XlsxParseThread, Threads.SingleRecParseThread,
                Threads.DiagParseThread):
        assert hasattr(cls, "notify_error"), f"{cls.__name__} missing notify_error"
        assert hasattr(cls, "notify_done"), f"{cls.__name__} missing notify_done"

    saved_level = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        # Empty CSV path list must not crash the worker.
        empty_csv = Threads.CsvParseThread([])
        empty_status, empty_errors = [], []
        empty_csv.notify_status_text.connect(empty_status.append)
        empty_csv.notify_error.connect(empty_errors.append)
        empty_csv.run()
        assert any("Please select a file" in m for m in empty_status), empty_status

        # A conversion exception is reported through notify_error, never notify_done.
        def _boom(*args, **kwargs):
            raise RuntimeError("boom")

        saved_to_csv = Threads.FileReaders.to_csv
        Threads.FileReaders.to_csv = staticmethod(_boom)
        try:
            err_thread = Threads.CsvParseThread(["sample.stdf"])
            errors, dones = [], []
            err_thread.notify_error.connect(errors.append)
            err_thread.notify_done.connect(dones.append)
            err_thread.run()
            assert errors and "boom" in errors[0], errors
            assert dones == [], dones
        finally:
            Threads.FileReaders.to_csv = saved_to_csv

        # PDF writer refuses empty selection with an error signal.
        pdf_thread = Threads.PdfWriterThread(
            file_path="/tmp/out", all_data=None, ptr_data=[],
            number_of_sites=0, selected_tests=[], limits_toggled=False,
            list_of_test_numbers=[], site_list=[], group_by_file=False)
        pdf_errors, pdf_dones = [], []
        pdf_thread.notify_error.connect(pdf_errors.append)
        pdf_thread.notify_done.connect(pdf_dones.append)
        pdf_thread.run()
        assert pdf_errors, "empty PDF selection should emit notify_error"
        assert pdf_dones == [], pdf_dones

        # PermissionError retry path is bounded and interruptible.
        assert hasattr(Threads.PdfWriterThread, "_write_with_retry"), \
            "PdfWriterThread._write_with_retry is missing"

        class LockedPdf:
            attempts = 0

            def write(self, path):
                LockedPdf.attempts += 1
                raise PermissionError("locked")

        saved_retries = Threads.PDF_WRITE_MAX_RETRIES
        saved_sleep = Threads.time.sleep
        Threads.PDF_WRITE_MAX_RETRIES = 2
        Threads.time.sleep = lambda seconds: None
        try:
            retry_thread = Threads.PdfWriterThread(
                file_path="/tmp/out", all_data=None, ptr_data=[],
                number_of_sites=0, selected_tests=[], limits_toggled=False,
                list_of_test_numbers=[], site_list=[], group_by_file=False)
            retry_errors = []
            retry_thread.notify_error.connect(retry_errors.append)
            assert retry_thread._write_with_retry(LockedPdf(), "/tmp/out.pdf") is False
            assert LockedPdf.attempts == 2, LockedPdf.attempts
            assert retry_errors and "locked" in retry_errors[0], retry_errors
        finally:
            Threads.PDF_WRITE_MAX_RETRIES = saved_retries
            Threads.time.sleep = saved_sleep

        # An active retry loop must stop promptly when interrupted.
        started = threading.Event()

        class ActiveLockedPdf:
            attempts = 0

            def write(self, path):
                ActiveLockedPdf.attempts += 1
                started.set()
                raise PermissionError("locked")

        class RetryTestThread(Threads.PdfWriterThread):
            def __init__(self, pdf):
                super().__init__(
                    file_path="/tmp/out", all_data=None, ptr_data=[],
                    number_of_sites=0, selected_tests=[], limits_toggled=False,
                    list_of_test_numbers=[], site_list=[], group_by_file=False)
                self.pdf = pdf
                self.result = None

            def run(self):
                self.result = self._write_with_retry(self.pdf, "/tmp/out.pdf")

        saved_retries = Threads.PDF_WRITE_MAX_RETRIES
        saved_interval = Threads.PDF_WRITE_RETRY_INTERVAL
        Threads.PDF_WRITE_MAX_RETRIES = 100
        Threads.PDF_WRITE_RETRY_INTERVAL = 0.01
        try:
            interrupted = RetryTestThread(ActiveLockedPdf())
            interrupted_errors = []
            interrupted.notify_error.connect(interrupted_errors.append)
            interrupted.start()
            assert started.wait(2), "PDF writer never attempted a write"
            interrupted.requestInterruption()
            assert interrupted.wait(2000), "PDF writer did not stop after interruption"
            assert interrupted.result is False, interrupted.result
            assert ActiveLockedPdf.attempts < 100, ActiveLockedPdf.attempts
            assert interrupted_errors == [], interrupted_errors
        finally:
            Threads.PDF_WRITE_MAX_RETRIES = saved_retries
            Threads.PDF_WRITE_RETRY_INTERVAL = saved_interval
    finally:
        logging.disable(saved_level)


def test_p0_task_helper_and_layout_rebuild(window):
    assert hasattr(window, "_start_task"), "Application._start_task is missing"

    button = gui.QPushButton("task")
    button.setEnabled(True)
    task = FakeThread()
    popups = []
    saved_information = gui.QMessageBox.information
    gui.QMessageBox.information = staticmethod(
        lambda *args, **kwargs: popups.append(args))
    try:
        window._start_task(task, [button])
        assert not button.isEnabled(), "widgets must stay disabled while task runs"
        assert task in window._active_threads
        task.notify_done.emit("fake done")
        task.finished.emit()
        assert button.isEnabled(), "widgets must be re-enabled when task finishes"
        assert task not in window._active_threads
        assert task.deleted
        assert window.progress_bar.maximum() == 100
        assert window.progress_bar.value() == 100
        assert popups, "successful parse task should show completion popup"

        error_button = gui.QPushButton("task-error")
        error_task = FakeThread()
        criticals = []
        popups.clear()
        saved_critical = gui.QMessageBox.critical
        gui.QMessageBox.critical = staticmethod(
            lambda *args, **kwargs: criticals.append(args))
        try:
            window._start_task(error_task, [error_button])
            error_task.notify_error.emit("kaboom")
            error_task.finished.emit()
            assert criticals, "task error must show critical dialog"
            assert "kaboom" in " ".join(str(x) for x in criticals[0])
            assert error_button.isEnabled()
            assert error_task not in window._active_threads
            assert not popups, "failed task must not show completion popup"
        finally:
            gui.QMessageBox.critical = saved_critical
    finally:
        gui.QMessageBox.information = saved_information

    # plot_list_of_tests must not rebuild the central widget (B1).
    saved_pdf_cls = gui.PdfWriterThread
    saved_select = window.select_test_menu.Selectlist
    window.file_selected = True
    window.select_test_menu.Selectlist = lambda: ["1000 - VDD"]
    central = window.centralWidget()
    gui.PdfWriterThread = FakeThread
    try:
        window.plot_list_of_tests()
        assert window.centralWidget() is central, \
            "plot_list_of_tests rebuilt the main window"
        assert not window.generate_pdf_button.isEnabled()
        assert not window.select_test_menu.isEnabled()
        window.threaded_task.notify_done.emit("done")
        window.threaded_task.finished.emit()
        assert window.generate_pdf_button.isEnabled()
        assert window.select_test_menu.isEnabled()
    finally:
        gui.PdfWriterThread = saved_pdf_cls
        window.select_test_menu.Selectlist = saved_select
        window.file_selected = False

    # Empty selection is intercepted before starting a PDF worker.
    saved_pdf_cls = gui.PdfWriterThread
    saved_select = window.select_test_menu.Selectlist
    window.file_selected = True
    window.select_test_menu.Selectlist = lambda: []
    popups.clear()
    saved_information = gui.QMessageBox.information
    gui.QMessageBox.information = staticmethod(
        lambda *args, **kwargs: popups.append(args))
    try:
        window.plot_list_of_tests()
        assert window.status_text.text() == "Please select at least one test!"
        assert popups, "empty PDF selection should inform the user"
    finally:
        gui.QMessageBox.information = saved_information
        gui.PdfWriterThread = saved_pdf_cls
        window.select_test_menu.Selectlist = saved_select
        window.file_selected = False


def test_p0_plot_boundaries(window):
    assert hasattr(window, "_start_task"), "Application._start_task is missing"
    saved_information = gui.QMessageBox.information
    gui.QMessageBox.information = staticmethod(lambda *args, **kwargs: None)
    try:
        window.plot_list_of_tests_on_one_figure()
        assert window.status_text.text() == "Please select at least one test!"
        assert gui.matplotlib.get_backend().lower() == "agg", \
            "empty selection must not switch matplotlib backend"

        one = window.select_s2s_test_menu.Selectlist
        window.select_s2s_test_menu.Selectlist = lambda: ["1000 - VDD"]
        window.select_s2s_test_menu.setEnabled(True)
        window.generate_heatmap_button.setEnabled(True)
        window.make_s2s_correlation_heatmap(gui.pd.DataFrame())
        assert window.status_text.text() == \
            "Please select at least 2 tests for Site2Site correlation!"
        assert window.select_s2s_test_menu.isEnabled()
        assert window.generate_heatmap_button.isEnabled()
        window.select_s2s_test_menu.Selectlist = one
    finally:
        gui.QMessageBox.information = saved_information


def test_p0_my_except_hook():
    criticals = []
    saved_critical = gui.QMessageBox.critical
    saved_single = gui.QTimer.singleShot
    gui.QMessageBox.critical = staticmethod(
        lambda *args, **kwargs: criticals.append(args))
    gui.QTimer.singleShot = staticmethod(lambda ms, cb: cb())
    saved_level = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        gui.MyExceptHook.handle_exception(RuntimeError, RuntimeError("kaboom"), None)
        assert criticals, "exception hook must show an error dialog"
        text = " ".join(str(x) for x in criticals[0])
        assert "kaboom" in text, text
        assert "app.log" in text, text
    finally:
        logging.disable(saved_level)
        gui.QMessageBox.critical = saved_critical
        gui.QTimer.singleShot = saved_single


def test_p0_dialog_cancel(window):
    # Every file dialog handler must short-circuit when the user cancels.
    def _no_thread(*args, **kwargs):
        raise AssertionError("worker thread must not be created on cancel")

    with patched_attr(gui, "CsvParseThread", _no_thread), \
         patched_attr(gui, "XlsxParseThread", _no_thread), \
         patched_attr(gui, "SingleRecParseThread", _no_thread), \
         patched_attr(gui, "DiagParseThread", _no_thread), \
         patched_attr(gui.QFileDialog, "getOpenFileNames",
                      staticmethod(lambda *a, **k: ([], ""))), \
         patched_attr(gui.QFileDialog, "getOpenFileName",
                      staticmethod(lambda *a, **k: ("", ""))):
        for handler in (window.open_parsing_dialog_csv,
                        window.open_parsing_dialog_xlsx,
                        window.open_parsing_single_rec,
                        window.open_parsing_diagnosis_ascii):
            window.status_text.setText("")
            handler()
            assert window.status_text.text() == "Please select a file", \
                (handler.__name__, window.status_text.text())

    saved_transpose = gui.stdf_analysis.transpose_csv
    gui.stdf_analysis.transpose_csv = \
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("transpose must not run on cancel"))
    with patched_attr(gui.QFileDialog, "getOpenFileName",
                      staticmethod(lambda *a, **k: ("", ""))):
        try:
            window.status_text.setText("")
            window.make_csv_transpose()
            assert window.status_text.text() == "Please select a file"
        finally:
            gui.stdf_analysis.transpose_csv = saved_transpose
            window.transpose_csv_btn.setEnabled(True)


def test_p0_csv_load_and_paths(app, window):
    with tempfile.TemporaryDirectory() as tmpdir:
        csv_path = os.path.join(tmpdir, "sample_csv_log.csv")
        write_synthetic_csv(csv_path)

        window.file_paths = [csv_path]
        window.file_path = csv_path
        window.cherry_pick_toggle.setChecked(False)
        assert window.process_csv_file() is True, \
            "valid CSV should make process_csv_file return True"
        assert not window.df_csv.empty
        assert window.number_of_sites == 2

        popups = []
        with patched_attr(gui.QMessageBox, "information",
                          staticmethod(lambda *a, **k: popups.append(a))):
            window.file_paths = [csv_path, csv_path]
            window.cherry_pick_toggle.setChecked(True)
            window.selected_site_line_edit.setText("0, not-an-int")
            try:
                assert window.process_csv_file() is False, \
                    "invalid site list should return False"
                assert popups, "invalid site list should show an error message"
            finally:
                window.cherry_pick_toggle.setChecked(False)
                window.selected_site_line_edit.clear()

        # Failed load through open_text must not enable downstream actions.
        def _bad_load(*args, **kwargs):
            raise ValueError("bad csv")

        window.file_selected = False
        window.txt_upload_button.setEnabled(True)
        window.generate_pdf_button.setEnabled(False)
        window.select_test_menu.setEnabled(False)
        window.generate_summary_button.setEnabled(False)
        window.limit_toggle.setEnabled(False)
        window.group_toggle.setEnabled(False)
        window.plot_tests_button.setEnabled(False)
        window.generate_correlation_button.setEnabled(False)
        window.generate_correlation_button_s2s.setEnabled(False)
        window.select_s2s_test_menu.setEnabled(False)
        window.generate_heatmap_button.setEnabled(False)
        window.select_test_for_subcsv_menu.setEnabled(False)
        window.extract_subcsv.setEnabled(False)
        saved_level = logging.root.manager.disable
        logging.disable(logging.CRITICAL)
        try:
            with patched_attr(gui.stdf_analysis, "load_csv_data", _bad_load), \
                 patched_attr(gui.QFileDialog, "getOpenFileNames",
                              staticmethod(lambda *a, **k: ([csv_path], ""))), \
                 patched_attr(gui.QMessageBox, "information",
                              staticmethod(lambda *a, **k: popups.append(a))):
                window.open_text()
        finally:
            logging.disable(saved_level)
        assert window.file_selected is False
        assert window.txt_upload_button.isEnabled()
        assert not window.generate_pdf_button.isEnabled()
        assert not window.select_test_menu.isEnabled()
        assert window.progress_bar.value() == 0

        # Successful load through open_text wires up menus and buttons.
        popups.clear()
        with patched_attr(gui.QFileDialog, "getOpenFileNames",
                          staticmethod(lambda *a, **k: ([csv_path], ""))), \
             patched_attr(gui.QMessageBox, "information",
                          staticmethod(lambda *a, **k: popups.append(a))):
            window.open_text()
        assert window.file_selected is True
        assert window.generate_pdf_button.isEnabled()
        assert window.select_test_menu.isEnabled()
        assert window.list_of_test_numbers_string == ["1000 - VDD", "1001 - IDD"]

        # Output paths must work for both *_csv_log.csv and short names.
        captured = {}
        saved_analysis = gui.stdf_analysis.generate_analysis_report
        saved_corr = gui.stdf_analysis.generate_correlation_report
        saved_s2s = gui.stdf_analysis.generate_s2s_correlation_report
        saved_extract = gui.stdf_analysis.extract_sub_csv
        saved_select = window.select_test_for_subcsv_menu.Selectlist
        try:
            gui.stdf_analysis.generate_analysis_report = \
                lambda data, output_path=None, progress_cb=None: captured.setdefault(
                    "analysis", output_path)
            gui.stdf_analysis.generate_correlation_report = \
                lambda data, output_path=None, progress_cb=None: captured.setdefault(
                    "correlation", output_path)
            gui.stdf_analysis.generate_s2s_correlation_report = \
                lambda data, output_path=None, progress_cb=None: (
                    captured.setdefault("s2s", output_path),
                    gui.pd.DataFrame({"x": [1]}))[1]
            gui.stdf_analysis.extract_sub_csv = \
                lambda data, selected_tests, output_path=None: captured.setdefault(
                    "subcsv", output_path)

            window.file_path = os.path.join(tmpdir, "a.csv")
            window.generate_analysis_report()
            assert wait_until(app, lambda: not window._active_threads), \
                "analysis report task did not finish"
            window.generate_correlation_report()
            assert wait_until(app, lambda: not window._active_threads), \
                "correlation report task did not finish"
            saved_process = window.process_csv_file
            window.process_csv_file = \
                lambda: (_ for _ in ()).throw(
                    AssertionError("s2s report must not reload CSV"))
            try:
                window.generate_s2s_correlation_report()
                assert wait_until(app, lambda: not window._active_threads), \
                    "s2s report task did not finish"
            finally:
                window.process_csv_file = saved_process
            window.select_test_for_subcsv_menu.Selectlist = \
                lambda: ["1000 - VDD"]
            window.make_subcsv_for_chosen_tests()
        finally:
            gui.stdf_analysis.generate_analysis_report = saved_analysis
            gui.stdf_analysis.generate_correlation_report = saved_corr
            gui.stdf_analysis.generate_s2s_correlation_report = saved_s2s
            gui.stdf_analysis.extract_sub_csv = saved_extract
            window.select_test_for_subcsv_menu.Selectlist = saved_select

        assert captured["analysis"].startswith(
            os.path.join(tmpdir, "a_analysis_report_")), captured["analysis"]
        assert captured["correlation"].startswith(
            os.path.join(tmpdir, "a_correlation_report_")), captured["correlation"]
        assert captured["s2s"].startswith(
            os.path.join(tmpdir, "a_s2s_correlation_table")), captured["s2s"]
        assert captured["subcsv"] == os.path.join(tmpdir, "a_extract_tests.csv")

        # Restore a clean state for later checks.
        window.file_selected = False
        window.file_path = None
        window.file_paths = []
        window.df_csv = gui.pd.DataFrame()
        window.test_info_list = []
        window.list_of_test_numbers = []
        window.list_of_test_numbers_string = []
        window.tnumber_list = []
        window.tname_list = []
        window.sdr_parse = []
        window.number_of_sites = None
        window.last_output_path = None


def test_p1_layout_theme_and_controls(app, window):
    assert hasattr(gui, "APP_QSS"), "module-level APP_QSS is missing"
    assert "#F8FAFC" in gui.APP_QSS and "#2563EB" in gui.APP_QSS
    assert window.styleSheet() == gui.APP_QSS
    assert window.minimumSize() == QSize(820, 420), window.minimumSize()
    assert window.maximumWidth() > 820 and window.maximumHeight() > 420, \
        "window must be resizable, not fixed-size"
    assert window.width() >= 820 and window.height() >= 420
    assert abs(window.windowOpacity() - 1.0) < 1e-6
    assert window.window_title.font().family() != "Times"
    assert window.status_text.font().family() != "Times"
    assert window.window_title.objectName() == "windowTitle"
    assert window.progress_bar.isTextVisible()
    assert window.progress_bar.width() <= 220
    assert hasattr(window, "size_grip")
    assert hasattr(gui, "TitleBar"), "TitleBar class is missing"
    assert window.title_bar.height() == 36
    assert window.title_bar.isAncestorOf(window.button_about)
    assert not window.button_about.icon().isNull()
    assert "#F7D674" in window.button_about.styleSheet()
    assert "mousePressEvent" in gui.TitleBar.__dict__
    assert "mousePressEvent" not in gui.Application.__dict__, \
        "main window must not drag from everywhere"

    assert window.acceptDrops()
    assert window.selected_site_line_edit.placeholderText() == \
        "e.g. 0, 1 (one site per file)"
    assert window.selected_site_line_edit.text() == ""

    assert window.tabs.count() == 4
    assert [window.tabs.tabText(i) for i in range(4)] == [
        "Data Analysis", "Data Correlation", "Export / Extract", "Tools"]
    tooltip = window.tabs.tabToolTip(2).lower()
    assert "xlsx" in tooltip and "ascii" in tooltip, tooltip

    # About easter egg still works and its typo is fixed.
    popups = []
    saved_info = gui.QMessageBox.information
    gui.QMessageBox.information = staticmethod(
        lambda *a, **k: popups.append(a))
    try:
        window.button_about.click()
    finally:
        gui.QMessageBox.information = saved_info
    assert popups, "About button must trigger aboutecho"
    about_text = " ".join(str(x) for x in popups[0])
    assert "About" in about_text and "version" in about_text
    assert "verion" not in about_text

    # No action button/checkbox text may be truncated and nothing may spill
    # outside its tab page, both at the default and minimum window sizes.
    for width, height in ((860, 440), (820, 420)):
        window.resize(width, height)
        app.processEvents()
        for index in range(window.tabs.count()):
            window.tabs.setCurrentIndex(index)
            app.processEvents()
            page = window.tabs.currentWidget()
            for child in page.children():
                if isinstance(child, gui.QWidget) and child.isVisible():
                    rect = child.geometry()
                    assert rect.bottom() < page.height() and rect.right() < page.width(), \
                        (window.tabs.tabText(index), child, rect,
                         page.width(), page.height())
            widgets = (window.findChildren(gui.QPushButton)
                       + window.findChildren(gui.QCheckBox))
            for widget in widgets:
                if not widget.isVisible():
                    continue
                assert widget.width() + 1 >= widget.sizeHint().width(), \
                    (f"truncated {widget.text()!r}: width={widget.width()} "
                     f"hint={widget.sizeHint().width()}")
    window.resize(860, 440)
    app.processEvents()


def test_p1_func_thread_and_async_reports(app, window):
    assert hasattr(Threads, "FuncThread"), "Threads.FuncThread is missing"

    progress, done, errors = [], [], []
    def _work(cb):
        cb(10)
        cb(100)
        return "finished!"

    task = Threads.FuncThread(_work)
    task.notify_progress_bar.connect(progress.append)
    task.notify_done.connect(done.append)
    task.notify_error.connect(errors.append)
    task.run()
    assert progress == [10, 100], progress
    assert done == ["finished!"], done
    assert errors == [], errors

    saved_level = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        def _fail(cb):
            raise RuntimeError("func boom")

        fail_task = Threads.FuncThread(_fail)
        fail_errors, fail_done = [], []
        fail_task.notify_error.connect(fail_errors.append)
        fail_task.notify_done.connect(fail_done.append)
        fail_task.run()
        assert fail_errors and "func boom" in fail_errors[0], fail_errors
        assert fail_done == [], fail_done
    finally:
        logging.disable(saved_level)

    def _run_scenario(method, button, started, release, patchers, verify):
        button.setEnabled(True)
        released = False
        criticals = []
        try:
            with contextlib.ExitStack() as stack:
                for obj, name, value in patchers:
                    stack.enter_context(patched_attr(obj, name, value))
                stack.enter_context(patched_attr(
                    gui.QMessageBox, "critical",
                    staticmethod(lambda *a, **k: criticals.append(a))))
                method()
                assert started.wait(2), method.__name__ + " did not start in background"
                assert not button.isEnabled(), \
                    method.__name__ + " must keep its button disabled while running"
                release.set()
                released = True
                assert wait_until(app, lambda: not window._active_threads, 5), \
                    method.__name__ + " background task did not finish"
                app.processEvents()
                assert not criticals, (method.__name__, criticals)
                assert button.isEnabled(), \
                    method.__name__ + " must re-enable its button after finishing"
                verify()
        finally:
            if not released:
                release.set()

    # Analysis report
    started, release = threading.Event(), threading.Event()
    captured = {}
    def fake_analysis(data, output_path=None, progress_cb=None):
        captured["path"] = output_path
        started.set()
        assert release.wait(3)
        progress_cb(55)

    window.file_path = "/tmp/a.csv"
    def verify_analysis():
        assert captured["path"].startswith("/tmp/a_analysis_report_"), captured
        assert "written successfully" in window.status_text.text()
    _run_scenario(
        window.generate_analysis_report, window.generate_summary_button,
        started, release,
        [(gui.stdf_analysis, "generate_analysis_report", fake_analysis)],
        verify_analysis)

    # Correlation report
    started, release = threading.Event(), threading.Event()
    def fake_correlation(data, output_path=None, progress_cb=None):
        captured["correlation"] = output_path
        started.set()
        assert release.wait(3)
        progress_cb(100)

    window.file_path = "/tmp/a.csv"
    def verify_correlation():
        assert captured["correlation"].startswith("/tmp/a_correlation_report_"), captured
        assert "written successfully" in window.status_text.text()
    _run_scenario(
        window.generate_correlation_report, window.generate_correlation_button,
        started, release,
        [(gui.stdf_analysis, "generate_correlation_report", fake_correlation)],
        verify_correlation)

    # Site-to-site correlation report
    started, release = threading.Event(), threading.Event()
    def fake_s2s(data, output_path=None, progress_cb=None):
        captured["s2s"] = output_path
        started.set()
        assert release.wait(3)
        return gui.pd.DataFrame({"x": [1]})

    window.file_path = "/tmp/a.csv"
    window.select_s2s_test_menu.setEnabled(False)
    window.generate_heatmap_button.setEnabled(False)
    def verify_s2s():
        assert captured["s2s"].startswith("/tmp/a_s2s_correlation_table"), captured
        assert not window.s2s_correlation_report_df.empty
        assert window.select_s2s_test_menu.isEnabled()
        assert window.generate_heatmap_button.isEnabled()
        assert "written successfully" in window.status_text.text()
    _run_scenario(
        window.generate_s2s_correlation_report,
        window.generate_correlation_button_s2s,
        started, release,
        [(gui.stdf_analysis, "generate_s2s_correlation_report", fake_s2s)],
        verify_s2s)

    # Transpose CSV
    started, release = threading.Event(), threading.Event()
    def fake_transpose(path, output_path=None):
        captured["transpose"] = path
        started.set()
        assert release.wait(3)

    window.file_path = "/tmp/a.csv"
    def verify_transpose():
        assert captured["transpose"] == "/tmp/a.csv", captured
        assert window.status_text.text() == "Transposing CSV file, done."
        assert window.last_output_path == "/tmp/a.csv_transposed.csv"
    _run_scenario(
        window.make_csv_transpose, window.transpose_csv_btn,
        started, release,
        [(gui.QFileDialog, "getOpenFileName",
          staticmethod(lambda *a, **k: ("/tmp/a.csv", ""))),
         (gui.stdf_analysis, "transpose_csv", fake_transpose)],
        verify_transpose)

    window.file_path = None
    window.s2s_correlation_report_df = gui.pd.DataFrame()
    window.last_output_path = None


def test_p1_drag_drop_and_dataset_info(app, window):
    with tempfile.TemporaryDirectory() as tmpdir:
        csv_path = os.path.join(tmpdir, "drag_sample_csv_log.csv")
        write_synthetic_csv(csv_path)
        assert window._load_csv_files([csv_path]) is True
        assert window.file_selected is True
        info = window.dataset_info_label.text()
        assert os.path.basename(csv_path) in info, info
        assert "4 parts" in info and "2 sites" in info and "2 tests" in info, info
        assert window.open_output_folder_button.isEnabled()

        opened = []
        saved_open = gui.QDesktopServices.openUrl
        gui.QDesktopServices.openUrl = staticmethod(
            lambda url: opened.append(url))
        try:
            window._open_output_folder()
            assert opened and same_path(opened[-1].toLocalFile(), tmpdir), opened
            window.last_output_path = os.path.join(tmpdir, "out", "report.xlsx")
            window._open_output_folder()
            assert same_path(
                opened[-1].toLocalFile(), os.path.join(tmpdir, "out")), opened
        finally:
            gui.QDesktopServices.openUrl = saved_open
            window.last_output_path = None

        csv_path2 = os.path.join(tmpdir, "second_csv_log.csv")
        write_synthetic_csv(csv_path2)
        assert window._load_csv_files([csv_path, csv_path2]) is True
        info = window.dataset_info_label.text()
        assert "(+1 more)" in info, info
        assert "8 parts" in info, info

        saved_level = logging.root.manager.disable
        logging.disable(logging.CRITICAL)
        failure_popups = []
        try:
            with patched_attr(gui.stdf_analysis, "load_csv_data",
                              lambda *a, **k: (_ for _ in ()).throw(
                                  ValueError("bad load"))), \
                 patched_attr(gui.QMessageBox, "information",
                              staticmethod(
                                  lambda *a, **k: failure_popups.append(a))):
                assert window._load_csv_files([csv_path]) is False
        finally:
            logging.disable(saved_level)
        assert failure_popups, "failed load should inform the user"
        assert window.dataset_info_label.text() == \
            "No CSV loaded — drop .stdf or .csv files anywhere"
        assert not window.open_output_folder_button.isEnabled()

        calls = []
        window._parse_stdf_to_csv = \
            lambda paths: calls.append(("stdf", list(paths)))
        window._load_csv_files = \
            lambda paths: calls.append(("csv", list(paths)))
        try:
            window._handle_dropped_paths(["/tmp/a.stdf", "/tmp/b.stdf.gz"])
            assert calls[-1] == ("stdf", ["/tmp/a.stdf", "/tmp/b.stdf.gz"]), calls
            window._handle_dropped_paths(["/tmp/a.csv"])
            assert calls[-1] == ("csv", ["/tmp/a.csv"]), calls
            window._handle_dropped_paths(["/tmp/a.stdf", "/tmp/a.csv"])
            assert len(calls) == 2, calls
            assert "Unsupported" in window.status_text.text()

            mime = QMimeData()
            mime.setUrls([QUrl.fromLocalFile("/tmp/drop.stdf")])

            class _DropEvent:
                def __init__(self, mime_data):
                    self._mime = mime_data
                    self.accepted = False
                    self.ignored = False

                def mimeData(self):
                    return self._mime

                def acceptProposedAction(self):
                    self.accepted = True

                def ignore(self):
                    self.ignored = True

            enter = _DropEvent(mime)
            window.dragEnterEvent(enter)
            assert enter.accepted
            drop = _DropEvent(mime)
            window.dropEvent(drop)
            assert drop.accepted
            assert calls[-1] == ("stdf", ["/tmp/drop.stdf"]), calls
        finally:
            del window._parse_stdf_to_csv
            del window._load_csv_files

        saved_csv_cls = gui.CsvParseThread
        saved_information = gui.QMessageBox.information
        gui.CsvParseThread = FakeThread
        gui.QMessageBox.information = staticmethod(lambda *a, **k: None)
        try:
            window.stdf_upload_button.setEnabled(True)
            window._parse_stdf_to_csv(["/tmp/a.stdf"])
            task = window.threaded_csv_parser
            assert isinstance(task, FakeThread) and task.started
            assert not window.stdf_upload_button.isEnabled()
            task.notify_done.emit("ok")
            task.finished.emit()
            assert window.stdf_upload_button.isEnabled()
            assert window.progress_bar.value() == 100
        finally:
            gui.CsvParseThread = saved_csv_cls
            gui.QMessageBox.information = saved_information

        # Restore clean state.
        window.file_selected = False
        window.file_path = None
        window.file_paths = []
        window.df_csv = gui.pd.DataFrame()
        window.test_info_list = []
        window.list_of_test_numbers = []
        window.list_of_test_numbers_string = []
        window.tnumber_list = []
        window.tname_list = []
        window.sdr_parse = []
        window.number_of_sites = None
        window.last_output_path = None
        window._update_dataset_info()


def test_p2_combo_checkbox(app):
    combo = gui.ComboCheckBox()
    assert hasattr(combo, "search_line_edit"), "popup search box is missing"
    assert hasattr(combo, "_model") and hasattr(combo, "_proxy")
    assert not hasattr(combo, "qCheckBox"), "legacy qCheckBox list should be gone"
    assert combo.qLineEdit.placeholderText() == "Select tests..."
    combo.loadItems(["T1", "T2", "1001 - VDD - core", "T3"])
    assert combo.Selectlist() == []
    assert combo.qLineEdit.text() == ""
    model = combo._model
    proxy = combo._proxy
    list_view = combo._list_view
    popup = combo._popup
    assert model.rowCount() == 5  # ALL DATA + 4 tests
    assert model.item(0).text() == "ALL DATA"
    assert model.item(1).flags() & Qt.ItemFlag.ItemIsUserCheckable

    # showPopup must not rebuild model or widgets.
    combo.showPopup()
    assert combo._popup.isVisible()
    assert combo._model is model and combo._proxy is proxy
    assert combo._list_view is list_view and combo._popup is popup

    # Select all -> ALL DATA.
    combo._select_all_button.click()
    assert combo.Selectlist() == ["T1", "T2", "1001 - VDD - core", "T3"]
    assert combo.qLineEdit.text() == "ALL DATA"
    assert model.item(0).checkState() == Qt.CheckState.Checked

    # Partial selection: multi text, partial ALL state.
    model.item(1).setCheckState(Qt.CheckState.Unchecked)
    assert combo.Selectlist() == ["T2", "1001 - VDD - core", "T3"]
    text = combo.qLineEdit.text()
    assert text.startswith("3 tests selected:"), text
    assert "T2" in text and "1001 - VDD - core" in text, text
    assert model.item(0).checkState() == Qt.CheckState.PartiallyChecked
    model.item(3).setCheckState(Qt.CheckState.Unchecked)
    model.item(4).setCheckState(Qt.CheckState.Unchecked)
    assert combo.Selectlist() == ["T2"]
    assert combo.qLineEdit.text() == "T2"
    assert model.item(0).checkState() == Qt.CheckState.PartiallyChecked

    # Clear button and public clear().
    combo._clear_button.click()
    assert combo.Selectlist() == []
    assert combo.qLineEdit.text() == ""
    assert model.item(0).checkState() == Qt.CheckState.Unchecked
    combo._select_all_button.click()
    combo.clear()
    assert combo.Selectlist() == []
    assert combo.qLineEdit.text() == ""

    # Search filter: substring anywhere, case-insensitive; regex; invalid fallback.
    combo.search_line_edit.setText("vdd")
    assert proxy.rowCount() == 1, proxy.rowCount()
    assert proxy.index(0, 0).data() == "1001 - VDD - core"
    combo.search_line_edit.setText("T[12]")
    assert proxy.rowCount() == 2, proxy.rowCount()
    combo.search_line_edit.setText("[")
    assert proxy.rowCount() == 0, proxy.rowCount()
    combo.search_line_edit.setText("t1")
    assert proxy.rowCount() == 1, proxy.rowCount()
    assert proxy.index(0, 0).data() == "T1"
    combo._select_filtered_button.click()
    assert combo.Selectlist() == ["T1"], combo.Selectlist()
    combo.hidePopup()
    assert not combo._popup.isVisible()

    # Selection resets on loadItems; 5,000 items open without rebuilding.
    combo.loadItems(["A", "B"])
    assert combo.Selectlist() == []
    assert combo.qLineEdit.text() == ""
    assert model.rowCount() == 3

    big_items = [f"{1000 + i} - TEST{i}" for i in range(5000)]
    start = time.perf_counter()
    combo.loadItems(big_items)
    combo.showPopup()
    elapsed = time.perf_counter() - start
    assert combo._model is model and combo._proxy is proxy
    assert combo._popup is popup and combo._list_view is list_view
    assert proxy.rowCount() == 5001, proxy.rowCount()
    assert elapsed < 1.5, f"5000-item popup took {elapsed:.3f}s"
    combo.hidePopup()


def test_p2_plot_dialog_and_plots(app, window):
    assert hasattr(gui, "PlotDialog"), "PlotDialog is missing"
    from matplotlib.figure import Figure

    fig1 = Figure(figsize=(3, 2))
    fig1.add_subplot(111).plot([1, 2, 3])
    fig2 = Figure(figsize=(3, 2))
    fig2.add_subplot(111).plot([3, 2, 1])
    dialog = gui.PlotDialog(
        [("2D Correlogram", fig1), ("3D Site Trending", fig2)], window)
    assert dialog.tabs.count() == 2
    assert [dialog.tabs.tabText(i) for i in range(2)] == [
        "2D Correlogram", "3D Site Trending"]
    assert not dialog.isModal()
    assert dialog.testAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    dialog.show()
    app.processEvents()
    assert gui.matplotlib.get_backend().lower() == "agg"
    dialog.close()
    app.processEvents()
    assert gui.matplotlib.get_backend().lower() == "agg"

    with tempfile.TemporaryDirectory() as tmpdir:
        csv_path = os.path.join(tmpdir, "plot_csv_log.csv")
        write_synthetic_csv(csv_path)
        assert window._load_csv_files([csv_path]) is True
        saved_select = window.select_test_menu.Selectlist
        saved_s2s_select = window.select_s2s_test_menu.Selectlist
        saved_use = gui.matplotlib.use
        import matplotlib.pyplot as plt
        saved_show = plt.show

        def _forbidden(*args, **kwargs):
            raise AssertionError(
                "plotting must not call matplotlib.use() or pyplot.show()")

        gui.matplotlib.use = _forbidden
        plt.show = _forbidden
        try:
            window.limits_toggled = True
            window.select_test_menu.Selectlist = \
                lambda: ["1000 - VDD", "1001 - IDD"]
            window.plot_list_of_tests_on_one_figure()
            assert len(window._plot_dialogs) == 1, window._plot_dialogs
            trend_dialog = window._plot_dialogs[-1]
            assert len(trend_dialog.canvases) == 1
            ax = trend_dialog.canvases[0].figure.axes[0]
            assert ax.get_ylabel() == "Mixed Units", ax.get_ylabel()
            legend_labels = [t.get_text() for t in ax.get_legend().get_texts()]
            assert any("[V]" in label for label in legend_labels), legend_labels
            assert any("[A]" in label for label in legend_labels), legend_labels

            window.select_test_menu.Selectlist = lambda: ["1000 - VDD"]
            window.limits_toggled = True
            window.plot_list_of_tests_on_one_figure()
            assert len(window._plot_dialogs) == 2, window._plot_dialogs
            single_dialog = window._plot_dialogs[-1]
            ax_single = single_dialog.canvases[0].figure.axes[0]
            assert ax_single.get_ylabel() == "V", ax_single.get_ylabel()
            single_labels = [
                t.get_text() for t in ax_single.get_legend().get_texts()]
            assert "Low Limit" in single_labels, single_labels
            assert "High Limit" in single_labels, single_labels

            for open_dialog in list(window._plot_dialogs):
                open_dialog.close()
            app.processEvents()
            assert window._plot_dialogs == [], window._plot_dialogs

            s2s_df = gui.pd.DataFrame(
                {"LowLimit": [0.0, 0.0], "HiLimit": [1.0, 1.0],
                 "Mean(site0)": [1.0, 2.0], "Mean(site1)": [1.1, 2.1],
                 "Mean Delta(Max - Min)": [0.1, 0.1],
                 "Mean Delta OVer Limit": [0.1, 0.1]},
                index=["VDD - core", "IDD - core"])
            window.select_s2s_test_menu.Selectlist = \
                lambda: ["1000 - VDD - core", "1001 - IDD - core"]
            window.select_s2s_test_menu.setEnabled(True)
            window.generate_heatmap_button.setEnabled(True)
            window.make_s2s_correlation_heatmap(s2s_df)
            assert len(window._plot_dialogs) == 1, window._plot_dialogs
            s2s_dialog = window._plot_dialogs[-1]
            assert s2s_dialog.tabs.count() == 2
            assert [s2s_dialog.tabs.tabText(i) for i in range(2)] == [
                "2D Correlogram", "3D Site Trending"]
            assert window.select_s2s_test_menu.isEnabled()
            assert window.generate_heatmap_button.isEnabled()
            s2s_dialog.close()
            app.processEvents()
            assert window._plot_dialogs == [], window._plot_dialogs
            assert gui.matplotlib.get_backend().lower() == "agg"
        finally:
            gui.matplotlib.use = saved_use
            plt.show = saved_show
            window.select_test_menu.Selectlist = saved_select
            window.select_s2s_test_menu.Selectlist = saved_s2s_select
            for open_dialog in list(window._plot_dialogs):
                open_dialog.close()
            app.processEvents()

        # Restore clean state.
        window.file_selected = False
        window.file_path = None
        window.file_paths = []
        window.df_csv = gui.pd.DataFrame()
        window.test_info_list = []
        window.list_of_test_numbers = []
        window.list_of_test_numbers_string = []
        window.tnumber_list = []
        window.tname_list = []
        window.sdr_parse = []
        window.number_of_sites = None
        window.last_output_path = None
        window._update_dataset_info()


def test_p3_qsettings_preferences(app, window):
    FakeQSettings.store.clear()
    FakeQSettings.writes.clear()
    saved_settings_cls = gui.QSettings
    gui.QSettings = FakeQSettings
    windows = []
    try:
        first = gui.Application()  # default restore_settings=True
        windows.append(first)
        assert isinstance(getattr(first, "_settings", None), FakeQSettings)
        first.resize(900, 520)
        first.move(60, 70)
        app.processEvents()
        first.limit_toggle.setChecked(False)
        first.ignore_TNUM_toggle.setChecked(True)
        first.output_one_file_toggle.setChecked(False)
        first.cherry_pick_toggle.setChecked(True)
        first._last_dir = "/tmp/stdf-last-dir"
        first.close()
        app.processEvents()

        assert "window/geometry" in FakeQSettings.store, FakeQSettings.store
        assert FakeQSettings.store["paths/last_dir"] == "/tmp/stdf-last-dir"
        assert FakeQSettings.store["toggles/limit"] is False
        assert FakeQSettings.store["toggles/ignore_tnum"] is True
        assert FakeQSettings.store["toggles/output_one_file"] is False
        assert FakeQSettings.store["toggles/cherry_pick"] is True

        second = gui.Application()
        windows.append(second)
        app.processEvents()
        assert second._settings is not None
        assert second.height() == 520, (second.width(), second.height())
        assert second.width() >= 820
        assert second.limit_toggle.isChecked() is False
        assert second.limits_toggled is False
        assert second.ignore_TNUM_toggle.isChecked() is True
        assert second.ignore_TNUM_toggled is True
        assert second.output_one_file_toggle.isChecked() is False
        assert second.output_one_file_toggled is False
        assert second.cherry_pick_toggle.isChecked() is True
        assert second.cherry_pick_toggled is True
        assert second.selected_site_line_edit.isEnabled() is True
        assert second._last_dir == "/tmp/stdf-last-dir"

        # File dialogs start in the last used directory.
        captured = {}
        saved_names = gui.QFileDialog.getOpenFileNames
        saved_name = gui.QFileDialog.getOpenFileName
        gui.QFileDialog.getOpenFileNames = staticmethod(
            lambda *a, **k: (captured.update(k) or ([], "")))
        gui.QFileDialog.getOpenFileName = staticmethod(
            lambda *a, **k: (captured.update(k) or ("", "")))
        try:
            second.open_text()
            assert captured.get("dir") == "/tmp/stdf-last-dir", captured
            captured.clear()
            second.open_parsing_dialog_xlsx()
            assert captured.get("dir") == "/tmp/stdf-last-dir", captured
        finally:
            gui.QFileDialog.getOpenFileNames = saved_names
            gui.QFileDialog.getOpenFileName = saved_name

        # Wrong/offscreen geometry is corrected back to a visible screen.
        assert hasattr(second, "_ensure_on_screen")
        second.setGeometry(-5000, -5000, 820, 420)
        second._ensure_on_screen()
        screen = gui.QApplication.primaryScreen().availableGeometry()
        assert screen.contains(second.frameGeometry().center()), \
            (screen, second.frameGeometry())

        # restore_settings=False neither reads nor writes preferences.
        writes_before = len(FakeQSettings.writes)
        isolated = gui.Application(restore_settings=False)
        windows.append(isolated)
        assert getattr(isolated, "_settings", None) is None
        isolated.close()
        app.processEvents()
        assert len(FakeQSettings.writes) == writes_before
    finally:
        for window_ in windows:
            window_.close()
        app.processEvents()
        gui.QSettings = saved_settings_cls
        FakeQSettings.store.clear()
        FakeQSettings.writes.clear()


def test_p3_cleanup_and_explicit_imports():
    source = open(gui.__file__, encoding="utf-8").read()
    assert "import *" not in source, "wildcard imports must be removed"
    assert "from pystdf.Writers" not in source
    assert "# --- Original code below" not in source
    dead_methods = [
        "open_parsing_dialog", "set_progress_bar_max", "restore_menu",
        "list_duplicates_of", "make_data_summary_report",
        "make_duplicate_num_report", "make_bin_summary", "make_wafer_map",
        "make_correlation_table", "make_wafer_map_cmp",
        "make_s2s_correlation_table", "get_summary_table",
    ]
    for name in dead_methods:
        assert not hasattr(gui.Application, name), f"dead method still present: {name}"
    for exported in ("QApplication", "Version", "matplotlib", "Application",
                     "ComboCheckBox", "PlotDialog", "QPushButton",
                     "QCheckBox", "QWidget", "QSettings", "QFileDialog",
                     "QMessageBox", "QDesktopServices"):
        assert hasattr(gui, exported), f"missing gui export: {exported}"


def test_final_close_during_active_tasks(app):
    FakeQSettings.store.clear()
    FakeQSettings.writes.clear()
    saved_settings_cls = gui.QSettings
    saved_information = gui.QMessageBox.information
    saved_critical = gui.QMessageBox.critical
    gui.QSettings = FakeQSettings
    gui.QMessageBox.information = staticmethod(lambda *a, **k: None)
    gui.QMessageBox.critical = staticmethod(lambda *a, **k: None)
    saved_retries = Threads.PDF_WRITE_MAX_RETRIES
    saved_interval = Threads.PDF_WRITE_RETRY_INTERVAL
    windows = []
    release = threading.Event()
    retry_task = None
    try:
        first = gui.Application()
        windows.append(first)
        started = threading.Event()

        def _work(cb):
            started.set()
            assert release.wait(5)
            cb(50)
            return "done"

        task = Threads.FuncThread(_work)
        task.notify_progress_bar.connect(first.on_progress)
        button = gui.QPushButton("busy")
        button.setEnabled(True)
        first._start_task(task, [button])
        assert started.wait(3), "background func did not start"
        FakeQSettings.writes.clear()
        assert first.close() is False, "close must wait for an active worker"
        assert getattr(first, "_close_pending", False) is True
        assert not first.isVisible()
        assert FakeQSettings.writes == [], \
            "preferences must only save after the worker stops"
        release.set()
        assert wait_until(
            app,
            lambda: not getattr(first, "_close_pending", False)
            and not first._active_threads, 5), "deferred close did not complete"
        app.processEvents()
        assert any(k == "window/geometry" for k, _ in FakeQSettings.writes), \
            FakeQSettings.writes

        initial_attempt = threading.Event()

        class _LockedPdf:
            def write(self, path):
                initial_attempt.set()
                raise PermissionError("locked")

        class _RetryThread(Threads.PdfWriterThread):
            def __init__(self, pdf):
                super().__init__(
                    file_path="/tmp/out", all_data=None, ptr_data=[],
                    number_of_sites=0, selected_tests=[], limits_toggled=False,
                    list_of_test_numbers=[], site_list=[], group_by_file=False)
                self.pdf = pdf
                self.result = None

            def run(self):
                self.result = self._write_with_retry(self.pdf, "/tmp/out.pdf")

        Threads.PDF_WRITE_MAX_RETRIES = 100
        Threads.PDF_WRITE_RETRY_INTERVAL = 0.01
        second = gui.Application()
        windows.append(second)
        retry_task = _RetryThread(_LockedPdf())
        retry_button = gui.QPushButton("retry")
        retry_button.setEnabled(True)
        second._start_task(retry_task, [retry_button])
        assert initial_attempt.wait(3), "PDF retry worker did not start"
        FakeQSettings.writes.clear()
        assert second.close() is False, "close must wait for PDF retry worker"
        assert getattr(second, "_close_pending", False) is True
        assert wait_until(
            app,
            lambda: not getattr(second, "_close_pending", False)
            and not second._active_threads, 5), "PDF retry close did not complete"
        app.processEvents()
        assert retry_task.result is False, retry_task.result
        assert any(k == "window/geometry" for k, _ in FakeQSettings.writes)
    finally:
        release.set()
        if retry_task is not None:
            try:
                retry_task.requestInterruption()
                retry_task.wait(2000)
            except RuntimeError:
                pass
        for window_ in windows:
            if getattr(window_, "_close_pending", False):
                window_._close_pending = False
            try:
                window_.close()
            except Exception:
                pass
        app.processEvents()
        Threads.PDF_WRITE_MAX_RETRIES = saved_retries
        Threads.PDF_WRITE_RETRY_INTERVAL = saved_interval
        gui.QMessageBox.information = saved_information
        gui.QMessageBox.critical = saved_critical
        gui.QSettings = saved_settings_cls
        FakeQSettings.store.clear()
        FakeQSettings.writes.clear()


def test_final_clean_exit_subprocess():
    """Closing during an active worker must exit cleanly (no QThread abort)."""
    script = """
import sys, threading
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QPushButton
from stdf_reader import Threads, gui
app = gui.QApplication([])
w = gui.Application(restore_settings=False)
started = threading.Event()
release = threading.Event()
def work(cb):
    started.set()
    release.wait(5)
    return 'done'
def start_work():
    task = Threads.FuncThread(work)
    task.notify_progress_bar.connect(w.on_progress)
    btn = QPushButton('busy')
    btn.setEnabled(True)
    w._start_task(task, [btn])
QTimer.singleShot(50, start_work)
QTimer.singleShot(150, w.close)
QTimer.singleShot(400, release.set)
QTimer.singleShot(5000, app.quit)
rc = app.exec()
print('RETURN_CODE', rc, 'PENDING', getattr(w, '_close_pending', None))
sys.exit(rc if not getattr(w, '_close_pending', False) else 2)
"""
    env = dict(os.environ)
    env.setdefault("QT_QPA_PLATFORM", "offscreen")
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc = subprocess.run(
        [sys.executable, "-c", script], cwd=root, env=env,
        capture_output=True, text=True, timeout=20)
    assert proc.returncode == 0, \
        (proc.returncode, proc.stdout, proc.stderr)
    assert "RETURN_CODE 0" in proc.stdout, proc.stdout


def test_final_combo_row_click(app):
    combo = gui.ComboCheckBox()
    combo.loadItems(["1001 - VDD", "1002 - IDD"])
    combo.showPopup()
    app.processEvents()
    try:
        view = combo._list_view
        row_rect = view.visualRect(combo._proxy.index(1, 0))
        assert row_rect.isValid() and not row_rect.isEmpty(), row_rect
        label_pos = QPoint(
            row_rect.left() + min(row_rect.width() - 4, 120),
            row_rect.center().y())
        QTest.mouseClick(
            view.viewport(), Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier, label_pos)
        app.processEvents()
        assert combo._model.item(1).checkState() == Qt.CheckState.Checked
        assert combo.Selectlist() == ["1001 - VDD"], combo.Selectlist()
        assert combo.qLineEdit.text() == "1001 - VDD"

        QTest.mouseClick(
            view.viewport(), Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier, label_pos)
        app.processEvents()
        assert combo.Selectlist() == [], combo.Selectlist()
        assert combo.qLineEdit.text() == ""

        all_rect = view.visualRect(combo._proxy.index(0, 0))
        all_pos = QPoint(
            all_rect.left() + min(all_rect.width() - 4, 100),
            all_rect.center().y())
        QTest.mouseClick(
            view.viewport(), Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier, all_pos)
        app.processEvents()
        assert combo.Selectlist() == ["1001 - VDD", "1002 - IDD"], \
            combo.Selectlist()
        assert combo.qLineEdit.text() == "ALL DATA"

        QTest.mouseClick(
            view.viewport(), Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier, all_pos)
        app.processEvents()
        assert combo.Selectlist() == [], combo.Selectlist()
    finally:
        combo.hidePopup()


def test_final_geometry_clamping(app, window):
    screen = gui.QApplication.primaryScreen().availableGeometry()
    try:
        window.setGeometry(-1100, -600, 3000, 2000)
        window._ensure_on_screen()
        app.processEvents()
        frame = window.frameGeometry()
        assert frame.top() >= screen.top(), (frame, screen)
        assert frame.left() >= screen.left(), (frame, screen)
        assert frame.width() <= max(screen.width(), window.minimumWidth()), \
            (frame, screen)
        assert frame.height() <= max(screen.height(), window.minimumHeight()), \
            (frame, screen)
        title_pos = window.title_bar.mapToGlobal(QPoint(0, 0))
        assert screen.contains(title_pos), (title_pos, screen, frame)

        window.setGeometry(-5000, -5000, 820, 420)
        window._ensure_on_screen()
        app.processEvents()
        frame = window.frameGeometry()
        title_pos = window.title_bar.mapToGlobal(QPoint(0, 0))
        assert frame.top() >= screen.top() and frame.left() >= screen.left(), \
            (frame, screen)
        assert screen.contains(title_pos), (title_pos, screen, frame)
    finally:
        window.resize(860, 440)
        window.center()
        app.processEvents()


def test_final_load_edge_cases(app, window):
    with tempfile.TemporaryDirectory() as tmpdir:
        upper_csv = os.path.join(tmpdir, "UPPER_CSV_LOG.CSV")
        write_synthetic_csv(upper_csv)
        popups = []
        saved_level = logging.root.manager.disable
        logging.disable(logging.CRITICAL)
        window.cherry_pick_toggle.setChecked(True)
        try:
            with patched_attr(
                    gui.stdf_analysis, "load_csv_data",
                    lambda *a, **k: (_ for _ in ()).throw(ValueError("bad"))), \
                 patched_attr(gui.QMessageBox, "information",
                              staticmethod(lambda *a, **k: popups.append(a))):
                assert window._load_csv_files([upper_csv]) is False
            assert window.file_selected is False
            assert window.selected_site_line_edit.isEnabled() is True
            assert window.test_info_list == []
            assert window.number_of_sites is None
            assert "failed" in window.status_text.text().lower(), \
                window.status_text.text()

            with patched_attr(gui.QMessageBox, "information",
                              staticmethod(lambda *a, **k: popups.append(a))):
                assert window._load_csv_files([upper_csv]) is True
            assert window.file_selected is True
            assert window.selected_site_line_edit.isEnabled() is True
            assert window.number_of_sites == 2
            assert window.test_info_list

            window.status_text.setText("")
            assert window._load_csv_files(
                [os.path.join(tmpdir, "bad.xlsx")]) is False
            assert window.file_selected is False
            assert "unsupported" in window.status_text.text().lower(), \
                window.status_text.text()
            assert window.test_info_list == []
            assert window.number_of_sites is None
            assert window.sdr_parse == []
            assert window.df_csv.empty

            window.cherry_pick_toggle.setChecked(False)
            for suffix in (".txt", ".std"):
                window.status_text.setText("")
                assert window._load_csv_files(
                    [os.path.join(tmpdir, "legacy" + suffix)]) is False
                assert "unsupported" in window.status_text.text().lower()
                assert window.file_selected is False
                assert not window.selected_site_line_edit.isEnabled()
        finally:
            logging.disable(saved_level)
            window.cherry_pick_toggle.setChecked(False)
            window.selected_site_line_edit.clear()
            window.file_selected = False
            window.file_path = None
            window.file_paths = []
            window.df_csv = gui.pd.DataFrame()
            window.test_info_list = []
            window.list_of_test_numbers = []
            window.list_of_test_numbers_string = []
            window.tnumber_list = []
            window.tname_list = []
            window.sdr_parse = []
            window.number_of_sites = None
            window.last_output_path = None
            window._update_dataset_info()


def test_final_single_rec_no_output(app, window):
    saved_rec = Threads.FileReaders.rec_to_csv
    Threads.FileReaders.rec_to_csv = staticmethod(lambda *a, **k: None)
    try:
        task = Threads.SingleRecParseThread("/tmp/none.stdf", "MIR")
        statuses, dones, errors = [], [], []
        task.notify_status_text.connect(statuses.append)
        task.notify_done.connect(dones.append)
        task.notify_error.connect(errors.append)
        task.run()
        assert any("No MIR records found" in s for s in statuses), statuses
        assert dones == [""], dones
        assert errors == [], errors
    finally:
        Threads.FileReaders.rec_to_csv = saved_rec

    button = gui.QPushButton("no-output")
    button.setEnabled(True)
    fake = FakeThread()
    infos = []
    saved_information = gui.QMessageBox.information
    gui.QMessageBox.information = staticmethod(
        lambda *a, **k: infos.append(a))
    try:
        window._start_task(fake, [button], show_complete_popup=True)
        fake.notify_done.emit("")
        fake.finished.emit()
        assert infos == [], "no-records completion must not show a modal"
        assert button.isEnabled()
        assert window.progress_bar.maximum() == 100
    finally:
        gui.QMessageBox.information = saved_information


def test_p4_visual_fixes(app, window):
    # V1: both blue primary buttons must carry white icons.
    for button in (window.stdf_upload_button, window.txt_upload_button):
        image = button.icon().pixmap(16, 16).toImage()
        bright = 0
        for y in range(image.height()):
            for x in range(image.width()):
                color = image.pixelColor(x, y)
                if (color.alpha() > 0 and color.red() >= 225
                        and color.green() >= 225 and color.blue() >= 225):
                    bright += 1
        assert bright > 0, f"{button.text()} icon is not white"

    # V2: native checkbox indicators with checkmark + right padding.
    assert "QCheckBox::indicator" not in gui.APP_QSS, \
        "custom indicator block hides the native checkmark"
    assert "padding-right: 8px" in gui.APP_QSS
    window.tabs.setCurrentIndex(0)
    window.limit_toggle.setEnabled(True)
    # QWindows11Style animates the check glyph; let both states settle before
    # grabbing so the result does not depend on timing or initial state.
    window.limit_toggle.setChecked(True)
    QTest.qWait(200)
    app.processEvents()
    checkbox_image = window.limit_toggle.grab().toImage()
    window.limit_toggle.setChecked(False)
    QTest.qWait(200)
    app.processEvents()
    unchecked_checkbox_image = window.limit_toggle.grab().toImage()
    window.limit_toggle.setChecked(True)
    app.processEvents()

    def _checkbox_metrics(image):
        dark_neutral = 0
        fill_pixels = []
        for y in range(image.height()):
            for x in range(min(20, image.width())):
                color = image.pixelColor(x, y)
                r, g, b = color.red(), color.green(), color.blue()
                channels = (r, g, b)
                if max(channels) - min(channels) >= 60:
                    fill_pixels.append((x, y, channels))
                elif (max(channels) - min(channels) <= 40
                      and sum(channels) / 3 <= 150):
                    dark_neutral += 1
        if not fill_pixels:
            return dark_neutral, 0, 0
        xs = [x for x, _, _ in fill_pixels]
        ys = [y for _, y, _ in fill_pixels]
        counts = {}
        for _, _, rgb in fill_pixels:
            counts[rgb] = counts.get(rgb, 0) + 1
        fill = max(counts, key=counts.get)
        # The checkmark is the contrasting glyph inside the filled box, away
        # from the rounded border.
        glyph = 0
        for y in range(min(ys) + 2, max(ys) - 1):
            for x in range(min(xs) + 2, max(xs) - 1):
                color = image.pixelColor(x, y)
                rgb = (color.red(), color.green(), color.blue())
                if sum(abs(a - b) for a, b in zip(rgb, fill)) > 45:
                    glyph += 1
        return dark_neutral, len(fill_pixels), glyph

    checked_neutral, checked_fill, checked_glyph = _checkbox_metrics(
        checkbox_image)
    unchecked_neutral, _, _ = _checkbox_metrics(unchecked_checkbox_image)
    if checked_fill >= 40:
        # Windows 10/11 fill the checked box with the accent color and draw a
        # contrasting checkmark inside it (dark on Win11, light on Vista).
        assert checked_glyph > 2, (
            "checked checkbox should draw a native checkmark",
            checked_neutral, checked_fill, checked_glyph)
    else:
        # Fusion paints a dark neutral checkmark on a white box.
        assert checked_neutral > unchecked_neutral + 2, (
            "checked checkbox should draw a native checkmark",
            checked_neutral, unchecked_neutral)
    gap = (window.ignore_chnum_toggle.geometry().left()
           - window.ignore_TNUM_toggle.geometry().right() - 1)
    assert gap >= 8, gap

    # V3: progress bar reads as a track and keeps text contrast.
    progress_qss = gui.APP_QSS[gui.APP_QSS.index("QProgressBar"):
                               gui.APP_QSS.index("QSizeGrip")]
    assert "background: #E2E8F0" in progress_qss
    assert "border: none" in progress_qss
    assert "color: #0F172A" in progress_qss
    assert "#60A5FA" in progress_qss
    window.progress_bar.setMaximum(100)
    window.progress_bar.setValue(0)
    app.processEvents()
    assert window.progress_bar.text() == "0%"
    window.progress_bar.setValue(100)
    app.processEvents()
    assert window.progress_bar.text() == "100%"
    window.progress_bar.setValue(0)

    # V4: left-aligned tab bar and rounded combo drop-down with visible arrow.
    assert "QTabWidget::tab-bar" in gui.APP_QSS
    assert "alignment: left" in gui.APP_QSS
    assert "QComboBox::drop-down" in gui.APP_QSS
    window.tabs.setCurrentIndex(2)
    app.processEvents()
    assert window.tabs.tabBar().mapTo(window.tabs, QPoint(0, 0)).x() <= 2
    combo_image = window.select_stdf_rec_menu.grab().toImage()
    arrow_dark = 0
    for x in range(max(0, combo_image.width() - 24),
                   max(0, combo_image.width() - 4)):
        for y in range(4, max(4, combo_image.height() - 4)):
            color = combo_image.pixelColor(x, y)
            if color.red() < 200 or color.green() < 200 or color.blue() < 200:
                arrow_dark += 1
    assert arrow_dark > 3, "combo drop-down arrow must remain visible"
    window.tabs.setCurrentIndex(0)
    app.processEvents()
    window.limit_toggle.setChecked(True)

    # Easter egg must remain intact.
    assert not window.button_about.icon().isNull()
    assert "#F7D674" in window.button_about.styleSheet()


def test_p4_combo_filter_and_popup(app):
    combo = gui.ComboCheckBox()
    combo.loadItems(["ALPHA", "BETA", "GAMMA"])
    combo.search_line_edit.setText("all")
    assert combo._proxy.rowCount() == 0, "ALL DATA row must be filtered out"
    combo.search_line_edit.setText("data")
    assert combo._proxy.rowCount() == 0, "ALL DATA row must be filtered out"
    combo.search_line_edit.setText("beta")
    assert combo._proxy.rowCount() == 1
    assert combo._proxy.index(0, 0).data() == "BETA"
    combo.search_line_edit.clear()

    combo.showPopup()
    assert combo._popup.isVisible()
    combo._popup.hide()  # emulate Qt.Popup auto-hide from an outside click
    app.processEvents()
    combo.showPopup()
    assert not combo._popup.isVisible(), \
        "showPopup immediately after auto-hide must be suppressed"
    time.sleep(0.16)
    combo.showPopup()
    assert combo._popup.isVisible()
    combo.hidePopup()
    combo.showPopup()
    assert combo._popup.isVisible(), \
        "programmatic hidePopup must not suppress the next showPopup"
    combo.hidePopup()
    assert not combo._popup.isVisible()


def test_p5_combo_check_indicator_pixels(app):
    """Checked/partial indicators must paint blue fill + white glyph.

    Regression for QWindows11Style + QSS: with ``QListView { background:
    #FFFFFF }`` the native check indicator fill turned white, making the
    white checkmark invisible.
    """
    combo = gui.ComboCheckBox()
    combo.loadItems(["ALPHA", "BETA", "GAMMA"])
    # ALPHA checked => ALL DATA becomes PartiallyChecked.
    combo._model.item(1).setCheckState(Qt.CheckState.Checked)
    assert combo._model.item(0).checkState() == Qt.CheckState.PartiallyChecked
    combo.showPopup()
    app.processEvents()
    QTest.qWait(150)
    view = combo._list_view
    view.setCurrentIndex(combo._proxy.index(2, 0))  # selects the unchecked row
    app.processEvents()
    QTest.qWait(80)
    app.processEvents()
    try:
        popup = combo._popup
        image = popup.grab().toImage()
        dpr = image.devicePixelRatio() or 1.0

        def _check_region(row):
            index = combo._proxy.index(row, 0)
            opt = QStyleOptionViewItem()
            opt.rect = view.visualRect(index)
            view.itemDelegate().initStyleOption(opt, index)
            check_rect = view.style().subElementRect(
                QStyle.SubElement.SE_ItemViewItemCheckIndicator, opt, view)
            origin = view.viewport().mapTo(popup, check_rect.topLeft())
            # Pad one logical pixel so the 15x15 painted box is fully
            # covered even when the style reports a 14x14 sub-element rect.
            x0 = max(0, int(round((origin.x() - 1) * dpr)))
            y0 = max(0, int(round((origin.y() - 1) * dpr)))
            x1 = min(image.width(),
                     int(round((origin.x() + check_rect.width() + 1) * dpr)))
            y1 = min(image.height(),
                     int(round((origin.y() + check_rect.height() + 1) * dpr)))
            return [(x, y, image.pixelColor(x, y))
                    for y in range(y0, y1) for x in range(x0, x1)]

        def _is_blue(color):
            return (color.blue() >= 200 and color.red() <= 110
                    and 40 <= color.green() <= 160)

        def _is_white(color):
            return (color.red() >= 235 and color.green() >= 235
                    and color.blue() >= 235)

        def _glyph_pixels(label, pixels):
            blue = [(x, y) for x, y, color in pixels if _is_blue(color)]
            assert len(blue) >= 20, (
                f"{label} indicator has no #2563EB fill "
                f"({len(blue)} blue pixels)")
            xs = [x for x, _ in blue]
            ys = [y for _, y in blue]
            margin = max(2, int(round(2 * dpr)))
            white = [(x, y) for x, y, color in pixels
                     if min(xs) + margin <= x <= max(xs) - margin
                     and min(ys) + margin <= y <= max(ys) - margin
                     and _is_white(color)]
            assert len(white) >= 4, (
                f"{label} indicator is missing its white glyph "
                f"({len(white)} white pixels inside the blue fill)")
            return white

        partial_pixels = _check_region(0)
        checked_pixels = _check_region(1)
        unchecked_pixels = _check_region(2)

        partial_glyph = _glyph_pixels("PartiallyChecked", partial_pixels)
        checked_glyph = _glyph_pixels("Checked", checked_pixels)

        # PartiallyChecked draws a horizontal dash; Checked draws a check
        # mark that spans the upper and lower halves of the box.
        dash_height = (max(y for _, y in partial_glyph)
                       - min(y for _, y in partial_glyph))
        dash_width = (max(x for x, _ in partial_glyph)
                      - min(x for x, _ in partial_glyph))
        assert dash_width >= 3 * dpr, (dash_width, partial_glyph)
        assert dash_height <= 3 * dpr, (dash_height, partial_glyph)
        check_height = (max(y for _, y in checked_glyph)
                        - min(y for _, y in checked_glyph))
        assert check_height >= 3 * dpr, (check_height, checked_glyph)

        # Unchecked keeps an opaque white fill with a gray outline and no blue
        # fill. Row 2 is selected (#EFF6FF), so a transparent fill fails here.
        assert not any(_is_blue(color) for _, _, color in unchecked_pixels), \
            "Unchecked indicator must not have a blue fill"
        gray_outline = 0
        for _, _, color in unchecked_pixels:
            if (abs(color.red() - 148) <= 30
                    and abs(color.green() - 163) <= 30
                    and abs(color.blue() - 184) <= 30):
                gray_outline += 1
        assert gray_outline >= 8, (
            f"Unchecked indicator lost its #94A3B8 outline "
            f"({gray_outline} pixels)")
        white_fill = sum(
            1 for _, _, color in unchecked_pixels
            if (color.red() >= 250 and color.green() >= 250
                and color.blue() >= 250))
        assert white_fill >= 20, (
            f"Unchecked indicator lost its #FFFFFF fill "
            f"({white_fill} pure white pixels)")

        # Row selection background (#EFF6FF) must survive the custom paint.
        row_rect = view.visualRect(combo._proxy.index(2, 0))
        sample = view.viewport().mapTo(
            popup, QPoint(row_rect.right() - 8, row_rect.center().y()))
        selected = image.pixelColor(
            int(round(sample.x() * dpr)), int(round(sample.y() * dpr)))
        assert selected.name() == "#eff6ff", selected.name()

        # Hover background is painted through PE_PanelItemViewItem, and
        # selection still takes precedence over hover.
        def _render_row_bg(state):
            index = combo._proxy.index(2, 0)
            rect = view.visualRect(index)
            opt = QStyleOptionViewItem()
            opt.rect = QRect(0, 0, rect.width(), rect.height())
            opt.widget = view
            opt.palette = view.palette()
            opt.font = view.font()
            opt.fontMetrics = view.fontMetrics()
            opt.state = state
            view.itemDelegate().initStyleOption(opt, index)
            rendered = QImage(
                QSize(opt.rect.width(), opt.rect.height()),
                QImage.Format.Format_ARGB32)
            rendered.fill(0xFFFFFFFF)
            painter = QPainter(rendered)
            try:
                view.itemDelegate().paint(painter, opt, index)
            finally:
                painter.end()
            return rendered.pixelColor(
                opt.rect.width() - 12, opt.rect.center().y()).name()

        enabled = QStyle.StateFlag.State_Enabled
        hover_bg = _render_row_bg(
            enabled | QStyle.StateFlag.State_MouseOver)
        assert hover_bg == "#f5f5f5", hover_bg
        selected_hover_bg = _render_row_bg(
            enabled | QStyle.StateFlag.State_Selected
            | QStyle.StateFlag.State_MouseOver)
        assert selected_hover_bg == "#eff6ff", selected_hover_bg
    finally:
        combo.hidePopup()


def test_p4_output_tracking(app, window):
    # Worker threads record the actual output path.
    with patched_attr(Threads.FileReaders, "to_csv",
                      staticmethod(lambda *a, **k: None)):
        csv_thread = Threads.CsvParseThread(["/tmp/one.stdf"])
        csv_thread.run()
        assert csv_thread.output_path == "/tmp/one.stdf_csv_log.csv", \
            csv_thread.output_path
        multi_thread = Threads.CsvParseThread(
            ["/tmp/a.stdf", "/tmp/b.stdf"], output_one_file=False)
        multi_thread.run()
        assert multi_thread.output_path == "/tmp/b.stdf_csv_log.csv", \
            multi_thread.output_path
    with patched_attr(Threads.FileReaders, "to_excel",
                      staticmethod(lambda *a, **k: None)):
        xlsx_thread = Threads.XlsxParseThread("/tmp/a.stdf")
        xlsx_thread.run()
        assert xlsx_thread.output_path == "/tmp/a.stdf_excel.xlsx", \
            xlsx_thread.output_path
    with patched_attr(Threads.FileReaders, "rec_to_csv",
                      staticmethod(lambda *a, **k: "/tmp/a.stdf_MIR_Rec.csv")):
        rec_thread = Threads.SingleRecParseThread("/tmp/a.stdf", "MIR")
        rec_thread.run()
        assert rec_thread.output_path == "/tmp/a.stdf_MIR_Rec.csv", \
            rec_thread.output_path
    with patched_attr(Threads.FileReaders, "rec_to_csv",
                      staticmethod(lambda *a, **k: None)):
        missing_thread = Threads.SingleRecParseThread("/tmp/a.stdf", "MIR")
        missing_thread.run()
        assert missing_thread.output_path is None
    with patched_attr(Threads.FileReaders, "to_ASCII",
                      staticmethod(lambda *a, **k: None)):
        diag_thread = Threads.DiagParseThread("/tmp/a.stdf")
        diag_thread.run()
        assert diag_thread.output_path == "/tmp/a.stdf_diag_log.csv", \
            diag_thread.output_path

    with tempfile.TemporaryDirectory() as tmpdir:
        pdf_base = os.path.join(tmpdir, "sample")
        pdf_df = gui.pd.DataFrame(
            {"SITE_NUM": [0, 0], "1000 - VDD": [1.0, 2.0]})

        class _FakePdfWriter:
            def append(self, reader):
                self.reader = reader

            def write(self, path):
                with open(path, "wb") as fh:
                    fh.write(b"%PDF-1.4\n")

        class _FakePdfPages:
            def __init__(self, path):
                self.path = path

            def savefig(self, fig):
                pass

            def close(self):
                pass

        with patched_attr(Threads, "PdfWriter", _FakePdfWriter), \
             patched_attr(Threads, "PdfPages", _FakePdfPages), \
             patched_attr(Threads, "PdfReader", lambda path: object()), \
             patched_attr(Threads.Backend, "plot_everything_from_one_test",
                          staticmethod(lambda *a, **k: object())), \
             patched_attr(Threads.plt, "figure", lambda *a, **k: None), \
             patched_attr(Threads.plt, "close", lambda *a, **k: None):
            pdf_thread = Threads.PdfWriterThread(
                file_path=pdf_base, all_data=pdf_df,
                ptr_data=[("VDD", "5.5", "4.5", "V", "1000")],
                number_of_sites=1, selected_tests=["1000 - VDD"],
                limits_toggled=False,
                list_of_test_numbers=[["1000", "VDD"]],
                site_list=[0], group_by_file=False)
            errors, dones = [], []
            pdf_thread.notify_error.connect(errors.append)
            pdf_thread.notify_done.connect(dones.append)
            pdf_thread.run()
            assert errors == [], errors
            assert pdf_thread.output_path == pdf_base + "_results.pdf", \
                pdf_thread.output_path
            assert dones, "PDF completion should emit notify_done"

    class _OutputFakeThread(FakeThread):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.output_path = None

    window.file_selected = False
    window.file_path = None
    window.last_output_path = None
    window.open_output_folder_button.setEnabled(False)
    window._update_dataset_info()
    saved_information = gui.QMessageBox.information
    gui.QMessageBox.information = staticmethod(lambda *a, **k: None)
    try:
        # Step 1 CSV conversion alone enables Open Output Folder.
        saved_cls = gui.CsvParseThread
        gui.CsvParseThread = _OutputFakeThread
        try:
            window.stdf_upload_button.setEnabled(True)
            window._parse_stdf_to_csv(["/tmp/in.stdf"])
            task = window.threaded_csv_parser
            assert isinstance(task, _OutputFakeThread) and task.started
            task.output_path = "/tmp/in.stdf_csv_log.csv"
            task.notify_done.emit("in.stdf_csv_log.csv created!")
            task.finished.emit()
            assert window.last_output_path == "/tmp/in.stdf_csv_log.csv"
            assert window.open_output_folder_button.isEnabled()
        finally:
            gui.CsvParseThread = saved_cls

        # XLSX export.
        window.last_output_path = None
        window.open_output_folder_button.setEnabled(False)
        saved_cls = gui.XlsxParseThread
        gui.XlsxParseThread = _OutputFakeThread
        try:
            with patched_attr(gui.QFileDialog, "getOpenFileName",
                              staticmethod(lambda *a, **k: ("/tmp/in.stdf", ""))):
                window.open_parsing_dialog_xlsx()
            task = window.threaded_xlsx_parser
            task.output_path = "/tmp/in.stdf_excel.xlsx"
            task.notify_done.emit("in.stdf_excel.xlsx created!")
            task.finished.emit()
            assert window.last_output_path == "/tmp/in.stdf_excel.xlsx"
            assert window.open_output_folder_button.isEnabled()
        finally:
            gui.XlsxParseThread = saved_cls

        # Single-record extraction: no output must not enable the folder button.
        window.last_output_path = None
        window.open_output_folder_button.setEnabled(False)
        saved_cls = gui.SingleRecParseThread
        gui.SingleRecParseThread = _OutputFakeThread
        try:
            with patched_attr(gui.QFileDialog, "getOpenFileName",
                              staticmethod(lambda *a, **k: ("/tmp/in.stdf", ""))):
                window.open_parsing_single_rec()
            task = window.threaded_single_rec_parser
            task.notify_done.emit("")
            task.finished.emit()
            assert window.last_output_path is None
            assert not window.open_output_folder_button.isEnabled()

            with patched_attr(gui.QFileDialog, "getOpenFileName",
                              staticmethod(lambda *a, **k: ("/tmp/in.stdf", ""))):
                window.open_parsing_single_rec()
            task = window.threaded_single_rec_parser
            task.output_path = "/tmp/in.stdf_MIR_Rec.csv"
            task.notify_done.emit("in.stdf_MIR_Rec.csv created!")
            task.finished.emit()
            assert window.last_output_path == "/tmp/in.stdf_MIR_Rec.csv"
            assert window.open_output_folder_button.isEnabled()
        finally:
            gui.SingleRecParseThread = saved_cls

        # Diagnosis ASCII conversion.
        window.last_output_path = None
        window.open_output_folder_button.setEnabled(False)
        saved_cls = gui.DiagParseThread
        gui.DiagParseThread = _OutputFakeThread
        try:
            with patched_attr(gui.QFileDialog, "getOpenFileName",
                              staticmethod(lambda *a, **k: ("/tmp/in.stdf", ""))):
                window.open_parsing_diagnosis_ascii()
            task = window.threaded_diagnosis_parser
            task.output_path = "/tmp/in.stdf_diag_log.csv"
            task.notify_done.emit("in.stdf_diag_log.csv created!")
            task.finished.emit()
            assert window.last_output_path == "/tmp/in.stdf_diag_log.csv"
            assert window.open_output_folder_button.isEnabled()
        finally:
            gui.DiagParseThread = saved_cls

        # PDF generation.
        window.last_output_path = None
        window.open_output_folder_button.setEnabled(False)
        window.file_selected = True
        window.file_path = "/tmp/in.stdf"
        saved_select = window.select_test_menu.Selectlist
        window.select_test_menu.Selectlist = lambda: ["1000 - VDD"]
        saved_cls = gui.PdfWriterThread
        gui.PdfWriterThread = _OutputFakeThread
        try:
            window.plot_list_of_tests()
            task = window.threaded_task
            assert isinstance(task, _OutputFakeThread)
            task.output_path = "/tmp/in.stdf_results.pdf"
            task.notify_done.emit("in.stdf_results.pdf written successfully!")
            task.finished.emit()
            assert window.last_output_path == "/tmp/in.stdf_results.pdf"
            assert window.open_output_folder_button.isEnabled()
        finally:
            gui.PdfWriterThread = saved_cls
            window.select_test_menu.Selectlist = saved_select
    finally:
        gui.QMessageBox.information = saved_information
        window.file_selected = False
        window.file_path = None
        window.file_paths = []
        window.df_csv = gui.pd.DataFrame()
        window.test_info_list = []
        window.list_of_test_numbers = []
        window.list_of_test_numbers_string = []
        window.tnumber_list = []
        window.tname_list = []
        window.sdr_parse = []
        window.number_of_sites = None
        window.last_output_path = None
        window.open_output_folder_button.setEnabled(False)
        window._update_dataset_info()


def test_p4_group_by_file_and_pdf_toggle(app, window):
    with tempfile.TemporaryDirectory() as tmpdir:
        csv_path = os.path.join(tmpdir, "group_csv_log.csv")
        write_synthetic_csv(csv_path)
        assert window._load_csv_files([csv_path]) is True
        window.df_csv["FILE_NAM"] = [
            "fileA.stdf", "fileA.stdf", "fileB.stdf", "fileB.stdf"]
        saved_select = window.select_test_menu.Selectlist
        window.select_test_menu.Selectlist = lambda: ["1000 - VDD"]
        window.limit_toggle.setChecked(False)
        try:
            window.group_toggle.setChecked(True)
            window.plot_list_of_tests_on_one_figure()
            app.processEvents()
            ax = window._plot_dialogs[-1].canvases[0].figure.axes[0]
            labels = [t.get_text() for t in ax.get_legend().get_texts()]
            assert set(labels) == {"fileA.stdf - VDD", "fileB.stdf - VDD"}, \
                labels
            window._plot_dialogs[-1].close()
            app.processEvents()
            assert window._plot_dialogs == []

            window.group_toggle.setChecked(False)
            window.plot_list_of_tests_on_one_figure()
            app.processEvents()
            ax = window._plot_dialogs[-1].canvases[0].figure.axes[0]
            labels = [t.get_text() for t in ax.get_legend().get_texts()]
            assert set(labels) == {"0 - VDD", "1 - VDD"}, labels
            window._plot_dialogs[-1].close()
            app.processEvents()

            # group_toggled=True without FILE_NAM falls back to sites.
            window.group_toggle.setChecked(True)
            original_df = window.df_csv
            window.df_csv = original_df.drop(columns=["FILE_NAM"])
            try:
                window.plot_list_of_tests_on_one_figure()
                app.processEvents()
                ax = window._plot_dialogs[-1].canvases[0].figure.axes[0]
                labels = [t.get_text() for t in ax.get_legend().get_texts()]
                assert set(labels) == {"0 - VDD", "1 - VDD"}, labels
                window._plot_dialogs[-1].close()
                app.processEvents()
            finally:
                window.df_csv = original_df

            # PDF generation also disables group_toggle while running.
            window.file_selected = True
            window.file_path = os.path.join(tmpdir, "group.stdf")
            saved_pdf_cls = gui.PdfWriterThread
            gui.PdfWriterThread = FakeThread
            try:
                window.group_toggle.setEnabled(True)
                window.group_toggle.setChecked(True)
                window.plot_list_of_tests()
                assert not window.group_toggle.isEnabled(), \
                    "group_toggle must be disabled while PDF runs"
                task = window.threaded_task
                task.notify_done.emit("done")
                task.finished.emit()
                assert window.group_toggle.isEnabled()
            finally:
                gui.PdfWriterThread = saved_pdf_cls
        finally:
            window.select_test_menu.Selectlist = saved_select
            window.limit_toggle.setChecked(True)
            window.group_toggle.setChecked(False)
            for dialog in list(window._plot_dialogs):
                dialog.close()
            app.processEvents()
            window.file_selected = False
            window.file_path = None
            window.file_paths = []
            window.df_csv = gui.pd.DataFrame()
            window.test_info_list = []
            window.list_of_test_numbers = []
            window.list_of_test_numbers_string = []
            window.tnumber_list = []
            window.tname_list = []
            window.sdr_parse = []
            window.number_of_sites = None
            window.last_output_path = None
            window._update_dataset_info()


def test_p4_s2s_error_recovery(app, window):
    saved_select = window.select_s2s_test_menu.Selectlist
    window.select_s2s_test_menu.Selectlist = \
        lambda: ["1000 - VDD - core", "1001 - IDD - core"]
    window.select_s2s_test_menu.setEnabled(True)
    window.generate_heatmap_button.setEnabled(True)
    warnings = []
    saved_warning = gui.QMessageBox.warning
    gui.QMessageBox.warning = staticmethod(lambda *a, **k: warnings.append(a))
    saved_level = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        window.make_s2s_correlation_heatmap(gui.pd.DataFrame())
        app.processEvents()
        assert window.select_s2s_test_menu.isEnabled()
        assert window.generate_heatmap_button.isEnabled()
        assert warnings, "s2s plotting failure should show a warning"
        assert "failed" in window.status_text.text().lower(), \
            window.status_text.text()
        assert window._plot_dialogs == []
    finally:
        logging.disable(saved_level)
        gui.QMessageBox.warning = saved_warning
        window.select_s2s_test_menu.Selectlist = saved_select
        window.select_s2s_test_menu.setEnabled(False)
        window.generate_heatmap_button.setEnabled(False)


def test_window_shadow_and_border(app, window):
    assert window.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    assert window.windowFlags() & Qt.WindowType.NoDropShadowWindowHint
    central = window.centralWidget()
    assert isinstance(central, gui._ShadowContainer), type(central)
    assert hasattr(window, "window_frame")
    assert window.window_frame.objectName() == "windowFrame"
    assert window.window_frame.isAncestorOf(window.title_bar)
    assert window.window_frame.graphicsEffect() is None, \
        "window_frame must not use QGraphicsEffect (blurs Windows ClearType)"

    left, top, right, bottom = gui._ShadowContainer.SHADOW_MARGINS
    app.processEvents()
    fg = window.window_frame.geometry()
    assert fg.left() == left and fg.top() == top, fg
    assert central.width() - (fg.right() + 1) == right, (central.width(), fg)
    assert central.height() - (fg.bottom() + 1) == bottom, (central.height(), fg)

    def _render_shadow(active):
        central.set_active(active)
        img = QImage(central.size(), QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        central.render(img)
        return img

    active_img = _render_shadow(True)
    cached_pixmap = central._shadow_pixmap
    assert cached_pixmap is not None
    # Re-rendering at the same size/state reuses the cached Gaussian pixmap.
    _render_shadow(True)
    assert central._shadow_pixmap is cached_pixmap

    inactive_img = _render_shadow(False)
    # All four outer window boundaries fade smoothly to alpha == 0 (no hard clip).
    assert active_img.pixelColor(0, 0).alpha() == 0
    assert active_img.pixelColor(fg.center().x(), 0).alpha() == 0
    assert active_img.pixelColor(fg.center().x(), central.height() - 1).alpha() == 0
    assert active_img.pixelColor(0, fg.center().y()).alpha() == 0
    assert active_img.pixelColor(central.width() - 1, fg.center().y()).alpha() == 0

    # Gaussian gradient decays smoothly outward and is stronger when active.
    below_near = active_img.pixelColor(fg.center().x(), fg.bottom() + 2)
    below_mid = active_img.pixelColor(fg.center().x(), fg.bottom() + 8)
    right_near = active_img.pixelColor(fg.right() + 2, fg.center().y())
    top_near = active_img.pixelColor(fg.center().x(), fg.top() - 2)
    below_inactive = inactive_img.pixelColor(fg.center().x(), fg.bottom() + 2)
    assert below_near.alpha() >= 45, below_near.getRgb()
    assert below_near.alpha() > below_mid.alpha() > 0, (
        below_near.alpha(), below_mid.alpha())
    assert right_near.alpha() >= 20, right_near.getRgb()
    assert top_near.alpha() >= 6, top_near.getRgb()
    assert below_near.alpha() > below_inactive.alpha() > 0, (
        below_near.alpha(), below_inactive.alpha())

    # ActivationChange helper keeps windowActive property in sync without error.
    window._update_window_active_style()
    assert isinstance(window.window_frame.property("windowActive"), bool)
    central.set_active(True)
    window.window_frame.setProperty("windowActive", True)


def main():
    app = gui.QApplication([])
    expected = os.environ.get("EXPECTED_QT_PLATFORM")
    if expected:
        assert app.platformName() == expected, app.platformName()

    # Threads migration: Signal-based signals, unused TextParseThread removed
    assert not hasattr(Threads, "TextParseThread")
    assert hasattr(Threads.PdfWriterThread, "notify_progress_bar")
    assert hasattr(Threads.PdfWriterThread, "notify_status_text")

    window = gui.Application(restore_settings=False)
    assert window.windowTitle() == "STDF Reader " + gui.Version
    assert not window.pix.isNull(), "window icon failed to load"
    assert not window.windowIcon().isNull(), "window icon failed to set"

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

    # P0 regression coverage
    test_p0_output_stem()
    test_p0_thread_signals_and_errors()
    test_p0_task_helper_and_layout_rebuild(window)
    test_p0_plot_boundaries(window)
    test_p0_my_except_hook()
    test_p0_dialog_cancel(window)
    test_p0_csv_load_and_paths(app, window)

    # P1 regression coverage
    test_p1_layout_theme_and_controls(app, window)
    test_p1_func_thread_and_async_reports(app, window)
    test_p1_drag_drop_and_dataset_info(app, window)

    # P2 regression coverage
    test_p2_combo_checkbox(app)
    test_p2_plot_dialog_and_plots(app, window)

    # P3 regression coverage
    test_p3_qsettings_preferences(app, window)
    test_p3_cleanup_and_explicit_imports()

    # Final-review regression coverage
    test_final_close_during_active_tasks(app)
    test_final_clean_exit_subprocess()
    test_final_combo_row_click(app)
    test_final_geometry_clamping(app, window)
    test_final_load_edge_cases(app, window)
    test_final_single_rec_no_output(app, window)

    # P4 polish and residual boundary fixes
    test_p4_visual_fixes(app, window)
    test_p4_combo_filter_and_popup(app)
    test_p4_output_tracking(app, window)
    test_p4_group_by_file_and_pdf_toggle(app, window)
    test_p4_s2s_error_recovery(app, window)

    # P5: Windows 11 style + QSS checkbox indicator regression
    test_p5_combo_check_indicator_pixels(app)

    # Window outer shadow & rounded border regression
    test_window_shadow_and_border(app, window)

    window.close()
    app.quit()
    print("GUI smoke OK, platform=" + app.platformName())


if __name__ == "__main__":
    sys.exit(main())
