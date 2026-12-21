# Agent Inbox for Windows

Agent Inbox source is distributed under MITNC-1.0; third-party components retain their own licenses. Its three short sound cues are synthesized by alerts.py. No recordings or Windows notification assets are distributed. Brand icons are obtained from the user's installed applications at runtime.

The executable bundles CPython, psutil, pywin32, Qt 6, PySide6 Essentials and Shiboken6, with the PyInstaller bootloader. The executable includes Notices.txt alongside the extracted libraries while it runs.

- [CPython](https://github.com/python/cpython/tree/v3.14.2) and its bundled third-party components are covered by the Python distribution notices.
- [psutil](https://github.com/giampaolo/psutil) and [pywin32](https://github.com/mhammond/pywin32) are covered by their respective license texts.
- [PyInstaller](https://github.com/pyinstaller/pyinstaller) includes a bootloader distribution exception.
- This distribution uses unmodified Qt 6.11.1 libraries and Qt for Python 6.11.1 under the GNU Lesser General Public License version 3. The LGPL and GPL texts are in the licenses directory. Sources are available from [Qt Base](https://code.qt.io/cgit/qt/qtbase.git/?h=v6.11.1), [Qt SVG](https://code.qt.io/cgit/qt/qtsvg.git/?h=v6.11.1), [Qt image formats](https://code.qt.io/cgit/qt/qtimageformats.git/?h=v6.11.1) and [Qt for Python](https://code.qt.io/cgit/pyside/pyside-setup.git/?h=v6.11.1). See also the [Qt source archive](https://download.qt.io/archive/qt/6.11/6.11.1/submodules/).
- To use modified compatible libraries, install your replacement packages in a Python environment and run inbox.pyw from the matching source release or rebuild with build_windows.py. No restrictions on modification or reverse engineering for debugging such modifications are imposed by Agent Inbox.

Microsoft runtime components retain their respective licensing terms.
