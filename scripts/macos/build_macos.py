"""Build Howlbox.app and its disk image in dist/, unsigned.

    panel/.venv/bin/python -B scripts/macos/build_macos.py                     the app, its disk image, then the checks
    panel/.venv/bin/python -B scripts/macos/build_macos.py --arch=universal2   the same, for Apple silicon and Intel in one
    panel/.venv/bin/python -B scripts/macos/build_macos.py --check             only the checks, on what is in dist/

Without --arch the app is for the kind of Mac this runs on. Building for another kind, or for both, needs a
Python that holds both, such as the one from python.org. --check takes the same --arch as the build it checks.

The app starts the web panel through panel/packaged.py. Our own files are put into it as they lie in the
repository, so the panel runs there unchanged; only the libraries are packed the packaging tool's way. Only
files that git tracks go in, as they are in the working folder, so nothing that merely lies in someone's folder
can get into the app. The one exception is the typeface Switzer, which may not lie in a repository: switzer.py
fetches it from its maker and names its files by their SHA-256.
"""
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, distribution, distributions
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import sysconfig

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
# The shared readers, the version among them, live in src/howlbox.
SHARED = ROOT / "src" / "howlbox"
sys.path.insert(0, str(SHARED))

from alerts import VERSION  # noqa: E402
import disk_window  # noqa: E402
import switzer  # noqa: E402

NAME = "Howlbox"
IDENTIFIER = "io.github.midnightdarling.howlbox"
ENTRY = ROOT / "panel" / "packaged.py"
PICTURE = HERE / "image" / "icon.png"
PINS = HERE / "requirements-macos-app.txt"
WORK = ROOT / "build" / "macos"
DIST = ROOT / "dist"
CHECKS = "tests.test_macos_app"
# The kinds of Mac an app can be built for, and the variable that tells the packaging tool which one.
KINDS = ("arm64", "x86_64", "universal2")
ARCH = "HOWLBOX_ARCH"

# What is put into the app as it lies here: these folders, and these single files.
FOLDERS = ("panel", "gallery")
ALONE = ("HOWL.md",)
# Files in those folders that the running panel never opens.
LEFT_OUT = ("panel/tests/", "panel/README.md", "panel/package.json", "panel/requirements.txt", "panel/.gitignore",
            "panel/icon/model.py", "panel/packaged.py")
# The libraries that end up in the app, with the packaging tool, whose bootloader starts it. THIRD_PARTY.md names
# each of them, and the build stops if the app would hold another library, or lack one of these.
BUNDLED = ("pywebview", "bottle", "proxy_tools", "typing_extensions", "pyobjc-core", "pyobjc-framework-Cocoa",
           "pyobjc-framework-UniformTypeIdentifiers", "pyobjc-framework-WebKit", "pyinstaller")
# The packaging tool and the hooks it comes with count as one.
TOOL = ("pyinstaller", "pyinstaller-hooks-contrib")
# Windows-only or unused desktop packages left out even where they happen to be installed.
EXCLUDED = ("PySide6", "shiboken6", "psutil")
# The sizes of picture an app icon holds, in points; each also at twice the size.
SIZES = (16, 32, 128, 256, 512)
LICENCE = re.compile(r"licen[cs]e|copying|notice", re.I)
PIN = re.compile(r"([A-Za-z0-9._-]+)==([A-Za-z0-9.]+)")
NO_TEXT = "This package came without a licence text of its own."
OPTIONS = "The options are --check and --arch=KIND, where KIND is one of: "


def run(*command, **options):
    return subprocess.run([str(part) for part in command], check=True, **options)


def tracked(*paths):
    """The files git tracks under `paths`, as paths from the repository's root."""
    listed = run("git", "-C", ROOT, "ls-files", "-z", "--", *paths, capture_output=True).stdout
    return sorted(name for name in listed.decode("utf8").split("\0") if name)


def lying(path):
    """What lies at a path: a "file", a "link", something "other" such as a folder, or nothing, which is "missing"."""
    path = Path(path)
    if path.is_symlink():
        return "link"
    if path.is_file():
        return "file"
    return "other" if path.exists() else "missing"


def own(file):
    """Where in the repository a module of ours lies, or None for a module that is a library's."""
    path = Path(file or "")
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) and "site-packages" not in path.parts else None


def shipped(files):
    """Those of `files` that go into the app."""
    return [name for name in files if not name.startswith(LEFT_OUT)]


