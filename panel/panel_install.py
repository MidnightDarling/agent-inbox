"""Installing Howlbox without a window: the app, the folder it goes into and the howl float over the desktop.

This is what opens when the app is opened where it was unpacked, which is no place for it to stay. The user pulls
the app onto the folder; it is copied there (panel_place.py), and once they have gone on from its page, opened. Escape, or a
press where nothing is, ends it, and nothing is installed.

    panel/.venv/bin/python -B panel/panel_install.py

shows it from source as a rehearsal: nothing is copied and nothing is opened.
"""
import base64
import logging
from pathlib import Path
import sys
import threading
import time

import panel_closing
import panel_guest
import panel_place

PAGE = Path(__file__).resolve().parent / "install" / "index.html"
# The app's own picture, for the rehearsal.
ICON = PAGE.parent.parent.parent / "scripts" / "macos" / "image" / "icon.png"
# The side of a picture in px, how long the rehearsal takes over its copy, and how long the page has to show itself before
# its window goes, in seconds.
SIDE, COPYING, PATIENCE = 512, .6, 15


def wanted(arguments, platform=sys.platform):
    """Whether this start is an installer: the finished app, on a Mac, opened from where it cannot stay and asked for nothing else."""
    if platform != "darwin" or arguments:
        return False
    import system_macos

    return system_macos.not_installed()


def address(picture):
    """A picture as an address that holds all of it: the page may read no other file."""
    return "data:image/png;base64," + base64.b64encode(picture).decode("ascii")


def shown(path):
    """A file's picture as the Finder shows it."""
    import AppKit

    icon = AppKit.NSWorkspace.sharedWorkspace().iconForFile_(str(path))
    drawn = AppKit.NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(
        None, SIDE, SIDE, 8, 4, True, False, AppKit.NSDeviceRGBColorSpace, 0, 0)
    AppKit.NSGraphicsContext.saveGraphicsState()
    AppKit.NSGraphicsContext.setCurrentContext_(AppKit.NSGraphicsContext.graphicsContextWithBitmapImageRep_(drawn))
    icon.drawInRect_(((0, 0), (SIDE, SIDE)))
    AppKit.NSGraphicsContext.restoreGraphicsState()
    picture = drawn.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, {})
    return address(bytes(picture))


class InstallBridge:
    """What the page may ask: for its things, to say that it can be seen, to install, and to end.

    `put` installs and answers where the app is, and `opened` opens it there.
    """

    def __init__(self, things, over, put, opened):
        self._things, self._put, self._opened = things, put, opened
        self._over = panel_closing.once(over)
        self._end = panel_closing.once(self._open)
        self._place = None
        # Held while the app is put into its place. Whoever ends the page first has it installed nothing.
        self._busy, self._left = threading.Lock(), False
        self.seen = False

    def begin(self):
        return self._things

    def here(self):
        """The page can be seen, and be left."""
        self.seen = True
        return True

    def closing(self):
        """Whether the window may go: not in the middle of an exchange, when the app might be left without its place.

        Command-Q closes it past the page. What was installed is opened all the same.
        """
        if self._busy.locked():
            return False
        self._open_installed()
        return True

    def install(self):
        """Install, and answer whether it is, or why not."""
        if self._left or not self._busy.acquire(blocking=False):
            return {"installed": False, "why": panel_place.KEPT, "version": None}
        try:
            self._place = self._put()
        except panel_place.Refused as refused:
            return {"installed": False, "why": refused.why, "version": refused.version}
        except Exception as error:
            logging.warning("Howlbox could not be installed: %s", type(error).__name__)
            return {"installed": False, "why": panel_place.KEPT, "version": None}
        finally:
            self._busy.release()
        return {"installed": True}

    def _open(self):
        try:
            self._opened(self._place)
        except Exception as error:
            logging.warning("The installed app could not be opened: %s", type(error).__name__)

    def _open_installed(self):
        """Open what was installed, once: the one before was asked to quit for it."""
        if self._place:
            self._end()

    def done(self):
        """The page is over, however it came to that."""
        self._left = True
        self._open_installed()
        self._over()
        return True


def main():
    """Show the installer and answer 0 once it is over. From source it only rehearses."""
    import languages
    import webview

    if getattr(sys, "frozen", False):
        app = Path(sys.executable).resolve().parent.parent.parent
        folder = panel_place.destination(panel_place.folders())
        picture, opened = shown(app), panel_place.open_app

        def put():
            return panel_place.put(app, panel_place.destination(panel_place.folders()))
    else:
        folder, picture, opened = Path("/Applications"), address(ICON.read_bytes()), lambda app: None

        def put():
            time.sleep(COPYING)
            return folder
    # An own folder that is not there yet looks like the one everybody has.
    into = shown(folder if folder.is_dir() else "/Applications")
    things = {"app": picture, "folder": into, "language": languages.language(None)}
    screen, bridges = webview.screens[0], []

    def bridge(end):
        bridges.append(InstallBridge(things, end, put, opened))
        return bridges[0]

    window = panel_guest.open_window(PAGE, bridge, (screen.width, screen.height), screen, lambda: None, PATIENCE,
                                     stuck=lambda: not any(one.seen for one in bridges), focus=True)
    # The window library holds a window back, and with it the end of the program, where one that is asked answers False.
    window.events.closing += lambda: all(one.closing() for one in bridges)
    webview.start()
    return 0


if __name__ == "__main__":
    sys.path[:0] = [str(PAGE.parent.parent), str(PAGE.parent.parent.parent / "src" / "howlbox")]
    sys.exit(main())
