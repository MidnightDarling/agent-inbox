"""The hall: every piece of the gallery along one dark corridor, to be walked and looked at again."""
import os
from pathlib import Path
import subprocess
import sys

import panel_gallery
import panel_guest

PAGE = Path(__file__).resolve().parent / "hall" / "index.html"
# The share of the screen the hall takes, and the seconds its page is given to show itself.
SHARE, PATIENCE = .94, 12


def show_folder(folder, platform=sys.platform):
    """Make the user's gallery folder, if need be, and show it in the system's file manager."""
    folder.mkdir(parents=True, exist_ok=True)
    if platform == "win32":
        os.startfile(folder)
    else:
        subprocess.Popen(["open" if platform == "darwin" else "xdg-open", str(folder)])


class HallBridge:
    """What the hall's page may ask: for the pieces, for the panel to step aside, to see the folder for new ones, and to leave."""

    def __init__(self, language, arrived, over):
        self._language = language
        self._arrived = arrived
        self._over = over

    def hall(self):
        """Everything on the walls."""
        return {"language": self._language, "pieces": panel_gallery.gallery(panel_gallery.OWN, panel_gallery.added())}

    def here(self):
        """The hall can be seen, so the panel can step aside."""
        self._arrived()
        return True

    def folder(self):
        show_folder(panel_gallery.added())
        return True

    def leave(self):
        self._over()
        return True


def open_window(language, screen, arrived, over):
    """Open the hall. `arrived` is called once it can be seen, `over` once when the visitor has left."""
    there = []

    def here():
        there.append(True)
        arrived()

    size = round(screen.width * SHARE), round(screen.height * SHARE)
    return panel_guest.open_window(PAGE, lambda end: HallBridge(language, here, end), size, screen, over, PATIENCE,
                                   stuck=lambda: not there, focus=True)