def pins(text):
    """Each library the build asks for, with its exact version. A line that says anything else is refused."""
    wanted = {}
    for line in (line.split("#")[0].strip() for line in text.splitlines()):
        if not line:
            continue
        pin = PIN.fullmatch(line)
        if not pin:
            raise ValueError(f"not a library with an exact version: {line}")
        wanted[pin[1]] = pin[2]
    return wanted


def canonical(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def unpinned(wanted, version=lambda name: distribution(name).version):
    """What is installed otherwise than `wanted` says, as lines to show; empty when all is as asked."""
    wrong = []
    for name, pinned in wanted.items():
        try:
            found = version(name)
        except PackageNotFoundError:
            found = "missing"
        if found != pinned:
            wrong.append(f"{name}: {pinned} is asked for, {found} is installed")
    return wrong


def owners():
    """Which installed library each of its files belongs to, by the file's real place."""
    return {Path(os.path.realpath(file.locate())): library.metadata["Name"] for library in distributions() for file in library.files or ()}


def strangers(files, owner, home=ROOT, python=None):
    """How the libraries that would get into the app differ from BUNDLED: those too many, and those missing.

    `files` are the files the packaging tool gathered, and `owner` says which library a file belongs to. Our own
    files lie in `home` and Python's own in `python`. A file that lies anywhere else is a stranger under its own
    path, and so is one among the installed libraries that no library owns, under its folder's name.
    """
    python = Path(os.path.realpath(sys.base_prefix)) if python is None else python
    found, elsewhere = {"pyinstaller"}, set()
    for path in map(Path, files):
        parts = path.parts
        if "site-packages" in parts:
            # The packaging tool brings a few helper modules of its own that its list of files leaves out.
            found.add(owner.get(path) or ("pyinstaller" if "PyInstaller" in parts else parts[parts.index("site-packages") + 1]))
        elif not (path.is_relative_to(home) or path.is_relative_to(python)):
            elsewhere.add(path.as_posix())
    known = {canonical(name) for name in BUNDLED}
    found = {"pyinstaller" if canonical(name) in TOOL else canonical(name) for name in found}
    return sorted(found - known) + sorted(elsewhere), sorted(known - found)


def icon(folder):
    """The app's icon in every size, made from its picture with the system's own tools."""
    pictures = folder / f"{NAME}.iconset"
    shutil.rmtree(pictures, ignore_errors=True)
    pictures.mkdir(parents=True)
    for size in SIZES:
        for times, mark in ((1, ""), (2, "@2x")):
            run("/usr/bin/sips", "-z", size * times, size * times, PICTURE, "--out", pictures / f"icon_{size}x{size}{mark}.png",
                capture_output=True)
    target = folder / f"{NAME}.icns"
    run("/usr/bin/iconutil", "-c", "icns", pictures, "-o", target)
    return target


def licence(facts):
    """The name of a library's licence, from what the library says of itself."""
    # Older packages put their whole licence into the field for its name; its first line is the name.
    words = (facts.get("License") or "").strip()
    return facts.get("License-Expression") or (words.splitlines()[0] if words else "not named")


def notice(name):
    """One library's name, version, author and licence, and the licence texts it came with."""
    library = distribution(name)
    facts = library.metadata
    head = f"{facts['Name']} {library.version}\nLicence: {licence(facts)}\nAuthor: {facts.get('Author') or facts.get('Author-email') or 'not named'}\n"
    texts = [path.locate().read_text(encoding="utf8", errors="replace") for path in library.files or ()
             if ".dist-info/" in str(path) and LICENCE.search(path.name)]
    return head + "\n" + ("\n\n".join(texts) if texts else NO_TEXT)


def notices(folder):
    """Every licence that has to travel with the app, in one file."""
    python = Path(sysconfig.get_path("stdlib")) / "LICENSE.txt"
    pieces = [(ROOT / "THIRD_PARTY.md").read_text(encoding="utf8"), (ROOT / "LICENSE").read_text(encoding="utf8"),
              f"CPython {platform.python_version()}\n\n" + python.read_text(encoding="utf8", errors="replace")]
    pieces.extend(notice(name) for name in BUNDLED)
    target = folder / "Notices.txt"
    target.write_text(("\n\n" + "=" * 80 + "\n\n").join(pieces), encoding="utf8")
    return target


def plist(kind):
    """What an app for `kind` of Mac says about itself, beyond its name, identifier and version."""
    holder = next(line for line in (ROOT / "LICENSE").read_text(encoding="utf8").splitlines() if line.startswith("Copyright"))
    # Apple silicon began with macOS 11. An app that also runs on Intel goes back as far as the Python it carries.
    oldest = "11.0" if kind == "arm64" else sysconfig.get_config_var("MACOSX_DEPLOYMENT_TARGET")
    return {"CFBundleName": NAME, "CFBundleDisplayName": NAME, "CFBundleVersion": VERSION, "LSMinimumSystemVersion": oldest,
            "NSHumanReadableCopyright": f"{holder} and the Howlbox contributors. MIT License."}


def assemble(Analysis, PYZ, EXE, COLLECT, BUNDLE):
    """Put the app together. The spec file calls this with the packaging tool's own building blocks."""
    built_for = os.environ.get(ARCH) or platform.machine()
    known = tracked()
    files = shipped(name for name in known if name in ALONE or name.startswith(tuple(f"{folder}/" for folder in FOLDERS)))
    drawn = [picture.relative_to(ROOT).as_posix() for picture in (PICTURE, disk_window.PICTURE)]
    unknown = [name for name in drawn if name not in known]
    if unknown:
        raise SystemExit("The app would hold pictures that git does not track: " + ", ".join(unknown))
    found_at = {name: lying(ROOT / name) for name in (*files, *drawn)}
    gone = [name for name, what in found_at.items() if what == "missing"]
    if gone:
        raise SystemExit("Tracked, but not in the working folder: " + ", ".join(gone))
    # A link is tracked as a link and a repository kept inside this one as a single entry, but the packaging tool
    # copies what they hold, and that may lie anywhere.
    odd = [name for name, what in found_at.items() if what != "file"]
    if odd:
        raise SystemExit("Tracked, but not a plain file, so what would go in is not what git tracks: " + ", ".join(odd))
    lacking = switzer.wrong()
    if lacking:
        raise SystemExit("Not the files scripts/macos/switzer.py names: " + ", ".join(lacking))
    files = [*files, *switzer.FILES]
    modules = sorted(Path(name).stem for name in files if re.fullmatch(r"panel/[^/]+\.py", name))
    found = Analysis([str(ENTRY)], pathex=[str(ROOT / "panel"), str(SHARED), str(ROOT)], hiddenimports=modules, excludes=list(EXCLUDED),
                     datas=[(str(ROOT / name), str(Path(name).parent)) for name in files] + [(str(WORK / "Notices.txt"), "."), (str(disk_window.PICTURE), ".")])
    gathered = [os.path.realpath(file) for _, file, _ in (*found.pure, *found.binaries, *found.datas)]
    extra, missing = strangers(gathered, owners())
    if extra or missing:
        raise SystemExit(f"The app would not hold the libraries BUNDLED and THIRD_PARTY.md name. Too many: {extra}. Missing: {missing}.")
    # Our own modules, in whatever folder of the repository they lie, run from their source files as they lie
    # there, so they are not packed as well. One that git does not track is not ours to hand on.
    ours = {own(entry[1]): entry for entry in found.pure if own(entry[1])}
    untracked = sorted(set(ours) - set(known))
    if untracked:
        raise SystemExit("The panel uses modules that git does not track: " + ", ".join(untracked))
    shared = [(lying, entry[1], "DATA") for lying, entry in ours.items() if lying not in files]
    program = EXE(PYZ([entry for entry in found.pure if entry not in ours.values()]), found.scripts, [], exclude_binaries=True,
                  name=NAME, console=False, upx=False, argv_emulation=False, codesign_identity=None, entitlements_file=None,
                  target_arch=built_for)
    parts = COLLECT(program, found.binaries, [*found.datas, *shared], upx=False, name=NAME)
    BUNDLE(parts, name=f"{NAME}.app", icon=str(WORK / f"{NAME}.icns"), bundle_identifier=IDENTIFIER, version=VERSION,
           info_plist=plist(built_for))


def altered():
    """Tracked files that differ from the last commit. They go into the app as they are, so the build says which."""
    listed = run("git", "-C", ROOT, "diff", "--name-only", "-z", "HEAD", capture_output=True).stdout.decode("utf8")
    return sorted(name for name in listed.split("\0") if name)


def kind(arguments):
    """The kind of Mac to build for: the one named with `--arch=`, else this one."""
    named = [argument.split("=", 1)[1] for argument in arguments if argument.startswith("--arch=")]
    return named[-1] if named else platform.machine()


def package(kind):
    """Run the packaging tool on a spec file that hands over to `assemble`."""
    spec = WORK / f"{NAME}.spec"
    spec.write_text(f"import sys\nsys.path.insert(0, {str(HERE)!r})\nimport build_macos\n"
                    "build_macos.assemble(Analysis, PYZ, EXE, COLLECT, BUNDLE)\n", encoding="utf8")
    run(sys.executable, "-B", "-m", "PyInstaller", "--noconfirm", "--distpath", DIST, "--workpath", WORK / "work", spec, cwd=ROOT,
        env={**os.environ, ARCH: kind})
    # The tool leaves the app's parts in a folder of their own beside the app. Only the app is wanted.
    shutil.rmtree(DIST / NAME, ignore_errors=True)
    return DIST / f"{NAME}.app"


def image_path(kind):
    return DIST / f"{NAME}-{VERSION}-{kind}.dmg"


def disk_image(app, target):
    """A disk image holding the app and a link to the Applications folder, in a window laid out for dragging the one to the other."""
    stage = WORK / "image"
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True)
    # ditto keeps the app's links and its seal.
    run("/usr/bin/ditto", app, stage / app.name)
    (stage / "Applications").symlink_to("/Applications")
    (stage / ".DS_Store").write_bytes(disk_window.layout(NAME, app.name))
    run("/usr/bin/hdiutil", "create", "-volname", NAME, "-srcfolder", stage, "-fs", "HFS+", "-format", "UDZO", "-ov", target, capture_output=True)
    return target


