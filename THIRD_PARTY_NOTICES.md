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
