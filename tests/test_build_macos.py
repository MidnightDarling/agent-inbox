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

ROOT = Path(__file__).resolve().parent.parent
# How a page, a style sheet and a script name another file.
REFERENCES = {".html": re.compile(r'(?:src|href)="([^"]+)"'), ".css": re.compile(r"""url\(\s*["']?([^"')]+)["']?\s*\)"""),
              ".js": re.compile(r"""(?:from|import)\s*\(?\s*['"](\.{1,2}/[^'"]+)['"]""")}


def checkout(test):
    """The files that go into the app: the tracked ones, which only a git checkout knows, and Switzer."""
    if not (ROOT / ".git").exists():
        test.skipTest("not a git checkout")
    return [*build_macos.shipped(build_macos.tracked(*build_macos.FOLDERS, *build_macos.ALONE)), *build_macos.switzer.FILES]


def referred(name):
    """The files that `name` refers to, as paths from the repository's root. Links to elsewhere are no files."""
    pattern = REFERENCES.get(Path(name).suffix)
    found = pattern.findall((ROOT / name).read_text("utf8")) if pattern else []
    return {posixpath.normpath(posixpath.join(posixpath.dirname(name), target.split("#")[0].split("?")[0]))
            for target in found if ":" not in target and not target.startswith("#")}


class Contents(unittest.TestCase):
    def test_tests_and_documents_stay_out_and_the_marks_and_a_new_folder_go_in(self):
        files = ["gallery/a.howl.txt", "panel/app.py", "panel/app-marks/claude.png", "panel/first/index.html",
                 "panel/icon/agent-inbox.png", "panel/icon/model.py", "panel/packaged.py", "panel/README.md",
                 "panel/requirements.txt", "panel/tests/test_window.py", "HOWL.md"]
        self.assertEqual(build_macos.shipped(files), ["gallery/a.howl.txt", "panel/app.py", "panel/app-marks/claude.png",
                                                      "panel/first/index.html", "panel/icon/agent-inbox.png", "HOWL.md"])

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

    def test_everything_a_page_refers_to_is_given_to_the_app(self):
        files = checkout(self)
        named = {target for name in files for target in referred(name)}
        self.assertGreater(len(named), 40, "the pages name their style sheets, scripts and typefaces")
        self.assertEqual(named - set(files), set())

    def test_the_marks_given_to_the_app_are_the_ones_the_style_sheet_names(self):
        files = checkout(self)
        self.assertEqual({name for name in files if name.startswith("panel/app-marks/")}, referred("panel/styles/marks.css"))
        self.assertEqual(len(referred("panel/styles/marks.css")), 6)

    def test_the_folder_for_a_users_own_marks_is_never_tracked_so_an_upgrade_cannot_write_over_it(self):
        checkout(self)
        self.assertEqual(build_macos.tracked("panel/marks"), [])
        ignored = subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", "panel/marks/claude.png"])
        self.assertEqual(ignored.returncode, 0, "git has to pass over a picture the user puts there")

    def test_only_the_users_own_folder_is_passed_over_and_no_other_folder_of_that_name(self):
        checkout(self)
        elsewhere = subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", "panel/scripts/marks/drawn.js"])
        self.assertEqual(elsewhere.returncode, 1, "a folder named marks somewhere else in the panel is ours, and tracked")

    def test_the_icon_and_the_window_are_made_from_pictures_that_are_in_the_repository(self):
        checkout(self)
        for picture in (build_macos.PICTURE, build_macos.disk_window.PICTURE, build_macos.disk_window.PLAN):
            name = picture.relative_to(ROOT).as_posix()
            self.assertEqual(build_macos.tracked(name), [name])