def archive_path(kind):
    return DIST / f"{NAME}-{VERSION}-{kind}.zip"


def archive(app, target):
    """The app alone in an archive, which a Mac unpacks to the app itself: opened, it is its own installer."""
    target.unlink(missing_ok=True)
    # Links and the seal are kept. The marks this Mac has put on the files are left out: other tools would unpack them as files of their own.
    run("/usr/bin/ditto", "-c", "-k", "--norsrc", "--noextattr", "--noacl", "--keepParent", app, target)
    return target


def checksum(file):
    """Write the file's SHA-256 beside it, in a line that ends the Unix way, so `shasum -c` accepts it."""
    target = file.with_name(file.name + ".sha256")
    target.write_bytes(f"{sha256(file.read_bytes()).hexdigest()}  {file.name}\n".encode("ascii"))
    return target


def checks(app, image, packed, kind):
    """The checks against the finished app, its disk image and its archive. Returns 0 when all of them pass."""
    asked = {**os.environ, "HOWLBOX_APP": str(app), "HOWLBOX_DMG": str(image), "HOWLBOX_ZIP": str(packed), "HOWLBOX_KIND": kind}
    return subprocess.run([sys.executable, "-B", "-m", "unittest", "-v", CHECKS], cwd=ROOT, env=asked).returncode


