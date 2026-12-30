# -*- coding:utf-8 -*-
"""Headless GUI smoke test for the PySide6 migration.

Run with:
    QT_QPA_PLATFORM=offscreen EXPECTED_QT_PLATFORM=offscreen python tests/gui_smoke.py
"""
import contextlib
import csv
import logging
import os
import sys
import tempfile
import threading

from PySide6.QtCore import Qt

from stdf_reader import Threads, gui


@contextlib.contextmanager
def patched_attr(obj, name, value):
    saved = getattr(obj, name)
    setattr(obj, name, value)
    try:
        yield
    finally:
        setattr(obj, name, saved)


class FakeSignal:
    def __init__(self):
        self.slots = []

    def connect(self, slot):
        self.slots.append(slot)

    def emit(self, *args):
        for slot in list(self.slots):
            slot(*args)


class FakeThread:
    """Signal-compatible stand-in for QThread tasks in synchronous tests."""

    def __init__(self, *args, **kwargs):
        self.notify_progress_bar = FakeSignal()
        self.notify_status_text = FakeSignal()
        self.notify_done = FakeSignal()
        self.notify_error = FakeSignal()
        self.finished = FakeSignal()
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


def test_p0_csv_load_and_paths(window):
    with tempfile.TemporaryDirectory() as tmpdir:
        csv_path = os.path.join(tmpdir, "sample_csv_log.csv")
        write_synthetic_csv(csv_path)

        window.file_paths = [csv_path]
        window.file_path = csv_path
        window.cherry_pick_toggled = False
        assert window.process_csv_file() is True, \
            "valid CSV should make process_csv_file return True"
        assert not window.df_csv.empty
        assert window.number_of_sites == 2

        popups = []
        with patched_attr(gui.QMessageBox, "information",
                          staticmethod(lambda *a, **k: popups.append(a))):
            window.file_paths = [csv_path, csv_path]
            window.cherry_pick_toggled = True
            window.selected_site_line_edit.setText("0, not-an-int")
            try:
                assert window.process_csv_file() is False, \
                    "invalid site list should return False"
                assert popups, "invalid site list should show an error message"
            finally:
                window.cherry_pick_toggled = False
                window.selected_site_line_edit.setText(
                    "Input selected site list here")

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
            window.generate_correlation_report()
            saved_process = window.process_csv_file
            window.process_csv_file = \
                lambda: (_ for _ in ()).throw(
                    AssertionError("s2s report must not reload CSV"))
            try:
                window.generate_s2s_correlation_report()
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

        # Plotting boundaries and mixed-unit ylabel/legend labels.
        saved_show = gui.plt.show
        saved_use = gui.matplotlib.use
        saved_select = window.select_test_menu.Selectlist
        saved_s2s_select = window.select_s2s_test_menu.Selectlist
        gui.plt.show = lambda *args, **kwargs: None
        gui.matplotlib.use = lambda *args, **kwargs: None
        try:
            window.select_test_menu.Selectlist = \
                lambda: ["1000 - VDD", "1001 - IDD"]
            window.plot_list_of_tests_on_one_figure()
            fig = gui.plt.gcf()
            ax = fig.gca()
            assert ax.get_ylabel() == "Mixed Units", ax.get_ylabel()
            legend_labels = ax.get_legend_handles_labels()[1]
            assert any("[V]" in label for label in legend_labels), legend_labels
            assert any("[A]" in label for label in legend_labels), legend_labels
            gui.plt.close("all")

            window.select_test_menu.Selectlist = lambda: ["1000 - VDD"]
            window.plot_list_of_tests_on_one_figure()
            assert gui.plt.gcf().gca().get_ylabel() == "V"
            gui.plt.close("all")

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
            assert window.select_s2s_test_menu.isEnabled()
            assert window.generate_heatmap_button.isEnabled()
        finally:
            gui.plt.show = saved_show
            gui.matplotlib.use = saved_use
            window.select_test_menu.Selectlist = saved_select
            window.select_s2s_test_menu.Selectlist = saved_s2s_select
            gui.plt.close("all")

        # Restore a clean state for later checks.
        window.file_selected = False
        window.file_path = None
        window.df_csv = gui.pd.DataFrame()
        window.test_info_list = []
        window.list_of_test_numbers = []
        window.list_of_test_numbers_string = []
        window.tnumber_list = []
        window.tname_list = []
        window.sdr_parse = []
        window.number_of_sites = None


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

    # P0 regression coverage
    test_p0_output_stem()
    test_p0_thread_signals_and_errors()
    test_p0_task_helper_and_layout_rebuild(window)
    test_p0_plot_boundaries(window)
    test_p0_my_except_hook()
    test_p0_dialog_cancel(window)
    test_p0_csv_load_and_paths(window)

    window.close()
    app.quit()
    print("GUI smoke OK, platform=" + app.platformName())


if __name__ == "__main__":
    sys.exit(main())
