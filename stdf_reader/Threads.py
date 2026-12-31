# -*- coding:utf-8 -*-
# why not use "import matplotlib.pyplot as plt" simply?
# Below import statements can avoid "RuntimeError: main thread is not in main loop" in threading
import logging
import os
import time
import numpy as np
import pandas as pd
from PySide6.QtCore import QThread, Signal

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from pypdf import PdfWriter, PdfReader  # PdfMerger
from stdf_reader.Backend import Backend
from stdf_reader.FileRead import FileReaders


PDF_WRITE_MAX_RETRIES = 30
PDF_WRITE_RETRY_INTERVAL = 1


class FuncThread(QThread):
    """Run a callable in a worker thread with progress and error signals.

    The callable receives a progress callback accepting 0-100 integers. Its
    return value is kept on ``result``; string results are also emitted through
    ``notify_done``.
    """

    notify_progress_bar = Signal(int)
    notify_error = Signal(str)
    notify_done = Signal(str)

    def __init__(self, func, progress_cb=None, parent=None):
        QThread.__init__(self, parent)
        self.func = func
        self.progress_cb = progress_cb
        self.result = None

    def run(self):
        try:
            progress = (self.progress_cb if self.progress_cb is not None
                        else self.notify_progress_bar.emit)
            self.result = self.func(progress)
            self.notify_done.emit(
                self.result if isinstance(self.result, str) else '')
        except Exception as exc:
            logging.exception("Background task failed")
            self.notify_error.emit(str(exc))


# Attempt to utilize multithreading so the program doesn't feel like it's crashing every time I do literally anything
class PdfWriterThread(QThread):
    notify_progress_bar = Signal(int)
    notify_status_text = Signal(str)
    notify_error = Signal(str)
    notify_done = Signal(str)

    def __init__(self, file_path, all_data, ptr_data, number_of_sites, selected_tests, limits_toggled,
                 list_of_test_numbers, site_list, group_by_file, parent=None):
        QThread.__init__(self, parent)

        self.file_path = file_path
        self.df_csv = all_data
        self.test_info_list = ptr_data
        self.number_of_sites = number_of_sites
        self.selected_tests = selected_tests
        self.limits_toggled = limits_toggled
        self.group_by_file = group_by_file
        self.list_of_test_numbers = list_of_test_numbers
        self.sdr_parse = site_list
        self.output_path = None

    def _write_with_retry(self, pp, output_path):
        """Write the PDF, retrying briefly when the destination is locked."""
        attempts = max(1, PDF_WRITE_MAX_RETRIES)
        for attempt in range(attempts):
            if self.isInterruptionRequested():
                return False
            try:
                pp.write(output_path)
                return True
            except PermissionError as exc:
                self.notify_status_text.emit(
                    str('Please close ' + str(output_path) + ' and try again.'))
                self.notify_progress_bar.emit(99)
                if attempt + 1 >= attempts:
                    logging.exception("Could not write PDF")
                    self.notify_error.emit(
                        "Could not write " + str(output_path) + ": " + str(exc))
                    return False
                time.sleep(PDF_WRITE_RETRY_INTERVAL)
        return False

    def run(self):
        startt = time.time()
        self.notify_progress_bar.emit(0)
        temp_path = None

        try:
            if len(self.selected_tests) == 0:
                self.notify_status_text.emit(
                    str("There is no test instance selected!"))
                self.notify_error.emit("There is no test instance selected!")
                self.notify_progress_bar.emit(0)
                return

            output_path = str(self.file_path + "_results.pdf")
            temp_path = str(self.file_path + "_results_temp")
            pp = PdfWriter()

            site_test_data_dic = {}
            if self.group_by_file:
                labels = self.df_csv['FILE_NAM'].unique()
                for j in labels:
                    site_test_data_dic[str(j)] = self.df_csv[self.df_csv.FILE_NAM == j]
            else:
                labels = self.sdr_parse
                for j in labels:
                    site_test_data_dic[str(j)] = self.df_csv[self.df_csv.SITE_NUM == j]

            for i in range(len(self.selected_tests)):
                site_test_data_list = []
                for j in labels:
                    site_test_data = site_test_data_dic[str(j)][self.selected_tests[i]].to_numpy('float64')
                    tmp_site_test_data_list = site_test_data[~np.isnan(site_test_data)].tolist()
                    site_test_data_list.append(tmp_site_test_data_list)
                all_data_array = site_test_data_list
                pdfTemp = PdfPages(temp_path)

                plt.figure(figsize=(11, 8.5))
                pdfTemp.savefig(Backend.plot_everything_from_one_test(
                    all_data_array, labels, self.test_info_list, self.number_of_sites,
                    self.selected_tests[i].split(' - ', 1), self.limits_toggled,
                    self.group_by_file))

                pdfTemp.close()
                pp.append(PdfReader(temp_path))

                self.notify_status_text.emit(str(str(
                    i) + "/" + str(len(self.selected_tests)) + " test results completed"))
                self.notify_progress_bar.emit(
                    int((i + 1) / len(self.selected_tests) * 90))
                plt.close()

                if self.isInterruptionRequested():
                    return

            endt = time.time()
            print('PDF Data Analysis Time: ', endt - startt)
            if os.path.exists(temp_path):
                os.remove(temp_path)
                temp_path = None

            if not self._write_with_retry(pp, output_path):
                return
            self.output_path = output_path
            self.notify_status_text.emit('PDF written successfully!')
            del pp
            self.notify_progress_bar.emit(100)
            self.notify_done.emit(os.path.basename(output_path) + ' written successfully!')

        except Exception as exc:
            logging.exception("PDF generation failed")
            self.notify_error.emit(str(exc))
        finally:
            if temp_path and os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except OSError:
                    pass