def main(arguments):
    if sys.platform != "darwin":
        print("Howlbox.app is built on a Mac.", file=sys.stderr)
        return 2
    built_for = kind(arguments)
    odd = [argument for argument in arguments if argument != "--check" and not argument.startswith("--arch=")]
    if odd or built_for not in KINDS:
        print(f"Not understood: {' '.join(odd) or built_for}. {OPTIONS}{', '.join(KINDS)}.", file=sys.stderr)
        return 2
    app, image, packed = DIST / f"{NAME}.app", image_path(built_for), archive_path(built_for)
    if "--check" not in arguments:
        wrong = unpinned(pins(PINS.read_text(encoding="utf8")))
        if wrong:
            print("\n".join([*wrong, f"Install what the build asks for: {sys.executable} -m pip install -r {PINS.relative_to(ROOT)}"]), file=sys.stderr)
            return 2
        switzer.fetch()
        WORK.mkdir(parents=True, exist_ok=True)
        icon(WORK)
        notices(WORK)
        package(built_for)
        disk_image(app, image)
        archive(app, packed)
        print(f"Built {app}, {image} and {packed}")
        for file in (image, packed):
            print(checksum(file).read_text(encoding="ascii").strip())
        changed = altered()
        if changed:
            print("Built from files that differ from the last commit: " + ", ".join(changed), file=sys.stderr)
    return checks(app, image, packed, built_for)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