class Libraries(unittest.TestCase):
    def test_a_pin_is_a_name_and_an_exact_version(self):
        self.assertEqual(build_macos.pins("# why\n\none==1.0\ntwo==2.5.1  # the tool\n"), {"one": "1.0", "two": "2.5.1"})

    def test_a_line_that_is_no_exact_version_is_refused_and_named(self):
        for line in ("loose>=6", "spaced == 6.2.1", 'marked==13.1; sys_platform == "darwin"', "bare"):
            with self.assertRaisesRegex(ValueError, line.split("=")[0].split(">")[0].strip()):
                build_macos.pins(f"good==1.0\n{line}\n")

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

    def strangers(self, files, owner):
        return build_macos.strangers(files, owner, home=Path("/repository"), python=Path("/python"))

    def test_a_library_nobody_named_and_a_named_one_that_is_missing_are_both_told(self):
        owner = {Path("/env/lib/site-packages/webview/util.py"): "pywebview", Path("/env/lib/site-packages/numpy/core.so"): "numpy"}
        extra, missing = self.strangers([*owner, "/repository/feeds.py", "/python/lib/libcrypto.3.dylib"], owner)
        self.assertEqual(extra, ["numpy"])
        self.assertEqual(set(missing), {build_macos.canonical(name) for name in build_macos.BUNDLED} - {"pywebview", "pyinstaller"})

    def test_a_shared_folder_of_two_libraries_counts_only_the_one_whose_file_it_is(self):
        owner = {Path("/env/lib/site-packages/PyObjCTools/AppHelper.py"): "pyobjc-framework-Cocoa"}
        _, missing = self.strangers(list(owner), owner)
        self.assertIn("pyobjc-core", missing)
        self.assertNotIn("pyobjc-framework-cocoa", missing)

    def test_the_packaging_tools_own_helpers_are_no_strangers(self):
        files = ["/env/lib/site-packages/PyInstaller/fake-modules/_pyi_helper.py",
                 "/env/lib/site-packages/_pyinstaller_hooks_contrib/rthooks/pyi_rth_x.py"]
        owner = {Path(files[1]): "pyinstaller-hooks-contrib"}
        self.assertEqual(self.strangers(files, owner)[0], [])

    def test_a_library_that_lies_outside_the_installed_ones_is_a_stranger_too(self):
        extra, _ = self.strangers(["/elsewhere/src/numpy/core.py", "/env/lib/site-packages/unowned/thing.py"], {})
        self.assertEqual(extra, ["unowned", "/elsewhere/src/numpy/core.py"])

    def test_third_party_names_every_library_in_the_app(self):
        told = (ROOT / "THIRD_PARTY.md").read_text("utf8").lower()
        self.assertEqual([name for name in build_macos.BUNDLED if name.lower() not in told], [])

    def test_a_licence_that_is_named_with_nothing_but_spaces_counts_as_not_named(self):
        self.assertEqual(build_macos.licence({"License": "   "}), "not named")
        self.assertEqual(build_macos.licence({"License": "MIT\n\nPermission is hereby granted"}), "MIT")
        self.assertEqual(build_macos.licence({"License-Expression": "PSF-2.0", "License": "older words"}), "PSF-2.0")


class FakeAnalysis:
    """What the packaging tool finds, made up: two of our modules, one library's module, and one data file."""

    def __init__(self, *_, **options):
        root = build_macos.ROOT
        self.options = options
        self.scripts = [("packaged", str(root / "panel" / "packaged.py"), "PYSOURCE")]
        self.pure = [("feeds", str(root / "feeds.py"), "PYMODULE"), ("app", str(root / "panel" / "app.py"), "PYMODULE"),
                     ("webview", str(root / "env" / "site-packages" / "webview" / "__init__.py"), "PYMODULE")]
        self.binaries, self.datas = [], [("panel/index.html", str(root / "panel" / "index.html"), "DATA")]


