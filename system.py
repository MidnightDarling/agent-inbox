"""Everything that differs between operating systems is reached through this module."""
import sys

if sys.platform == "win32":
    from system_windows import *
elif sys.platform == "darwin":
    from system_macos import *
else:
    from system_other import *
