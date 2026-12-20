"""The hall: every piece of the gallery along one dark corridor, to be walked and looked at again."""
import logging
import os
from pathlib import Path
import subprocess
import sys

import panel_gallery
import panel_guest

PAGE = Path(__file__).resolve().parent / "hall" / "index.html"
# The share of the screen the hall takes where it is not given all of it, and the seconds its page is given to show itself.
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

    def __init__(self, language, theirs, arrived, over):
        self._language = language
        self._theirs = theirs
        self._arrived = arrived
        self._over = over

    def hall(self):
        """Everything on the walls."""
        try:
            pieces = panel_gallery.search(self._theirs)
        except Exception as error:
            # The user's gallery does not answer. Ours hangs all the same.
            logging.warning("Only our own pieces hang in the hall this time: %s", type(error).__name__)
            pieces = panel_gallery.gallery(panel_gallery.OWN)
        return {"language": self._language, "pieces": pieces}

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


def open_window(language, theirs, screen, arrived, over):
    """Open the hall. `arrived` is called once it can be seen, `over` once when the visitor has left."""
    there = []

    def here():
        there.append(True)
        arrived()

    size = round(screen.width * SHARE), round(screen.height * SHARE)
    return panel_guest.open_window(PAGE, lambda end: HallBridge(language, theirs, here, end), size, screen, over, PATIENCE,
                                   stuck=lambda: not there, focus=True, full=True)
