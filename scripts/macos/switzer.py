"""Fetch Switzer, the typeface of the panel's Latin letters and figures, from its maker.

    python3 -B scripts/macos/switzer.py                          from the maker's site
    python3 -B scripts/macos/switzer.py Switzer_Complete.zip     from a copy of its package kept earlier

Its licence lets an app carry it, but neither a repository nor a changed copy of it, so git passes over its folder and the
build fetches it (build_macos.py). From source the panel is in Inter until this has been run once. What is fetched has
to be, byte for byte, the files named here. A newer version of the typeface is looked at first and then named here.
"""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess
import sys
from zipfile import BadZipFile, ZipFile
from zlib import error as Damaged

ROOT = Path(__file__).resolve().parents[2]
SOURCE = "https://api.fontshare.com/v2/fonts/download/switzer"
# Where each file goes, where it lies in the package, and its SHA-256.
FILES = {
    "panel/fonts/switzer/Switzer-Variable.woff2": ("Switzer_Complete/Fonts/WEB/fonts/Switzer-Variable.woff2",
                                                   "d1bf801ffb1a6096def70a7c532255722ad87d948b13a8a586e342f7091f8ee4"),
    "panel/fonts/switzer/FFL.txt": ("Switzer_Complete/License/FFL.txt",
                                    "145e7fe2429a3336ba215c070ef722000e01348a3e1baaa127e871bb5012f554"),
}


def wrong(root=ROOT):
    """The files that are not there as named above."""
    return [name for name, (_, figure) in FILES.items()
            if not (root / name).is_file() or sha256((root / name).read_bytes()).hexdigest() != figure]


def package():
    """The maker's package. curl asks for it, as it knows whom this system trusts and Python from python.org does not."""
    return subprocess.run(["curl", "-fsSL", "--retry", "3", "--max-time", "120", SOURCE], check=True, stdout=subprocess.PIPE).stdout


def fetch(root=ROOT, package=package):
    """Put the files in their places unless they are there already. Nothing is written if one is not as named above."""
    if not wrong(root):
        return
    try:
        with ZipFile(BytesIO(package())) as held:
            files = {name: held.read(member) for name, (member, _) in FILES.items()}
    except (OSError, subprocess.CalledProcessError, BadZipFile, Damaged, KeyError) as error:
        raise SystemExit(f"Switzer could not be fetched: {error}") from error
    other = [name for name, data in files.items() if sha256(data).hexdigest() != FILES[name][1]]
    if other:
        raise SystemExit(f"The package of Switzer holds other files than scripts/macos/switzer.py names (RELEASE.md says what to do): {', '.join(other)}")
    for name, data in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(data)


if __name__ == "__main__":
    fetch(package=Path(sys.argv[1]).read_bytes if len(sys.argv) > 1 else package)
    print("Switzer is in", (ROOT / next(iter(FILES))).parent, file=sys.stderr)
