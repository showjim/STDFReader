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

    window.close()
    app.quit()
    print("GUI smoke OK, platform=" + app.platformName())


if __name__ == "__main__":
    sys.exit(main())