class CsvParseThread(QThread):
    notify_status_text = Signal(str)
    notify_progress_bar = Signal(int)
    notify_error = Signal(str)
    notify_done = Signal(str)

    def __init__(self, file_path, ignore_TNUM=False, output_one_file=True, ignore_chnum=False, parent=None):
        QThread.__init__(self, parent)
        self.filepaths = list(file_path) if file_path else []
        self.ignore_TNUM = ignore_TNUM
        self.ignore_chnum = ignore_chnum
        self.output_one_file = output_one_file
        self.output_path = None

    # Opens and reads a file to parse the data
    def run(self):
        try:
            if not self.filepaths:
                self.notify_status_text.emit('Please select a file')
                return

            outputs = []
            if len(self.filepaths) == 1:
                output_file_name = self.filepaths[0]
                FileReaders.to_csv(self.filepaths, output_file_name,
                                   self.notify_progress_bar, self.ignore_TNUM, self.ignore_chnum)
                outputs.append(output_file_name + "_csv_log.csv")
                self.notify_status_text.emit(
                    str(os.path.basename(output_file_name) + '_csv_log.csv created!'))
            elif self.output_one_file:
                t = time.localtime()
                current_time = str(time.strftime("%Y%m%d%H%M%S", t))
                output_file_name = os.path.join(
                    os.path.dirname(self.filepaths[0]),
                    'output_data_summary_' + current_time)
                FileReaders.to_csv(self.filepaths, output_file_name,
                                   self.notify_progress_bar, self.ignore_TNUM, self.ignore_chnum)
                outputs.append(output_file_name + "_csv_log.csv")
                self.notify_status_text.emit(
                    str(os.path.basename(output_file_name) + '_csv_log.csv created!'))
            else:
                for file_name in self.filepaths:
                    output_file_name = file_name
                    FileReaders.to_csv([file_name], output_file_name, self.notify_progress_bar,
                                       self.ignore_TNUM, self.ignore_chnum)
                    outputs.append(output_file_name + "_csv_log.csv")
                    self.notify_status_text.emit(
                        str(os.path.basename(output_file_name) + '_csv_log.csv created!'))

            self.output_path = outputs[-1]
            if len(outputs) == 1:
                self.notify_done.emit(
                    os.path.basename(outputs[0]) + ' created!')
            else:
                self.notify_done.emit(str(len(outputs)) + ' CSV logs created!')
        except Exception as exc:
            logging.exception("CSV conversion failed")
            self.notify_error.emit(str(exc))


class XlsxParseThread(QThread):
    notify_status_text = Signal(str)
    notify_error = Signal(str)
    notify_done = Signal(str)

    def __init__(self, file_path, parent=None):
        QThread.__init__(self, parent)
        self.filepath = file_path
        self.output_path = None

    # Opens and reads a file to parse the data
    def run(self):
        try:
            if not self.filepath:
                self.notify_status_text.emit('Please select a file')
                return

            FileReaders.to_excel(self.filepath)
            self.output_path = str(self.filepath + "_excel.xlsx")
            message = str(os.path.basename(self.filepath) + '_excel.xlsx created!')
            self.notify_status_text.emit(message)
            self.notify_done.emit(message)
        except Exception as exc:
            logging.exception("XLSX conversion failed")
            self.notify_error.emit(str(exc))


class SingleRecParseThread(QThread):
    notify_status_text = Signal(str)
    notify_error = Signal(str)
    notify_done = Signal(str)

    def __init__(self, file_path, rec_name, parent=None):
        QThread.__init__(self, parent)
        self.filepath = file_path
        self.rec_name = rec_name
        self.isExtract = False
        self.output_path = None

    def run(self):
        try:
            if not self.filepath:
                self.notify_status_text.emit('Please select a file')
                return

            self.isExtract = self.rec_name.endswith("_ZIP")
            if self.isExtract:
                self.rec_name = self.rec_name[:-4]

            output = FileReaders.rec_to_csv(self.filepath, self.rec_name, self.isExtract)
            if output:
                self.output_path = output
                message = os.path.basename(output) + " created!"
                self.notify_status_text.emit(message)
                self.notify_done.emit(message)
            else:
                self.notify_status_text.emit(
                    "No " + self.rec_name.upper() + " records found; no CSV written.")
                self.notify_done.emit("")
        except Exception as exc:
            logging.exception("Record extraction failed")
            self.notify_error.emit(str(exc))


class DiagParseThread(QThread):
    notify_status_text = Signal(str)
    notify_error = Signal(str)
    notify_done = Signal(str)

    def __init__(self, file_path, parent=None):
        QThread.__init__(self, parent)
        self.filepath = file_path
        self.output_path = None

    # Opens and reads a file to parse the data
    def run(self):
        try:
            if not self.filepath:
                self.notify_status_text.emit('Please select a file')
                return

            output_file_name = self.filepath
            FileReaders.to_ASCII(self.filepath)
            self.output_path = str(output_file_name + "_diag_log.csv")
            message = str(os.path.basename(output_file_name) + '_diag_log.csv created!')
            self.notify_status_text.emit(message)
            self.notify_done.emit(message)
        except Exception as exc:
            logging.exception("Diagnosis conversion failed")
            self.notify_error.emit(str(exc))

###################################################
