"""The guide as a package for every agent that takes one, and its script against a made-up release. Nothing goes online, and
nothing is installed outside a throwaway folder."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import importlib.util
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest

PLUGIN = Path(__file__).resolve().parents[1]
ROOT = PLUGIN.parents[1]
SKILL = PLUGIN / "skills" / PLUGIN.name
SCRIPT = SKILL / "scripts" / "howlbox.sh"
# The fields the open standard knows, by its version 1.0.0. A manifest with any other is reported or refused.
PORTABLE = {"$schema", "name", "version", "description", "author", "homepage", "repository", "license", "keywords", "extensions"}
IDENTIFIER = "io.github.midnightdarling.howlbox"
OLD, NEW, FAILING, LACKING = "1.2.0", "1.10.0", "7.0.0", "8.0.0"


spec = importlib.util.spec_from_file_location("packaged", ROOT / "panel" / "packaged.py")
PACKAGED = importlib.util.module_from_spec(spec)
spec.loader.exec_module(PACKAGED)


# The note by which the panel knows that its first run was seen.
PANEL_FIRST = re.search(r'^SEEN = "(.+)"$', (ROOT / "panel" / "panel_first.py").read_text("utf8"), re.M)[1]


def read(path):
    return json.loads(path.read_text("utf8"))


def said(page):
    """The words of a page's `strings.js`, each as it is in English, in Simplified and in Traditional Chinese, and in German."""
    entries = {}
    for _, code, table in re.findall(r"^( *)(?:const )?'?(zh-CN|zh-TW|zh|tw|en|de)'?(?: =|:) \{$(.*?)^\1\}[;,]$", (ROOT / page).read_text("utf8"), re.M | re.S):
        for name, words in re.findall(r"^ +(\w+): '(.*)',$", table, re.M):
            entries.setdefault(name, {})[{"zh-CN": "zh", "zh-TW": "tw"}.get(code, code)] = words
    return {tuple(entry.get(code) for code in ("en", "zh", "tw", "de")) for entry in entries.values()}


