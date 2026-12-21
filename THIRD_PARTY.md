# Third-party notices

What each packaged program carries besides our own code, and under which licence. Our own code is under the MIT license ([LICENSE](LICENSE)).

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
