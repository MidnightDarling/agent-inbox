# Third-party notices

What each packaged program carries besides our own code, and under which licence. Our own code is under the MIT license ([LICENSE](LICENSE)).

## Howlbox.app for macOS

`Howlbox.app` is built by `build_macos.py` from the versions in `requirements-macos-app.txt`. It bundles the CPython it is built with (3.14 is what the READMEs ask for) and the libraries below, and is started by the PyInstaller bootloader. The licence texts, and the exact version of CPython, travel with the app in `Contents/Resources/Notices.txt`. The build stops if the app would hold a library that this list does not name, or lack one that it names.

- [CPython](https://github.com/python/cpython) and its bundled third-party components, among them OpenSSL and Zstandard, are covered by the Python distribution notices.
- [pywebview](https://github.com/r0x0r/pywebview), BSD 3-Clause. It shows the panel in the web engine that macOS itself provides; no browser is bundled.
- [bottle](https://github.com/bottlepy/bottle), MIT, [proxy_tools](https://github.com/jtushman/proxy_tools), MIT, and [typing_extensions](https://github.com/python/typing_extensions), PSF-2.0. pywebview needs them.
- [PyObjC](https://github.com/ronaldoussoren/pyobjc), MIT: pyobjc-core, pyobjc-framework-Cocoa, pyobjc-framework-WebKit and pyobjc-framework-UniformTypeIdentifiers.
- [PyInstaller](https://github.com/pyinstaller/pyinstaller) includes a bootloader distribution exception.
- [Switzer](https://www.fontshare.com/fonts/switzer) by the Indian Type Foundry, for the panel's Latin letters and figures, under the ITF Free Font License 2.0. The app carries it unchanged, with the licence beside it in `panel/fonts/switzer/`. That licence does not allow handing the typeface on by itself or changing it, so it is not in this repository; the build fetches it from its maker.
- The panel's other typefaces, Workbench, Inter and JetBrains Mono, are under the SIL Open Font License; the texts are beside them in `panel/fonts/` and in the app. So are Noto Sans SC and Noto Sans TC (Source Han Sans) in Light and Medium, cut down from [google/fonts](https://github.com/google/fonts) to the characters in common use, and Noto Serif SC and Noto Serif TC (Source Han Serif) in bold, from [notofonts/noto-cjk](https://github.com/notofonts/noto-cjk), of which the app carries only the characters of the hall's headings in Simplified and in Traditional Chinese.
- The pieces in `gallery/` are in the app. Each carries its author's name.

No recordings are distributed. The app's icon is our own figure. The small marks of the other apps in `panel/app-marks/` (Claude, ChatGPT, Antigravity, Hermes, Grok and Muse) are in the app only to name those apps beside their replies; they belong to their makers, who neither made nor endorse Howlbox.