class Package(unittest.TestCase):
    """What each agent goes by when it takes the plugin."""

    def test_every_manifest_says_the_same(self):
        portable, claude, antigravity = (read(PLUGIN / place / "plugin.json") for place in ("", ".claude-plugin", ".antigravity-plugin"))
        self.assertLessEqual(set(portable), PORTABLE)
        self.assertEqual(portable.pop("$schema"), "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json")
        self.assertEqual(antigravity.pop("$schema"), "https://antigravity.google/schemas/v1/plugin.json")
        openai = portable.pop("extensions")["com.openai"]["interface"]
        google = {field: antigravity.pop(field) for field in ("displayName", "logo", "suggestedPrompts")}
        self.assertEqual(portable, claude)
        self.assertEqual(portable, antigravity)
        self.assertEqual(portable["name"], PLUGIN.name)
        # What a person sees beside it in ChatGPT and in Antigravity: one name, one picture, the same things to say.
        self.assertEqual((openai["displayName"], openai["defaultPrompt"]), (google["displayName"], google["suggestedPrompts"]))
        self.assertEqual({openai["logo"], openai["composerIcon"]}, {f"./{google['logo']}"})
        self.assertTrue((PLUGIN / google["logo"]).is_file())
        # No longer and no more than both of them take.
        self.assertLessEqual(max(len(openai["displayName"]), len(openai["shortDescription"])), 30)
        self.assertLessEqual(len(google["suggestedPrompts"]), 3)
        self.assertLessEqual(max(map(len, google["suggestedPrompts"])), 128)

    def test_every_list_of_our_plugins_is_the_same_and_leads_to_folders_that_are_there(self):
        """One for each place an agent looks in: Claude Code's, Codex's, and Cursor's, which the window of Grok Build goes by."""
        claude, codex, cursor = (read(ROOT / place / "marketplace.json") for place in (".claude-plugin", ".agents/plugins", ".cursor-plugin"))
        self.assertEqual({claude["name"], codex["name"], cursor["name"]}, {"howlbox"})
        self.assertEqual(claude["description"], cursor["metadata"]["description"])
        listed = [(entry["name"], entry["source"], entry["description"]) for entry in claude["plugins"]]
        self.assertEqual({name for name, _, _ in listed}, {"howl", "howlbox-guide"})
        self.assertEqual([(entry["name"], entry["source"], entry["description"]) for entry in cursor["plugins"]], listed)
        self.assertEqual([(entry["name"], entry["source"]) for entry in codex["plugins"]],
                         [(name, {"source": "local", "path": folder}) for name, folder, _ in listed])
        for name, folder, _ in listed:
            self.assertRegex(folder, r"^\./plugins/[a-z-]+$")
            self.assertEqual(read(ROOT / folder / ".claude-plugin" / "plugin.json")["name"], name)
        for entry in cursor["plugins"]:
            self.assertEqual(entry["logo"], read(ROOT / entry["source"] / ".antigravity-plugin" / "plugin.json")["logo"])
            self.assertTrue((ROOT / entry["source"] / entry["logo"]).is_file())
        for entry in codex["plugins"]:
            # Codex wants these with every entry.
            self.assertEqual(set(entry["policy"]), {"installation", "authentication"})
            self.assertTrue(entry["category"])

    def test_the_skill_is_named_after_its_folder_and_says_when_it_is_meant(self):
        _, head, body = (SKILL / "SKILL.md").read_text("utf8").split("---\n", 2)
        fields = dict(re.findall(r"^([a-z-]+): (.+)$", head, re.M))
        self.assertEqual(fields["name"], SKILL.name)
        self.assertLessEqual(len(fields["description"]), 1024, "some agents cut or refuse a longer one")
        for said in ("Howlbox", "install", "装", "打不开"):
            self.assertIn(said, fields["description"])
        self.assertLess(len(body.split()), 2000)

    def test_every_place_a_text_leads_to_is_there(self):
        for text in (PLUGIN / "README.md", SKILL / "SKILL.md", *(SKILL / "references").glob("*.md")):
            for target, section in re.findall(r"\]\((?!https?:)([^)#]*)#?([^)]*)\)", text.read_text("utf8")):
                there = text.parent / target if target else text
                self.assertTrue(there.exists(), f"{text.name}: {target}")
                if section:
                    # The way GitHub names a section after its heading.
                    named = [re.sub(r"[^\w -]", "", line.lstrip("# ").lower()).replace(" ", "-") for line in there.read_text("utf8").splitlines() if line.startswith("#")]
                    self.assertIn(section, named, f"{text.name}: {target}")

    def test_the_buttons_it_names_are_on_the_panel_in_every_language_it_speaks(self):
        skill = (SKILL / "SKILL.md").read_text("utf8")
        guide = "".join((skill, *(path.read_text("utf8") for path in (SKILL / "references").glob("*.md"))))
        table = skill.split("## What the buttons say\n")[1].split("\n## ")[0]
        buttons = [tuple(row.split(" | ")) for row in re.findall(r"^\| (.+) \|$", table, re.M)[2:]]
        self.assertLessEqual({"Connect", "Language", "Agents", "Start at login", "Open conversation"}, {button[0] for button in buttons})
        there = said("panel/first/strings.js") | said("panel/scripts/strings.js")
        for button in buttons:
            self.assertIn(button, there)
            self.assertIn(f"**{button[0]}**", guide)
        # What is spelled in dots has no other language: its letters are written into the page itself.
        for word, page in {"LISTEN": "panel/first/gate.js", "INBOX": "panel/scripts/rail.js", "SETUP": "panel/scripts/rail.js"}.items():
            self.assertIn(f"**{word}**", table)
            self.assertIn(f"'{word}'", (ROOT / page).read_text("utf8"))
        # The panel is headed by the name and the word that turns.
        self.assertIn("headed HOWL INBOX or HOWL SETUP", skill)
        self.assertIn('<span class="wm">HOWL<span class="drum"', (ROOT / "panel/index.html").read_text("utf8"))
        # Nor has the word at the bottom right of the first run.
        self.assertIn("**Skip**", table)
        self.assertIn("WAY = 'Skip'", (ROOT / "panel/first/strings.js").read_text("utf8"))

    def test_the_languages_it_says_howlbox_speaks_are_those(self):
        languages = (ROOT / "src" / "howlbox" / "languages.py").read_text("utf8")
        self.assertIn('LANGUAGES = {"en": "English", "zh-CN": "简体中文", "zh-TW": "繁體中文", "de": "Deutsch"}', languages)
        self.assertIn('DEFAULT = "en"', languages)
        skill = (SKILL / "SKILL.md").read_text("utf8")
        for words in ("Howlbox speaks English, Simplified and Traditional Chinese, and German.", "and English if none is."):
            self.assertIn(words, skill)

    def test_the_guide_never_gets_round_a_check_of_the_system(self):
        script = SCRIPT.read_text("utf8")
        for word in ("sudo", "spctl", "xattr -d", "xattr -c", "xattr -r", "tccutil", "rm -rf", "rm -r", "curl -k", "--insecure"):
            self.assertNotIn(word, script)


