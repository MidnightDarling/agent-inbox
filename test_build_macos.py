"""What build_macos.py decides before the packaging tool runs. Nothing is built here, so this runs on any system."""
from hashlib import sha256
from importlib.metadata import PackageNotFoundError
import json
from pathlib import Path
import posixpath
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import alerts
import build_macos

ROOT = Path(__file__).resolve().parent
# How a page, a style sheet and a script name another file.
REFERENCES = {".html": re.compile(r'(?:src|href)="([^"]+)"'), ".css": re.compile(r"""url\(\s*["']?([^"')]+)["']?\s*\)"""),
              ".js": re.compile(r"""(?:from|import)\s*\(?\s*['"](\.{1,2}/[^'"]+)['"]""")}


def checkout(test):
    """The files that go into the app. Only a git checkout knows them."""
    if not (ROOT / ".git").exists():
        test.skipTest("not a git checkout")
    return build_macos.shipped(build_macos.tracked(*build_macos.FOLDERS, *build_macos.ALONE))


def referred(name):
    """The files that `name` refers to, as paths from the repository's root. Links to elsewhere are no files."""
    pattern = REFERENCES.get(Path(name).suffix)
    found = pattern.findall((ROOT / name).read_text("utf8")) if pattern else []
    return {posixpath.normpath(posixpath.join(posixpath.dirname(name), target.split("#")[0].split("?")[0]))
            for target in found if ":" not in target and not target.startswith("#")}


class Contents(unittest.TestCase):
    def test_tests_documents_and_the_marks_stay_out_and_a_new_folder_goes_in(self):
        files = ["gallery/a.howl.txt", "panel/app.py", "panel/first/index.html", "panel/icon/agent-inbox.png",
                 "panel/icon/model.py", "panel/marks/claude.png", "panel/packaged.py", "panel/README.md",
                 "panel/requirements.txt", "panel/tests/test_window.py", "HOWL.md"]
        self.assertEqual(build_macos.shipped(files), ["gallery/a.howl.txt", "panel/app.py", "panel/first/index.html",
                                                      "panel/icon/agent-inbox.png", "HOWL.md"])

    def test_every_place_the_panel_looks_for_is_given_to_the_app(self):
        files = set(checkout(self))
        asked = subprocess.run([sys.executable, "-B", str(ROOT / "panel" / "packaged.py"), "--self-check"],
                               capture_output=True, text=True, check=True)
        for name, place in json.loads(asked.stdout)["places"].items():
            path = Path(place["path"])
            lying = path.relative_to(ROOT).as_posix()
            if path.is_dir():
                inside = [file for file in build_macos.tracked(lying)]
                self.assertTrue(inside, name)
                self.assertEqual(set(inside) - files, set(), name)
            else:
                self.assertIn(lying, files, name)

    def test_what_a_page_refers_to_is_given_to_the_app_except_the_marks(self):
        files = checkout(self)
        absent = {target for name in files for target in referred(name)} - set(files)
        self.assertTrue(absent, "the style sheet of the marks names the marks")
        self.assertEqual({target for target in absent if not target.startswith(build_macos.MARKS)}, set())

    def test_no_file_of_another_apps_mark_is_tracked_or_given_to_the_app(self):
        files = checkout(self)
        self.assertEqual([name for name in files if "/marks/" in name], [])
        self.assertEqual(build_macos.tracked(build_macos.MARKS.rstrip("/")), [])

    def test_the_icon_is_made_from_our_own_picture(self):
        self.assertEqual(build_macos.PICTURE, ROOT / "panel" / "icon" / "agent-inbox.png")
        self.assertTrue(build_macos.PICTURE.is_file())


