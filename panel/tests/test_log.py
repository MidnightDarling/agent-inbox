"""The panel's log holds what goes wrong from the first moment of a start. Made-up records in throwaway folders."""
import logging
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app
from test_moving import HISTORY, Moving
from test_service import no_history


class Log(Moving):
    def test_what_goes_wrong_while_moving_in_is_in_the_log_and_so_is_all_that_goes_wrong_later(self):
        window = Mock()
        window.events.loaded = window.events.closed = Mock(__iadd__=lambda event, handler: event)
        webview = Mock(screens=[Mock()], settings={}, create_window=Mock(return_value=window))
        with patch.object(logging.root, "handlers", []) as handlers, patch.dict(sys.modules, webview=webview), no_history(self.old / HISTORY):
            try:
                app.create(["--no-wake"])
                logging.warning("Something later")
            finally:
                for handler in handlers:
                    handler.close()
        said = (self.new / app.LOG).read_text("utf8") if (self.new / app.LOG).is_file() else ""
        self.assertIn(HISTORY, said)
        self.assertIn("DatabaseError", said)
        self.assertIn("Something later", said)


if __name__ == "__main__":
    unittest.main()
