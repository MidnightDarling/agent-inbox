# Third-party notices

What each packaged program carries besides our own code, and under which licence. Our own code is under the MIT license ([LICENSE](LICENSE)).

## Agent Inbox for Windows

Agent Inbox is distributed under the MIT license. Its three short sound cues are synthesized by alerts.py. No recordings or Windows notification assets are distributed. Brand icons are obtained from the user's installed applications at runtime.

The executable bundles CPython, psutil, pywin32, Qt 6, PySide6 Essentials and Shiboken6, with the PyInstaller bootloader. The executable includes Notices.txt alongside the extracted libraries while it runs.

- [CPython](https://github.com/python/cpython/tree/v3.14.2) and its bundled third-party components are covered by the Python distribution notices.
- [psutil](https://github.com/giampaolo/psutil) and [pywin32](https://github.com/mhammond/pywin32) are covered by their respective license texts.
- [PyInstaller](https://github.com/pyinstaller/pyinstaller) includes a bootloader distribution exception.
- This distribution uses unmodified Qt 6.11.1 libraries and Qt for Python 6.11.1 under the GNU Lesser General Public License version 3. The LGPL and GPL texts are in the licenses directory. Sources are available from [Qt Base](https://code.qt.io/cgit/qt/qtbase.git/?h=v6.11.1), [Qt SVG](https://code.qt.io/cgit/qt/qtsvg.git/?h=v6.11.1), [Qt image formats](https://code.qt.io/cgit/qt/qtimageformats.git/?h=v6.11.1) and [Qt for Python](https://code.qt.io/cgit/pyside/pyside-setup.git/?h=v6.11.1). See also the [Qt source archive](https://download.qt.io/archive/qt/6.11/6.11.1/submodules/).
- To use modified compatible libraries, install your replacement packages in a Python environment and run inbox.pyw from the matching source release or rebuild with build_windows.py. No restrictions on modification or reverse engineering for debugging such modifications are imposed by Agent Inbox.

Microsoft runtime components retain their respective licensing terms.

## Howlbox.app for macOS

`Howlbox.app` is built by `build_macos.py` from the versions in `requirements-macos-app.txt`. It bundles the CPython it is built with (3.14 is what the READMEs ask for) and the libraries below, and is started by the PyInstaller bootloader. The licence texts, and the exact version of CPython, travel with the app in `Contents/Resources/Notices.txt`. The build stops if the app would hold a library that this list does not name, or lack one that it names.

- [CPython](https://github.com/python/cpython) and its bundled third-party components, among them OpenSSL and Zstandard, are covered by the Python distribution notices.
- [pywebview](https://github.com/r0x0r/pywebview), BSD 3-Clause. It shows the panel in the web engine that macOS itself provides; no browser is bundled.
- [bottle](https://github.com/bottlepy/bottle), MIT, [proxy_tools](https://github.com/jtushman/proxy_tools), MIT, and [typing_extensions](https://github.com/python/typing_extensions), PSF-2.0. pywebview needs them.
- [PyObjC](https://github.com/ronaldoussoren/pyobjc), MIT: pyobjc-core, pyobjc-framework-Cocoa, pyobjc-framework-WebKit and pyobjc-framework-UniformTypeIdentifiers.
- [PyInstaller](https://github.com/pyinstaller/pyinstaller) includes a bootloader distribution exception.
- The panel's typefaces, Workbench, Inter and JetBrains Mono, are under the SIL Open Font License; the texts are beside them in `panel/fonts/` and in the app.
- The pieces in `gallery/` are in the app. Each carries its author's name.

No recordings are distributed. The app's icon is our own figure. The small marks of the other apps in `panel/app-marks/` (Claude, ChatGPT, Antigravity, Kimi, ZCode, Hermes and Grok) are in the app only to name those apps beside their replies; they belong to their makers, who neither made nor endorse Howlbox.