class Libraries(unittest.TestCase):
    def test_a_pin_is_a_name_and_an_exact_version(self):
        self.assertEqual(build_macos.pins("# why\n\none==1.0\ntwo==2.5.1  # the tool\n"), {"one": "1.0", "two": "2.5.1"})

    def test_the_build_stops_at_a_library_installed_in_another_version_or_not_at_all(self):
        def version(name):
            if name == "gone":
                raise PackageNotFoundError(name)
            return "1.0"
        wrong = build_macos.unpinned({"same": "1.0", "other": "2.0", "gone": "1.0"}, version)
        self.assertEqual(wrong, ["other: 2.0 is asked for, 1.0 is installed", "gone: 1.0 is asked for, missing is installed"])

    def test_every_library_the_app_holds_or_is_built_with_is_pinned(self):
        pinned = build_macos.pins(build_macos.PINS.read_text("utf8"))
        self.assertEqual({build_macos.canonical(name) for name in build_macos.BUNDLED} - {build_macos.canonical(name) for name in pinned}, set())
        for version in pinned.values():
            self.assertRegex(version, r"^\d+(\.\d+)*$")

    def test_the_app_is_built_with_the_versions_the_panel_asks_for(self):
        pinned = build_macos.pins(build_macos.PINS.read_text("utf8"))
        # A line with a marker is for another system.
        asked = build_macos.pins("\n".join(line for line in (ROOT / "panel" / "requirements.txt").read_text("utf8").splitlines() if ";" not in line))
        self.assertTrue(asked)
        self.assertEqual({name: pinned.get(name) for name in asked}, asked)

    def test_a_library_nobody_named_and_a_named_one_that_is_missing_are_both_told(self):
        modules = [("webview.util", "/env/lib/site-packages/webview/util.py"), ("numpy/core.so", "/env/lib/site-packages/numpy/core.so"),
                   ("_pyi_helper", "/env/lib/site-packages/PyInstaller/fake-modules/_pyi_helper.py"), ("feeds", "/repository/feeds.py")]
        extra, missing = build_macos.strangers(modules, {"webview": ["pywebview"]})
        self.assertEqual(extra, ["numpy"])
        self.assertEqual(set(missing), {build_macos.canonical(name) for name in build_macos.BUNDLED} - {"pywebview", "pyinstaller"})

    def test_third_party_names_every_library_in_the_app(self):
        told = (ROOT / "THIRD_PARTY.md").read_text("utf8").lower()
        self.assertEqual([name for name in build_macos.BUNDLED if name.lower() not in told], [])

    def test_the_qt_panels_libraries_are_kept_out(self):
        self.assertLessEqual({"PySide6", "psutil"}, set(build_macos.EXCLUDED))


class Identity(unittest.TestCase):
    def test_the_app_carries_our_name_the_version_and_the_first_authors_line(self):
        about = build_macos.plist()
        self.assertEqual((about["CFBundleName"], about["CFBundleDisplayName"], about["CFBundleVersion"]), ("Howlbox", "Howlbox", alerts.VERSION))
        holder = next(line for line in (ROOT / "LICENSE").read_text("utf8").splitlines() if line.startswith("Copyright"))
        self.assertTrue(about["NSHumanReadableCopyright"].startswith(holder))

    def test_the_disk_image_is_named_after_the_version_and_the_kind_of_mac(self):
        self.assertEqual(build_macos.image_path("arm64").name, f"Howlbox-{alerts.VERSION}-arm64.dmg")

    def test_the_app_is_for_this_kind_of_mac_unless_another_is_named(self):
        with patch.object(build_macos.platform, "machine", return_value="arm64"):
            self.assertEqual(build_macos.kind([]), "arm64")
            self.assertEqual(build_macos.kind(["--check", "--arch=universal2"]), "universal2")

    def test_a_kind_of_mac_that_does_not_exist_builds_nothing(self):
        with patch.object(sys, "platform", "darwin"), patch.object(build_macos, "package", side_effect=AssertionError("built")), \
                patch.object(build_macos, "checks", side_effect=AssertionError("checked")), patch.object(sys, "stderr"):
            self.assertEqual(build_macos.main(["--arch=sparc"]), 2)

    def test_the_checksum_line_ends_the_unix_way(self):
        file = Path(self.enterContext(tempfile.TemporaryDirectory())) / "Howlbox.dmg"
        file.write_bytes(b"not a disk image")
        written = build_macos.checksum(file).read_bytes()
        self.assertEqual(written, sha256(b"not a disk image").hexdigest().encode() + b"  Howlbox.dmg\n")

    def test_on_another_system_nothing_is_built(self):
        with patch.object(sys, "platform", "win32"), patch.object(build_macos, "package", side_effect=AssertionError("built")), \
                patch.object(sys, "stderr"):
            self.assertEqual(build_macos.main([]), 2)


if __name__ == "__main__":
    unittest.main()
