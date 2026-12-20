"""Build one unsigned, windowed Windows x64 executable in dist/."""
from importlib.metadata import distribution
from pathlib import Path
import os
import runpy
import subprocess
import sys

from PySide6.QtWidgets import QApplication
from PyInstaller.utils.win32.versioninfo import (
    VSVersionInfo, FixedFileInfo, StringFileInfo, StringTable, StringStruct, VarFileInfo, VarStruct,
)

ROOT = Path(__file__).resolve().parent.parent.parent
# The shared readers, the version among them, live in src/howlbox.
SHARED = ROOT / "src" / "howlbox"
sys.path.insert(0, str(SHARED))

from alerts import VERSION  # noqa: E402



def metadata(folder):
    app = QApplication([])
    # Reuse the app's own tray artwork for the executable.
    icon = runpy.run_path(str(ROOT / "legacy" / "inbox.pyw"))["tray_icon"](0)
    if not icon.pixmap(64, 64).save(str(folder / "agent.ico"), "ICO"):
        raise RuntimeError("Could not write icon")
    version = tuple(map(int, VERSION.split("."))) + (0,)
    fields = {
        "FileDescription": "Agent Inbox for Windows", "ProductName": "Agent Inbox",
        "FileVersion": VERSION, "ProductVersion": VERSION, "CompanyName": "dunsberg",
        "InternalName": "AgentInbox", "OriginalFilename": "AgentInbox.exe",
        "LegalCopyright": "Copyright (c) 2026 dunsberg",
    }
    info = VSVersionInfo(
        ffi=FixedFileInfo(filevers=version, prodvers=version, mask=63, flags=0, OS=0x40004,
                          fileType=1, subtype=0, date=(0, 0)),
        kids=[StringFileInfo([StringTable("040904B0", [StringStruct(k, v) for k, v in fields.items()])]),
              VarFileInfo([VarStruct("Translation", [1033, 1200])])],
    )
    (folder / "version.txt").write_text(str(info), encoding="utf8")


def notices(folder):
    pieces = [Path("THIRD_PARTY.md").read_text(encoding="utf8"), Path("LICENSE").read_text(encoding="utf8")]
    files = [Path(sys.base_prefix) / "LICENSE.txt"]
    for pkg, suffix in [("psutil", "/LICENSE"), ("pywin32", "/licenses/win32/License.txt"),
                        ("pyinstaller", "/COPYING.txt")]:
        dist = distribution(pkg)
        files.append(next(p.locate() for p in dist.files if str(p).endswith(suffix) and ".dist-info/" in str(p)))
    files.extend(sorted(Path("licenses").glob("*.txt")))
    for path in files:
        pieces.append(path.name + "\n\n" + path.read_text(encoding="utf8", errors="replace"))
    (folder / "Notices.txt").write_text("\n\n".join(pieces), encoding="utf8")


if __name__ == "__main__":
    os.chdir(ROOT)
    folder = ROOT / "build" / "metadata"
    folder.mkdir(exist_ok=True, parents=True)
    metadata(folder)
    notices(folder)
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--onefile",
        "--noconfirm", "--noupx", "--windowed", "--name", "AgentInbox",
        "--specpath", "build", "--icon", str(folder / "agent.ico"),
        "--version-file", str(folder / "version.txt"),
        "--paths", str(SHARED),
        "--add-data", f"{SHARED / 'antigravity.ps1'}:.",
        "--add-data", f"{SHARED / 'sidebar.ps1'}:.",
        "--add-data", f"{SHARED / 'question_view.ps1'}:.",
        "--add-data", f"{folder / 'Notices.txt'}:.",
        str(ROOT / "legacy" / "inbox.pyw"),
    ], check=True)
