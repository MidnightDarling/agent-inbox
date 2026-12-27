"""Nobody is at work while a test runs, unless the test says so.

The panel looks at who is at work in the records of the connected apps. In a test those would be the real ones of the computer
it runs on: they are nobody's test data, and somebody who begins to work meanwhile changes what the page is told.
"""
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import service  # noqa: F401  (first: it puts the shared readers on the search path)
import panel_steps


class Nobody:
    """Stands in for the look at who is at work in one app, and opens no record."""

    def look(self, *_):
        return ()


def nobody_at_work(test):
    """For as long as `test` lasts, nobody is at work in any app. What a test puts in an app's place afterwards goes before this."""
    for module in panel_steps.WORKING.values():
        test.enterContext(patch.object(module, "Working", Nobody))