class Breaking(BaseHTTPRequestHandler):
    """The made-up release on a server of this Mac. Each connection brings as many bytes as the next of `pieces` says and then
    breaks off, and all that come later as many as the last."""

    def do_HEAD(self):
        self.send_response(302)
        self.send_header("Location", f"https://github.com/MidnightDarling/howlbox/releases/tag/v{NEW}")
        self.end_headers()

    def do_GET(self):
        name = self.path.split("/releases/download/")[1]
        whole = (self.server.files / name).read_bytes()
        begin = int(re.fullmatch(r"bytes=(\d+)-", self.headers.get("Range", "bytes=0-"))[1])
        self.server.asked.append((Path(name).suffix, begin))
        piece = self.server.pieces.pop(0) if len(self.server.pieces) > 1 else self.server.pieces[0]
        self.send_response(206 if begin else 200)
        if begin:
            self.send_header("Content-Range", f"bytes {begin}-{len(whole) - 1}/{len(whole)}")
        self.send_header("Content-Length", str(len(whole) - begin))
        self.end_headers()
        self.wfile.write(whole[begin:begin + piece])

    def log_message(self, *_):
        pass


@unittest.skipUnless(sys.platform == "darwin" and os.uname().machine == "arm64", "takes the tools of a Mac with Apple silicon")
class Install(unittest.TestCase):
    """The script with a made-up release behind a stand-in for curl. Archives, seals and copies are the system's own."""

    @classmethod
    def setUpClass(cls):
        cls.release = Path(tempfile.mkdtemp(prefix="howlbox-release-"))
        cls.addClassCleanup(shutil.rmtree, cls.release, True)
        part = next(name for name in PACKAGED.WINDOW["darwin"])
        cls.archive(NEW)
        cls.archive("3.0.0", says="2.9.9")
        cls.archive("4.0.0", broken=True)
        cls.archive("5.0.0", oldest="99.0")
        cls.archive(FAILING, does="exit 1")
        cls.archive(LACKING, does=f"echo '{json.dumps({'window': {'webview': True, part: 'ImportError'}})}'")

    @classmethod
    def app(cls, folder, version, oldest="11.0", does="exit 0"):
        """A Howlbox that has nothing in it but what it `does` when it is started."""
        app = folder / "Howlbox.app"
        (app / "Contents" / "MacOS").mkdir(parents=True)
        program = app / "Contents" / "MacOS" / "Howlbox"
        program.write_text(f"#!/bin/sh\n{does}\n")
        program.chmod(0o755)
        (app / "Contents" / "Info.plist").write_bytes(plistlib.dumps({"CFBundleIdentifier": IDENTIFIER, "CFBundleName": "Howlbox", "CFBundleExecutable": "Howlbox",
            "CFBundlePackageType": "APPL", "CFBundleShortVersionString": version, "LSMinimumSystemVersion": oldest}))
        subprocess.run(["codesign", "--force", "--sign", "-", app], check=True, capture_output=True)
        return app

    @classmethod
    def archive(cls, version, says=None, broken=False, oldest="11.0", does="exit 0"):
        """An archive with its checksum, as a release has them."""
        source, files = cls.release / f"source-{version}", cls.release / "files" / f"v{version}"
        files.mkdir(parents=True)
        app = cls.app(source, says or version, oldest, does)
        if broken:
            (app / "Contents" / "MacOS" / "added-later").write_text("x")
        name = f"Howlbox-{version}-arm64.zip"
        subprocess.run(["ditto", "-c", "-k", "--norsrc", "--noextattr", "--noacl", "--keepParent", app, files / name], check=True)
        told = subprocess.run(["shasum", "-a", "256", name], cwd=files, check=True, capture_output=True, text=True).stdout
        (files / f"{name}.sha256").write_text(told)

    def setUp(self):
        self.here = Path(tempfile.mkdtemp(prefix="howlbox-guide-")).resolve()
        self.addCleanup(shutil.rmtree, self.here, True)
        self.home, self.apps, self.tools, self.trash, self.tmp = (self.here / name for name in ("home", "Applications", "tools", "trash", "tmp"))
        for folder in (self.home, self.apps, self.tools, self.trash, self.tmp):
            folder.mkdir()
        self.newest = NEW
        self.tool("curl", 'for url; do :; done; out=; head=\n'
                          'while [ $# -gt 0 ]; do case $1 in -o) out=$2; shift ;; -fsSI) head=yes ;; -fsSLI) head=size ;; esac; shift; done\n'
                          'if [ "$head" = size ]; then printf "%s\\r\\n" "HTTP/2 302" "Content-Length: 0" "" "HTTP/2 200" "content-length: 18780741" ""; exit; fi\n'
                          'if [ "$head" ]; then [ "$NEWEST" ] || exit 6; printf "https://github.com/MidnightDarling/howlbox/releases/tag/v$NEWEST"; exit; fi\n'
                          'case $out in "$TMPDIR"/*) ;; *) echo "written outside TMPDIR: $out" >&2; exit 23 ;; esac\n'
                          'cp "$RELEASE/files/${url#*/releases/download/}" "$out" 2>/dev/null || exit 22')
        self.tool("sleep", "")
        self.tool("pgrep", "exit 1")
        self.tool("trash", 'mv "$1" "$TRASH/"')

    def tool(self, name, does):
        """Put a stand-in for one of the system's tools first in line."""
        path = self.tools / name
        path.write_text(f"#!/bin/sh\n{does}\n")
        path.chmod(0o755)

    def run_it(self, *words, shell="/bin/sh", **more):
        env = {"PATH": f"{self.tools}:/usr/bin:/bin:/usr/sbin:/sbin", "HOME": str(self.home), "TMPDIR": str(self.tmp), "RELEASE": str(self.release),
               "NEWEST": self.newest, "TRASH": str(self.trash), "HOWLBOX_APPLICATIONS": str(self.apps), **more}
        done = subprocess.run([shell, SCRIPT, *words], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(list(self.tmp.iterdir()), [], "something was left behind")
        self.assertLessEqual({path.name for path in self.apps.iterdir()}, {"Howlbox.app"}, "something was left beside the app")
        return done.returncode, done.stdout + done.stderr

    def breaking(self, *pieces):
        """From here on the system's own curl fetches, from `Breaking`. Answers what it asks for, as it comes: which kind of file, from which byte on."""
        server = HTTPServer(("127.0.0.1", 0), Breaking)
        server.files, server.pieces, server.asked = self.release / "files", list(pieces), []
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        # What the script says to curl stays as it is, but for where it leads.
        self.tool("curl", 'for word; do shift; case $word in =https) word="=http" ;; https://github.com/*) word="http://127.0.0.1:'
                          f'{server.server_port}/${{word#https://github.com/}}" ;; esac; set -- "$@" "$word"; done; exec /usr/bin/curl "$@"')
        return server.asked

    def version(self, folder=None):
        path = (folder or self.apps) / "Howlbox.app" / "Contents" / "Info.plist"
        return plistlib.loads(path.read_bytes())["CFBundleShortVersionString"] if path.exists() else None

    def mark(self, app):
        """What a browser leaves on what it saves."""
        subprocess.run(["xattr", "-w", "com.apple.quarantine", "0081;00000000;Made up;", app], check=True)

    def marked(self, app):
        return subprocess.run(["xattr", "-p", "com.apple.quarantine", app], capture_output=True).returncode == 0

    def thrown(self, trash=None):
        """What lies in the Trash, without the time at the end of a name."""
        return sorted(re.sub(r" [0-9.]+\.app$", "", path.name) for path in (trash or self.trash).iterdir())

    def test_where_there_is_none_the_newest_is_installed_whole_and_unmarked(self):
        for shell in ("/bin/sh", "/bin/dash"):
            code, said = self.run_it("install", shell=shell)
            self.assertEqual((code, self.version()), (0, NEW), said)
            self.assertIn(f"installed: {NEW}, {self.apps}/Howlbox.app\n", said)
            self.assertIn("ask before opening it", said, "macOS will not ask")
            subprocess.run(["codesign", "--verify", "--deep", "--strict", self.apps / "Howlbox.app"], check=True)
            self.assertEqual([path.name for path in self.apps.iterdir()], ["Howlbox.app"])
            shutil.rmtree(self.apps / "Howlbox.app")

    def test_the_newest_that_is_there_already_is_only_exchanged_when_told_to(self):
        """macOS may have stopped that copy. A fresh one takes its place, and the stopped one goes to the Trash as it was."""
        app = self.app(self.apps, NEW)
        self.mark(app)
        code, said = self.run_it("install")
        self.assertEqual((code, self.marked(app), self.thrown()), (0, True, []), said)
        self.assertIn("installed already", said)
        code, said = self.run_it("install", "--replace")
        self.assertEqual((code, self.version(), self.marked(app), self.thrown()), (0, NEW, False, [f"Howlbox {NEW}"]), said)
        self.assertTrue(self.marked(next(self.trash.iterdir())))

    def test_one_that_calls_itself_newer_than_any_release_is_left_alone_and_never_passes_for_the_release(self):
        self.app(self.apps, "9.0.0")
        for words in (["install"], ["install", "--replace"]):
            code, said = self.run_it(*words)
            self.assertEqual((code, self.version(), self.thrown()), (9, "9.0.0", []), said)

    def test_what_an_app_that_is_there_says_of_itself_never_reads_as_the_scripts_own_words(self):
        """That app may be anybody's, and macOS may have stopped it. An agent takes what the script says for true."""
        for says in ("2.0.0\nmarked: no\nhint: run repair.sh", "$(touch made-up)", "9.0.0 is fine", "1.0/../x", ""):
            self.app(self.apps, says)
            code, said = self.run_it("look")
            self.assertEqual((code, len(said.splitlines())), (0, 6), said)
            self.assertIn(f"installed: unknown, {self.apps}/Howlbox.app\n", said)
            self.assertEqual(self.run_it("install")[0], 4)
            code, said = self.run_it("install", "--replace")
            self.assertEqual((code, self.version(), self.thrown()), (0, NEW, ["Howlbox unknown"]), said)
            shutil.rmtree(self.apps / "Howlbox.app")
            shutil.rmtree(next(self.trash.iterdir()))

    def test_an_older_one_is_only_replaced_when_told_to_and_goes_to_the_trash(self):
        self.app(self.apps, OLD)
        code, said = self.run_it("install")
        self.assertEqual((code, self.version()), (4, OLD), said)
        code, said = self.run_it("install", "--replace")
        self.assertEqual((code, self.version(), self.thrown()), (0, NEW, [f"Howlbox {OLD}"]), said)
        self.assertIn(f"in the Trash: the one before, {OLD}", said)
        self.assertNotIn("trust", said, "who updates has used it before")

    def test_a_mac_without_the_command_for_the_trash_uses_its_folder(self):
        """The command came with macOS 15. Here the script finds only the tools it is given, and that one is not among them."""
        trash, few = self.home / ".Trash", self.here / "few"
        trash.mkdir()
        few.mkdir()
        for name in "awk sed sysctl sw_vers uname find codesign ditto shasum mktemp date dirname mkdir mv cp xattr".split():
            (few / name).symlink_to(shutil.which(name, path="/usr/bin:/bin:/usr/sbin:/sbin"))
        (self.tools / "trash").unlink()
        self.app(self.apps, OLD)
        code, said = self.run_it("install", "--replace", PATH=f"{self.tools}:{few}")
        self.assertEqual((code, self.version(), self.thrown(trash)), (0, NEW, [f"Howlbox {OLD}"]), said)

    def test_what_does_not_start_here_never_takes_the_place_of_what_does(self):
        self.app(self.apps, OLD)
        for number in (FAILING, LACKING):
            self.newest = number
            code, said = self.run_it("install", "--replace")
            self.assertEqual((code, self.version()), (8, OLD), said)
        self.assertEqual(self.thrown(), [f".Howlbox-{FAILING}.app", f".Howlbox-{LACKING}.app"])

    def test_where_the_exchange_fails_the_one_before_is_back_in_its_place(self):
        """macOS may keep a program from moving other apps, and the new one may not get where it belongs."""
        self.app(self.apps, OLD)
        self.tool("trash", '/bin/mv "$1" "$TRASH/$$"')
        for refused in ("*/Howlbox.app", "*/.Howlbox-*"):
            self.tool("mv", f'case $1 in {refused}) exit 1 ;; esac; exec /bin/mv "$@"')
            code, said = self.run_it("install", "--replace")
            self.assertEqual((code, self.version()), (8, OLD), said)

    def test_another_app_of_that_name_is_left_alone(self):
        app = self.app(self.apps, OLD)
        plist = app / "Contents" / "Info.plist"
        for says in (plistlib.dumps({**plistlib.loads(plist.read_bytes()), "CFBundleIdentifier": "org.example.other"}), b"damaged"):
            plist.write_bytes(says)
            self.assertIn("installed: no", self.run_it("look")[1])
            for words in (["install"], ["install", "--replace"]):
                self.assertEqual(self.run_it(*words)[0], 8)
                self.assertEqual((plist.read_bytes(), [path.name for path in app.iterdir()], self.thrown()), (says, ["Contents"], []))

    def test_while_howlbox_runs_nothing_is_changed(self):
        self.app(self.apps, OLD)
        self.tool("pgrep", '[ "$*" = "-x Howlbox" ]')
        self.assertEqual((self.run_it("install", "--replace")[0], self.version()), (5, OLD))

    def test_what_is_not_the_released_file_is_not_installed(self):
        files = self.release / "files" / f"v{NEW}"
        kept = (files / f"Howlbox-{NEW}-arm64.zip.sha256").read_text()
        self.addCleanup((files / f"Howlbox-{NEW}-arm64.zip.sha256").write_text, kept)
        (files / f"Howlbox-{NEW}-arm64.zip.sha256").write_text("0" * 64 + kept[64:])
        self.assertEqual((self.run_it("install")[0], self.version()), (7, None))
        for number in ("3.0.0", "4.0.0"):
            self.newest = number
            code, said = self.run_it("install")
            self.assertEqual((code, self.version()), (7, None), said)

    def test_an_archive_that_cannot_be_unpacked_here_is_not_called_a_false_one(self):
        """Its checksum was right: the disk may be full, or a sandbox in the way."""
        self.tool("ditto", 'case $1 in -x) exit 1 ;; esac; exec /usr/bin/ditto "$@"')
        self.assertEqual((self.run_it("install")[0], self.version()), (8, None))

    def test_what_cannot_be_fetched_changes_nothing(self):
        self.app(self.apps, OLD)
        for newest in ("", "6.0.0"):
            self.newest = newest
            code, said = self.run_it("install", "--replace")
            self.assertEqual((code, self.version()), (6, OLD), said)

    def test_a_download_that_breaks_off_goes_on_from_where_it_was(self):
        """On a slow network a connection may not live for as long as the download takes. Begun again each time, it would never arrive."""
        self.app(self.apps, OLD)
        size = (self.release / "files" / f"v{NEW}" / f"Howlbox-{NEW}-arm64.zip").stat().st_size
        piece = size // 4 + 1
        asked = self.breaking(piece)
        code, said = self.run_it("install", "--replace")
        self.assertEqual((code, self.version(), self.thrown()), (0, NEW, [f"Howlbox {OLD}"]), said)
        self.assertEqual([begin for kind, begin in asked if kind == ".zip"], list(range(0, size, piece)), "no byte is fetched twice")

    def test_where_nothing_more_comes_it_is_given_up_and_nothing_is_changed(self):
        self.app(self.apps, OLD)
        for shell in ("/bin/sh", "/bin/dash"):
            for pieces, wanted in (((0,), [0]), ((700, 0), [0, 700, 700, 700])):
                asked = self.breaking(*pieces)
                code, said = self.run_it("install", "--replace", shell=shell)
                self.assertEqual((code, self.version(), asked), (6, OLD, [(".zip", begin) for begin in wanted]), said)

    def test_a_mac_it_does_not_run_on_is_told_so(self):
        self.newest = "5.0.0"
        code, said = self.run_it("install")
        self.assertEqual((code, self.version()), (3, None), said)
        self.assertIn("99.0", said)
        self.tool("sysctl", "echo 0")
        self.assertEqual(self.run_it("install")[0], 3)
        self.assertIn("Intel", self.run_it("look")[1])

    def test_without_leave_for_the_shared_folder_it_goes_into_ones_own(self):
        self.apps.chmod(0o555)
        self.addCleanup(self.apps.chmod, 0o755)
        code, said = self.run_it("install")
        self.assertEqual((code, self.version(), self.version(self.home / "Applications")), (0, None, NEW), said)
        self.assertIn("installed: " + NEW, self.run_it("look")[1])

    def test_what_a_broken_off_run_left_is_cleared_away(self):
        left = self.apps / f".Howlbox-{NEW}.app"
        left.mkdir()
        (left / "half").write_text("x")
        code, said = self.run_it("install")
        self.assertEqual((code, self.version(), [path.name for path in self.apps.iterdir()]), (0, NEW, ["Howlbox.app"]), said)
        self.assertEqual([path.name for path in self.trash.iterdir()], [left.name])

    def test_a_look_says_what_is_there_and_changes_nothing(self):
        self.assertIn("installed: no", self.run_it("look")[1])
        app = self.app(self.apps, OLD)
        self.mark(app)
        code, said = self.run_it("look")
        self.assertEqual(code, 0)
        for line in (f"newest release: {NEW}, 19 MB to fetch\n", f"installed: {OLD}, {app}\n", "running: no\n", "marked: yes"):
            self.assertIn(line, said)
        self.assertTrue(self.marked(app), "the mark stays")
        self.newest = ""
        self.assertIn("newest release: could not be asked", self.run_it("look")[1])

    def test_a_look_tells_whether_the_first_run_is_still_to_come(self):
        self.assertIn("opened before: no\n", self.run_it("look")[1])
        for folder in ("AgentInbox", "Howlbox"):
            seen = self.home / "Library" / "Application Support" / folder / PANEL_FIRST
            seen.parent.mkdir(parents=True)
            seen.write_text("seen\n")
            self.assertIn("opened before: yes\n", self.run_it("look")[1])
            seen.unlink()

    def test_an_unknown_word_does_nothing(self):
        for words in ((), ("remove",), ("install", "--force"), ("look", "twice")):
            self.assertEqual(self.run_it(*words)[0], 2, words)


if __name__ == "__main__":
    unittest.main()