class Assembling(unittest.TestCase):
    """How the app is put together, with the packaging tool's building blocks replaced by ones that only take notes."""

    def assemble(self, analysis=FakeAnalysis, tracked=("feeds.py", "panel/app.py", "panel/index.html"), strangers=([], []), files=None, links=(), without=(), lacking=()):
        notes = {}
        pictures = tuple(picture.relative_to(ROOT).as_posix() for picture in (build_macos.PICTURE, build_macos.disk_window.PICTURE))
        # Made-up paths are not on the disk; `files` names the ones that count as files there.
        there = {str(ROOT / name) for name in (*(tracked if files is None else files), *pictures)}

        def block(name):
            def take(*given, **options):
                notes[name] = (given, options)
                return name
            return take
        with patch.object(build_macos, "tracked", return_value=[*tracked, *(name for name in pictures if name not in without)]), patch.object(build_macos, "strangers", return_value=strangers), \
                patch.object(build_macos, "owners", return_value={}), patch.object(build_macos.switzer, "wrong", return_value=list(lacking)), patch.dict(build_macos.os.environ, {build_macos.ARCH: "arm64"}), \
                patch.object(build_macos, "lying", side_effect=lambda path: "link" if str(path) in {str(ROOT / name) for name in links}
                             else "file" if str(path) in there else "missing"):
            build_macos.assemble(analysis, block("PYZ"), block("EXE"), block("COLLECT"), block("BUNDLE"))
        return notes

    def test_our_own_modules_are_left_out_of_the_archive_and_the_shared_ones_go_in_as_files(self):
        notes = self.assemble()
        self.assertEqual([name for name, _, _ in notes["PYZ"][0][0]], ["webview"])
        self.assertIn(("feeds.py", str(ROOT / "feeds.py"), "DATA"), notes["COLLECT"][0][2])
        self.assertNotIn("app.py", [name for name, _, _ in notes["COLLECT"][0][2]])

    def test_the_picture_of_the_disk_images_window_travels_in_the_app(self):
        taken = []

        class Noting(FakeAnalysis):
            def __init__(self, *given, **options):
                super().__init__(*given, **options)
                taken.extend(options["datas"])
        self.assemble(analysis=Noting)
        self.assertIn((str(build_macos.disk_window.PICTURE), "."), taken)

    def test_switzer_travels_in_the_app_and_the_build_stops_without_it(self):
        taken = []

        class Noting(FakeAnalysis):
            def __init__(self, *given, **options):
                super().__init__(*given, **options)
                taken.extend(options["datas"])
        self.assemble(analysis=Noting)
        for name in build_macos.switzer.FILES:
            self.assertIn((str(ROOT / name), "panel/fonts/switzer"), taken)
            with self.assertRaisesRegex(SystemExit, f"switzer.py names: {name}"):
                self.assemble(lacking=(name,))

    def test_a_picture_that_git_does_not_track_or_that_is_a_link_stops_the_build(self):
        for picture in (build_macos.PICTURE, build_macos.disk_window.PICTURE):
            name = picture.relative_to(ROOT).as_posix()
            with self.assertRaisesRegex(SystemExit, f"does not track.*{name}"):
                self.assemble(without=(name,))
            with self.assertRaisesRegex(SystemExit, f"not a plain file.*{name}"):
                self.assemble(links=(name,))

    def test_the_app_is_named_and_built_for_the_kind_of_mac_that_was_asked_for(self):
        notes = self.assemble()
        self.assertEqual(notes["EXE"][1]["target_arch"], "arm64")
        self.assertFalse(notes["EXE"][1]["console"])
        self.assertEqual((notes["BUNDLE"][1]["name"], notes["BUNDLE"][1]["bundle_identifier"], notes["BUNDLE"][1]["version"]),
                         ("Howlbox.app", build_macos.IDENTIFIER, alerts.VERSION))

    def test_a_module_of_ours_that_git_does_not_track_stops_the_build_wherever_it_lies(self):
        for missing in ("feeds.py", "panel/app.py"):
            tracked = {"feeds.py", "panel/app.py", "panel/index.html"} - {missing}
            with self.assertRaisesRegex(SystemExit, missing):
                self.assemble(tracked=tracked)

    def test_a_module_in_a_folder_of_its_own_that_git_does_not_track_stops_the_build_too(self):
        for lying in ("panel/helpers/tool.py", "helpers/tool.py"):
            class WithFolder(FakeAnalysis):
                def __init__(self, *given, **options):
                    super().__init__(*given, **options)
                    self.pure.append(("helpers.tool", str(ROOT / lying), "PYMODULE"))
            with self.assertRaisesRegex(SystemExit, lying):
                self.assemble(analysis=WithFolder)

    def test_a_tracked_module_in_a_folder_of_its_own_goes_in_as_a_file_where_it_lies(self):
        class WithFolder(FakeAnalysis):
            def __init__(self, *given, **options):
                super().__init__(*given, **options)
                self.pure += [("helpers.tool", str(ROOT / "helpers" / "tool.py"), "PYMODULE"),
                              ("inside.tool", str(ROOT / "panel" / "inside" / "tool.py"), "PYMODULE")]
        notes = self.assemble(analysis=WithFolder, tracked=("feeds.py", "panel/app.py", "panel/index.html", "helpers/tool.py", "panel/inside/tool.py"))
        self.assertEqual([name for name, _, _ in notes["PYZ"][0][0]], ["webview"])
        gathered = [name for name, _, _ in notes["COLLECT"][0][2]]
        self.assertIn("helpers/tool.py", gathered)
        self.assertNotIn("panel/inside/tool.py", gathered, "what lies in panel/ is given to the app with the panel's files")

    def test_a_tracked_link_stops_the_build_because_what_it_points_at_would_be_taken_along(self):
        # A link is tracked as a link, but the packaging tool copies what it points at, which may lie anywhere.
        with self.assertRaisesRegex(SystemExit, "not a plain file.*panel/styles/borrowed.css"):
            self.assemble(tracked=("feeds.py", "panel/app.py", "panel/index.html", "panel/styles/borrowed.css"), links=("panel/styles/borrowed.css",))

    def test_a_tracked_file_that_is_gone_from_the_working_folder_is_told_as_gone(self):
        with self.assertRaisesRegex(SystemExit, "not in the working folder.*panel/vendored"):
            self.assemble(tracked=("feeds.py", "panel/app.py", "panel/index.html", "panel/vendored"), files=("feeds.py", "panel/app.py", "panel/index.html"))

    def test_what_lies_at_a_path_is_told_apart_as_file_link_folder_or_nothing(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (folder / "plain.css").write_text("a file", "utf8")
        (folder / "inside").mkdir()
        self.assertEqual([build_macos.lying(folder / name) for name in ("plain.css", "inside", "nothing.css")], ["file", "other", "missing"])
        try:
            (folder / "link.css").symlink_to(folder / "plain.css")
            (folder / "dangling.css").symlink_to(folder / "nothing.css")
        except OSError:
            self.skipTest("this account may not make links")
        self.assertEqual([build_macos.lying(folder / name) for name in ("link.css", "dangling.css")], ["link", "link"])

    def test_files_that_differ_from_the_last_commit_are_named_whole_even_with_a_space_in_the_name(self):
        asked = []

        def run(*command, **options):
            asked.append([str(part) for part in command])
            return subprocess.CompletedProcess(command, 0, stdout="panel/a b.css\0feeds.py\0".encode("utf8"))
        with patch.object(build_macos, "run", side_effect=run):
            self.assertEqual(build_macos.altered(), ["feeds.py", "panel/a b.css"])
        self.assertEqual(asked[0][-4:], ["diff", "--name-only", "-z", "HEAD"])

    def test_a_library_too_many_or_missing_stops_the_build(self):
        for found in ((["numpy"], []), ([], ["bottle"])):
            with self.assertRaisesRegex(SystemExit, "numpy|bottle"):
                self.assemble(strangers=found)


class Identity(unittest.TestCase):
    def test_the_app_carries_our_name_the_version_and_the_first_authors_line(self):
        about = build_macos.plist("arm64")
        self.assertEqual((about["CFBundleName"], about["CFBundleDisplayName"], about["CFBundleVersion"]), ("Howlbox", "Howlbox", alerts.VERSION))
        holder = next(line for line in (ROOT / "LICENSE").read_text("utf8").splitlines() if line.startswith("Copyright"))
        self.assertTrue(about["NSHumanReadableCopyright"].startswith(holder))

    def test_the_disk_image_is_named_after_the_version_and_the_kind_of_mac(self):
        self.assertEqual(build_macos.image_path("arm64").name, f"Howlbox-{alerts.VERSION}-arm64.dmg")

    def test_the_app_is_for_this_kind_of_mac_unless_another_is_named(self):
        with patch.object(build_macos.platform, "machine", return_value="arm64"):
            self.assertEqual(build_macos.kind([]), "arm64")
            self.assertEqual(build_macos.kind(["--check", "--arch=universal2"]), "universal2")

    def test_an_app_for_apple_silicon_alone_asks_for_the_first_system_that_ran_on_it(self):
        self.assertEqual(build_macos.plist("arm64")["LSMinimumSystemVersion"], "11.0")
        with patch.object(build_macos.sysconfig, "get_config_var", return_value="10.15"):
            self.assertEqual(build_macos.plist("universal2")["LSMinimumSystemVersion"], "10.15")

    def test_an_option_that_is_not_understood_builds_nothing(self):
        for odd in (["--arch", "universal2"], ["--chek"], ["universal2"]):
            with patch.object(sys, "platform", "darwin"), patch.object(build_macos, "package", side_effect=AssertionError("built")), \
                    patch.object(build_macos, "checks", side_effect=AssertionError("checked")), patch.object(sys, "stderr"):
                self.assertEqual(build_macos.main(odd), 2, odd)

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
