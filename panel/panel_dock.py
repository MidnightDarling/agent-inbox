"""The picture the panel shows in the Dock."""
import logging
from pathlib import Path
import sys

ICON = Path(__file__).resolve().parent / "icon" / "agent-inbox.png"


def dress(icon=ICON, platform=sys.platform):
    """Show the panel's own picture in the Dock in place of Python's. Returns whether it was done.

    Only a Mac has a Dock: elsewhere, and where the picture is missing, nothing happens.
    """
    if platform != "darwin" or not icon.is_file():
        return False
    import AppKit

    picture = AppKit.NSImage.alloc().initWithContentsOfFile_(str(icon))
    if picture is None or not picture.isValid():
        logging.warning("The Dock picture %s could not be read", icon.name)
        return False
    AppKit.NSApplication.sharedApplication().setApplicationIconImage_(picture)
    return True
