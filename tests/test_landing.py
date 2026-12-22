"""Where an address on the web leads, asked on a made-up server on this computer that notes down what it was asked."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import socket
import sys
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

import landing
import system_macos
import system_other
import system_windows

# What a request may say. Anything else in one could tell something about whoever asks.
MAY_SAY = {"user-agent": "Howlbox", "accept-language": "en", "accept": "text/html"}
# What the way there needs: which server is asked, and how the answer may be packed and the line be used. The last two
# differ between a Mac's own networking and Python's.
NEEDS = {"host", "accept-encoding", "connection"}


class MadeUp(BaseHTTPRequestHandler):
    """Leads from /latest to a release, as GitHub does, and tries to leave a cookie with whoever asks."""

    def answer(self):
        self.server.asked.append((self.command, self.path, {name.lower(): value for name, value in self.headers.items()}))
        code = {"/latest": 302, "/missing": 404, "/busy": 429}.get(self.path, 200)
        self.send_response(code)
        self.send_header("Set-Cookie", "who=somebody; Path=/")
        self.send_header("Content-Length", "0")
        if code == 302:
            self.send_header("Location", "/releases/tag/v1.1.0")
        self.end_headers()

    do_HEAD = do_GET = answer

    def log_message(self, *_):
        pass


class Server(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), MadeUp)
        self.server.asked = []
        self.here = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        # The proxy of whoever runs the tests has no part in them.
        self.enterContext(patch("urllib.request.getproxies", return_value={}))


class Landing(Server):
    """The way every system without one of its own takes, and Windows."""

    leads_to = staticmethod(landing.leads_to)
    where = landing

    def test_it_follows_an_address_to_where_it_ends_and_asks_for_no_page(self):
        self.assertEqual(self.leads_to(self.here + "/latest"), self.here + "/releases/tag/v1.1.0")
        self.assertEqual([(method, path) for method, path, _ in self.server.asked], [("HEAD", "/latest"), ("HEAD", "/releases/tag/v1.1.0")])

    def test_a_request_says_nothing_about_whoever_asks_and_brings_no_cookie_back(self):
        self.leads_to(self.here + "/latest")
        self.leads_to(self.here + "/latest")
        self.assertEqual(len(self.server.asked), 4)
        for _, path, said in self.server.asked:
            with self.subTest(path):
                self.assertEqual({name: value for name, value in said.items() if name not in NEEDS}, MAY_SAY)

    def test_an_answer_that_leads_nowhere_is_an_answer_all_the_same(self):
        for path in ("/missing", "/busy"):
            self.assertEqual(self.leads_to(self.here + path), self.here + path)

    def test_no_answer_is_an_error(self):
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            nobody = f"http://127.0.0.1:{free.getsockname()[1]}/latest"
        with self.assertRaises(OSError):
            self.leads_to(nobody)

    def test_a_server_that_says_nothing_is_given_up(self):
        with socket.socket() as silent, patch.object(self.where, "PATIENCE", .3):
            silent.bind(("127.0.0.1", 0))
            silent.listen()
            began = time.monotonic()
            with self.assertRaises(OSError):
                self.leads_to(f"http://127.0.0.1:{silent.getsockname()[1]}/latest")
            self.assertLess(time.monotonic() - began, 5)


@unittest.skipUnless(sys.platform == "darwin" and importlib.util.find_spec("Foundation"), "asks through the Mac's own networking")
class LandingOnAMac(Landing):
    """The same through the networking of macOS itself, where the library that reaches it is installed."""

    leads_to = staticmethod(system_macos.leads_to)
    where = system_macos


class Backends(unittest.TestCase):
    def test_windows_and_the_others_take_the_common_way(self):
        self.assertIs(system_windows.leads_to, landing.leads_to)
        self.assertIs(system_other.leads_to, landing.leads_to)

    def ask(self, error=None, answers=True):
        """Ask through a made-up Foundation. Answers it, its session, and what came of asking."""
        foundation, session = MagicMock(), MagicMock()

        def task(request, done):
            response = SimpleNamespace(URL=lambda: SimpleNamespace(absoluteString=lambda: "https://example.com/there"))
            return SimpleNamespace(resume=lambda: done(None, None if error else response, error) if answers else None)
        session.dataTaskWithRequest_completionHandler_.side_effect = task
        foundation.NSURLSession.sessionWithConfiguration_.return_value = session
        with patch.dict(sys.modules, Foundation=foundation, objc=MagicMock()), patch.object(system_macos, "PATIENCE", 0.01):
            try:
                came = system_macos.leads_to("https://example.com/latest")
            except OSError as failure:
                came = failure
        return foundation, session, came

    def test_on_a_mac_nothing_of_a_look_is_kept_and_only_the_head_is_asked_for(self):
        foundation, session, came = self.ask()
        self.assertEqual(came, "https://example.com/there")
        foundation.NSURLSessionConfiguration.ephemeralSessionConfiguration.assert_called_once_with()
        setup = foundation.NSURLSessionConfiguration.ephemeralSessionConfiguration.return_value
        setup.setHTTPAdditionalHeaders_.assert_called_once_with(landing.SAID)
        setup.setHTTPShouldSetCookies_.assert_called_once_with(False)
        setup.setURLCache_.assert_called_once_with(None)
        setup.setTimeoutIntervalForRequest_.assert_called_once_with(.01)
        foundation.NSMutableURLRequest.requestWithURL_.return_value.setHTTPMethod_.assert_called_once_with("HEAD")
        session.invalidateAndCancel.assert_called_once_with()

    def test_on_a_mac_an_error_and_no_answer_in_time_are_errors_and_the_session_is_let_go(self):
        for case in ({"error": "offline"}, {"answers": False}):
            with self.subTest(case):
                _, session, came = self.ask(**case)
                self.assertIsInstance(came, OSError)
                session.invalidateAndCancel.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
