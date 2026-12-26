"""Draw the app's icon.

    python3 -B scripts/macos/image/draw.py

Run it on a Mac after changing icon.html, icon.css or the Dock picture, and commit icon.png and drawn.sha256 with the
change. The build only takes the icon as it is. It needs Google Chrome, or another Chromium named by CHROME; one that
does not know `corner-shape` would give the icon plain round corners. Chrome 156 was used.
"""
from contextlib import suppress
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
# How long Chrome is given for the picture, in seconds.
PATIENCE = 60
CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")

# Everything the icon is drawn from, and the file that says what it was when it was drawn.
SOURCES = [HERE / "icon.html", HERE / "icon.css", ROOT / "panel" / "icon" / "agent-inbox.png"]
STAMP = HERE / "drawn.sha256"


def stamp():
    """One figure for all the sources. Lines may end the Windows way in a checkout there, which changes no picture."""
    whole = sha256()
    for source in SOURCES:
        held = source.read_bytes()
        whole.update(sha256(held if source.suffix == ".png" else held.replace(b"\r\n", b"\n")).digest())
    return whole.hexdigest()


def whole(picture):
    """The picture, if it is a PNG from its first byte to its last. A half one must not take the place of a good one."""
    if not (picture.startswith(b"\x89PNG\r\n\x1a\n") and picture.endswith(b"IEND\xaeB`\x82")):
        raise SystemExit("Chrome made no whole picture of icon.html.")
    return picture


def icon(folder):
    """The icon as a photograph of its page, see-through where nothing is drawn."""
    target = folder / "icon.png"
    # What counts is the picture and not how Chrome ended: on its way out it now and then hangs, with the picture long written.
    with suppress(subprocess.TimeoutExpired):
        subprocess.run([CHROME, "--headless=new", f"--user-data-dir={folder / 'profile'}", "--hide-scrollbars", "--window-size=1024,1024",
                        "--force-device-scale-factor=1", "--default-background-color=00000000", f"--screenshot={target}",
                        (HERE / "icon.html").as_uri()], capture_output=True, timeout=PATIENCE)
    return whole(target.read_bytes() if target.is_file() else b"")


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        picture = icon(Path(name))
    (HERE / "icon.png").write_bytes(picture)
    STAMP.write_text(stamp() + "\n", encoding="utf8", newline="\n")


if __name__ == "__main__":
    main()
