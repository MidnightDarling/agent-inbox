"""Starting at sign-in, as far as the platform layer and the panel share it: the option the entry starts the panel with, and why a
system will not start it, where that is for the user to put right.

The platform layer raises the errors from `set_startup`, and the panel has words for each (`panel_startup.py`).
"""

# Only macOS needs to be told from a start by the user (`open_already`).
OPTION = "--at-sign-in"


class TooLong(OSError):
    """The way to the program is longer than Windows can note down for this."""


class NotInstalled(OSError):
    """The app runs from a disk image, or from where macOS opens a download that was never moved. It will not be there at the next sign-in."""


class SwitchedOff(OSError):
    """The user has switched the entry off in the system's own settings, and only there it can be allowed again."""
