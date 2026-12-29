"""Fetching the typeface that may not lie in the repository. Nothing is asked of the network here."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile

import switzer

ROOT = Path(__file__).resolve().parent.parent
HELD = {"a/face.woff2": b"a face", "a/FFL.txt": b"a licence"}
FILES = {f"fonts/{Path(name).name}": (name, sha256(data).hexdigest()) for name, data in HELD.items()}


def packed(held):
    packet = BytesIO()
    with ZipFile(packet, "w", ZIP_DEFLATED) as files:
        for name, data in held.items():
            files.writestr(name, data)
    return packet.getvalue()


class Fetching(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        named = patch.object(switzer, "FILES", FILES)
        named.start()
        self.addCleanup(named.stop)

    def test_the_files_are_put_in_their_places_as_they_came(self):
        self.assertEqual(switzer.wrong(self.root), list(FILES))
        switzer.fetch(self.root, lambda: packed(HELD))
        self.assertEqual(switzer.wrong(self.root), [])
        self.assertEqual((self.root / "fonts" / "face.woff2").read_bytes(), b"a face")

    def test_what_is_there_already_is_not_asked_for_again(self):
        switzer.fetch(self.root, lambda: packed(HELD))
        switzer.fetch(self.root, lambda: self.fail("asked again"))

    def test_a_file_that_was_changed_here_is_fetched_anew(self):
        switzer.fetch(self.root, lambda: packed(HELD))
        (self.root / "fonts" / "face.woff2").write_bytes(b"another face")
        self.assertEqual(switzer.wrong(self.root), ["fonts/face.woff2"])
        switzer.fetch(self.root, lambda: packed(HELD))
        self.assertEqual(switzer.wrong(self.root), [])

    def test_another_version_is_refused_and_nothing_is_written(self):
        with self.assertRaisesRegex(SystemExit, "other files.*fonts/face.woff2"):
            switzer.fetch(self.root, lambda: packed({**HELD, "a/face.woff2": b"a newer face"}))
        self.assertEqual(list(self.root.iterdir()), [])

    def test_a_package_that_cannot_be_had_or_read_is_told(self):
        def refused():
            raise subprocess.CalledProcessError(22, "curl")
        # The first file's own bytes follow its header and name; 0xff is no beginning of packed data.
        start = 30 + len("a/face.woff2")
        damaged = packed(HELD)[:start] + b"\xff" + packed(HELD)[start + 1:]
        for package in (refused, lambda: b"no package", lambda: damaged, lambda: packed({"a/FFL.txt": b"a licence"})):
            with self.assertRaisesRegex(SystemExit, "could not be fetched"):
                switzer.fetch(self.root, package)
        self.assertEqual(list(self.root.iterdir()), [])


class Asking(unittest.TestCase):
    def test_what_curl_says_reaches_whoever_runs_it(self):
        with patch.object(switzer.subprocess, "run") as run:
            switzer.package()
        self.assertEqual((run.call_args.kwargs["check"], run.call_args.kwargs.get("stderr"), run.call_args.kwargs.get("capture_output")), (True, None, None))

    @unittest.skipIf(not switzer.wrong(), "Switzer is here already, so no package is opened")
    def test_a_copy_kept_earlier_is_taken_only_if_it_holds_the_same_files(self):
        with tempfile.TemporaryDirectory() as folder:
            kept = Path(folder) / "kept.zip"
            kept.write_bytes(packed({member: b"other" for member, _ in switzer.FILES.values()}))
            told = subprocess.run([sys.executable, "-B", switzer.__file__, str(kept)], capture_output=True, text=True)
        self.assertEqual(told.returncode, 1)
        self.assertIn("other files", told.stderr)


class Keeping(unittest.TestCase):
    def test_git_passes_over_it_as_its_licence_asks(self):
        if not (ROOT / ".git").exists():
            self.skipTest("not a git checkout")
        for name in switzer.FILES:
            self.assertEqual(subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", name]).returncode, 0, name)
        tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--", "*witzer*.woff2", "*witzer*.ttf", "*witzer*.otf"], capture_output=True, text=True, check=True)
        self.assertEqual(tracked.stdout, "")


if __name__ == "__main__":
    unittest.main()
