"""Sizing and placing the macOS window in one step: the parts that can be checked without a window."""
from pathlib import Path
import sys
import threading
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import panel_frame


class Frame:
    """A frame as the system gives it: a place counted from the lower left, and a size."""

    def __init__(self, x, y, width, height):
        self.origin, self.size = Mock(x=x, y=y), Mock(width=width, height=height)


class PutTest(unittest.TestCase):
    def test_the_window_gets_its_left_edge_width_and_height_at_once_and_keeps_its_top_edge(self):
        frame = Frame(1238, 200, 472, 700)
        native = Mock(frame=lambda: frame)
        panel_frame.put(native, 1376, 334, 90)
        given, shown = native.setFrame_display_.call_args.args
        self.assertEqual((given.origin.x, given.size.width, given.size.height), (1376, 334, 90))
        self.assertEqual(given.origin.y + given.size.height, 200 + 700, "the top edge is where it was")
        self.assertIs(shown, True)
        native.setFrame_display_.assert_called_once()

    def test_the_edges_are_read_from_the_frame(self):
        self.assertEqual(panel_frame.edges(Mock(frame=lambda: Frame(-16, 0, 194, 90))), (-16, 194))


    def test_so_is_how_high_the_top_edge_lies(self):
        self.assertEqual(panel_frame.top(Mock(frame=lambda: Frame(-16, 983, 194, 90))), 1073)

class OnGuiTest(unittest.TestCase):
    def test_on_the_drawing_thread_itself_the_step_is_simply_taken(self):
        # Waiting there for itself would never end. The tests run on that thread.
        self.assertIs(threading.current_thread(), threading.main_thread())
        self.assertEqual(panel_frame.on_gui(lambda: "done"), "done")

    def helper(self, call_after):
        """Ask from another thread, with `call_after` in place of the system's way of handing work to the drawing thread."""
        answer = []
        helper = Mock(callAfter=call_after)
        with patch.dict(sys.modules, {"PyObjCTools": Mock(AppHelper=helper), "PyObjCTools.AppHelper": helper}):
            asker = threading.Thread(target=lambda: answer.append(panel_frame.on_gui(lambda: "done")))
            asker.start()
            asker.join(5)
        return answer

    def test_from_another_thread_the_step_is_handed_on_and_its_answer_waited_for(self):
        self.assertEqual(self.helper(lambda run: run()), ["done"])

    def test_a_step_the_drawing_thread_never_takes_is_answered_with_nothing_after_a_while(self):
        with patch.object(panel_frame, "WAIT", 0.05):
            self.assertEqual(self.helper(lambda run: None), [None])

    def test_a_step_that_fails_is_answered_with_nothing_and_written_down(self):
        def failing(run):
            run()

        answer = []
        helper = Mock(callAfter=failing)
        with patch.dict(sys.modules, {"PyObjCTools": Mock(AppHelper=helper), "PyObjCTools.AppHelper": helper}), \
                self.assertLogs(level="WARNING") as noted:
            asker = threading.Thread(target=lambda: answer.append(panel_frame.on_gui(lambda: 1 / 0)))
            asker.start()
            asker.join(5)
        self.assertEqual(answer, [None])
        self.assertIn("ZeroDivisionError", noted.output[0])


if __name__ == "__main__":
    unittest.main()
