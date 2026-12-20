"""Build Howlbox.app and its disk image in dist/, unsigned.

    panel/.venv/bin/python -B build_macos.py                     the app, its disk image, then the checks
    panel/.venv/bin/python -B build_macos.py --arch=universal2   the same, for Apple silicon and Intel in one
    panel/.venv/bin/python -B build_macos.py --check             only the checks, on what is in dist/

Without --arch the app is for the kind of Mac this runs on. Building for another kind, or for both, needs a
Python that holds both, such as the one from python.org.

The app starts the web panel through panel/packaged.py. Our own files are put into it as they lie in the
repository, so the panel runs there unchanged; only the libraries are packed the packaging tool's way. Only
files that git tracks go in, so nothing that merely lies in someone's folder can get into the app.
"""
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, distribution, packages_distributions
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import sysconfig

from alerts import VERSION

ROOT = Path(__file__).resolve().parent
NAME = "Howlbox"
IDENTIFIER = "io.github.midnightdarling.howlbox"
ENTRY = ROOT / "panel" / "packaged.py"
PICTURE = ROOT / "panel" / "icon" / "agent-inbox.png"
PINS = ROOT / "requirements-macos-app.txt"
WORK = ROOT / "build" / "macos"
DIST = ROOT / "dist"
CHECKS = "test_macos_app"
# The kinds of Mac an app can be built for, and the variable that tells the packaging tool which one.
KINDS = ("arm64", "x86_64", "universal2")
ARCH = "HOWLBOX_ARCH"

# What is put into the app as it lies here: these folders, and these single files.
FOLDERS = ("panel", "gallery")
ALONE = ("HOWL.md",)
# Files in those folders that the running panel never opens.
LEFT_OUT = ("panel/tests/", "panel/README.md", "panel/package.json", "panel/requirements.txt", "panel/.gitignore",
            "panel/icon/model.py", "panel/packaged.py")
# The app marks are other people's. They are not in the repository, and they stay out of the app as well.
MARKS = "panel/marks/"
# The libraries that end up in the app, with the packaging tool, whose bootloader starts it. THIRD_PARTY.md names
# each of them, and the build stops if the app would hold another library, or lack one of these.
BUNDLED = ("pywebview", "bottle", "proxy_tools", "typing_extensions", "pyobjc-core", "pyobjc-framework-Cocoa",
           "pyobjc-framework-UniformTypeIdentifiers", "pyobjc-framework-WebKit", "pyinstaller")
# Only Ming's Qt panel and the Windows backend use these. Left out even where they happen to be installed.
EXCLUDED = ("PySide6", "shiboken6", "psutil")
# The sizes of picture an app icon holds, in points; each also at twice the size.
SIZES = (16, 32, 128, 256, 512)
LICENCE = re.compile(r"licen[cs]e|copying|notice", re.I)


def run(*command, **options):
    return subprocess.run([str(part) for part in command], check=True, **options)


def tracked(*paths):
    """The files git tracks under `paths`, as paths from the repository's root."""
    listed = run("git", "-C", ROOT, "ls-files", "-z", "--", *paths, capture_output=True).stdout
    return sorted(name for name in listed.decode("utf8").split("\0") if name)


def shipped(files):
    """Those of `files` that go into the app."""
    return [name for name in files if not name.startswith((*LEFT_OUT, MARKS))]


def pins(text):
    """Each library the build asks for, with its exact version."""
    lines = (line.split("#")[0].strip() for line in text.splitlines())
    return dict(line.split("==") for line in lines if line)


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


def strangers(modules, owners):
    """How the libraries that would get into the app differ from BUNDLED: those too many, and those missing.

    `modules` are (name, file) pairs. Only what lies among the installed libraries counts; `owners` says which
    library a module belongs to.
    """
    found = {"pyinstaller"}
    for name, file in modules:
        parts = Path(file).parts
        if "site-packages" not in parts:
            continue
        top = re.split(r"[./]", name)[0]
        # The packaging tool brings a few helper modules of its own, which belong to no library.
        found.update(owners.get(top) or (["pyinstaller"] if "PyInstaller" in parts else [top]))
    known, found = {canonical(name) for name in BUNDLED}, {canonical(name) for name in found}
    return sorted(found - known), sorted(known - found)


def icon(folder):
    """The app's icon, made from the Dock picture with the system's own tools."""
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


def notice(name):
    """One library's name, version, author and licence, and the licence texts it came with."""
    library = distribution(name)
    facts = library.metadata
    # Older packages put their whole licence into the field for its name; its first line is the name.
    licence = facts.get("License-Expression") or (facts.get("License") or "not named").strip().splitlines()[0]
    head = f"{facts['Name']} {library.version}\nLicence: {licence}\nAuthor: {facts.get('Author') or facts.get('Author-email') or 'not named'}\n"
    texts = [path.locate().read_text(encoding="utf8", errors="replace") for path in library.files or ()
             if ".dist-info/" in str(path) and LICENCE.search(path.name)]
    return head + "\n" + ("\n\n".join(texts) if texts else "This package came without a licence text of its own.")


def notices(folder):
    """Every licence that has to travel with the app, in one file."""
    python = Path(sysconfig.get_path("stdlib")) / "LICENSE.txt"
    pieces = [(ROOT / "THIRD_PARTY.md").read_text(encoding="utf8"), (ROOT / "LICENSE").read_text(encoding="utf8"),
              f"CPython {platform.python_version()}\n\n" + python.read_text(encoding="utf8", errors="replace")]
    pieces.extend(notice(name) for name in BUNDLED)
    target = folder / "Notices.txt"
    target.write_text(("\n\n" + "=" * 80 + "\n\n").join(pieces), encoding="utf8")
    return target


def plist():
    """What the app says about itself, beyond its name, identifier and version."""
    holder = next(line for line in (ROOT / "LICENSE").read_text(encoding="utf8").splitlines() if line.startswith("Copyright"))
    return {"CFBundleName": NAME, "CFBundleDisplayName": NAME, "CFBundleVersion": VERSION,
            "LSMinimumSystemVersion": sysconfig.get_config_var("MACOSX_DEPLOYMENT_TARGET"),
            "NSHumanReadableCopyright": f"{holder} and the Howlbox contributors. MIT License."}


def assemble(Analysis, PYZ, EXE, COLLECT, BUNDLE):
    """Put the app together. The spec file calls this with the packaging tool's own building blocks."""
    files = shipped(tracked(*FOLDERS, *ALONE))
    modules = sorted(Path(name).stem for name in files if re.fullmatch(r"panel/[^/]+\.py", name))
    found = Analysis([str(ENTRY)], pathex=[str(ROOT / "panel"), str(ROOT)], hiddenimports=modules, excludes=list(EXCLUDED),
                     datas=[(str(ROOT / name), str(Path(name).parent)) for name in files] + [(str(WORK / "Notices.txt"), ".")])
    extra, missing = strangers([(name, file) for name, file, _ in (*found.pure, *found.binaries)], packages_distributions())
    if extra or missing:
        raise SystemExit(f"The app would not hold the libraries BUNDLED and THIRD_PARTY.md name. Too many: {extra}. Missing: {missing}.")
    # Our own modules run from their source files, as they lie in the repository, so they are not packed as well.
    ours = [entry for entry in found.pure if Path(entry[1]).parent in (ROOT, ROOT / "panel")]
    untracked = sorted(Path(file).name for _, file, _ in ours if Path(file).parent == ROOT / "panel" and f"panel/{Path(file).name}" not in files)
    if untracked:
        raise SystemExit("The panel uses modules that git does not track: " + ", ".join(untracked))
    shared = [(Path(file).name, file, "DATA") for _, file, _ in ours if Path(file).parent == ROOT]
    program = EXE(PYZ([entry for entry in found.pure if entry not in ours]), found.scripts, [], exclude_binaries=True,
                  name=NAME, console=False, upx=False, argv_emulation=False, codesign_identity=None, entitlements_file=None,
                  target_arch=os.environ.get(ARCH) or None)
    gathered = COLLECT(program, found.binaries, [*found.datas, *shared], upx=False, name=NAME)
    BUNDLE(gathered, name=f"{NAME}.app", icon=str(WORK / f"{NAME}.icns"), bundle_identifier=IDENTIFIER, version=VERSION,
           info_plist=plist())


def kind(arguments):
    """The kind of Mac to build for: the one named with `--arch=`, else this one."""
    named = [argument.split("=", 1)[1] for argument in arguments if argument.startswith("--arch=")]
    return named[-1] if named else platform.machine()


def package(kind):
    """Run the packaging tool on a spec file that hands over to `assemble`."""
    spec = WORK / f"{NAME}.spec"
    spec.write_text(f"import sys\nsys.path.insert(0, {str(ROOT)!r})\nimport build_macos\n"
                    "build_macos.assemble(Analysis, PYZ, EXE, COLLECT, BUNDLE)\n", encoding="utf8")
    run(sys.executable, "-B", "-m", "PyInstaller", "--noconfirm", "--distpath", DIST, "--workpath", WORK / "work", spec, cwd=ROOT,
        env={**os.environ, ARCH: kind})
    # The tool leaves the app's parts in a folder of their own beside the app. Only the app is wanted.
    shutil.rmtree(DIST / NAME, ignore_errors=True)
    return DIST / f"{NAME}.app"


def image_path(kind):
    return DIST / f"{NAME}-{VERSION}-{kind}.dmg"


def disk_image(app, target):
    """A disk image holding the app and a link to the Applications folder, to install it by dragging."""
    stage = WORK / "image"
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True)
    # ditto keeps the app's links and its seal.
    run("/usr/bin/ditto", app, stage / app.name)
    (stage / "Applications").symlink_to("/Applications")
    run("/usr/bin/hdiutil", "create", "-volname", NAME, "-srcfolder", stage, "-format", "UDZO", "-ov", target, capture_output=True)
    return target


def checksum(file):
    """Write the file's SHA-256 beside it, in a line that ends the Unix way, so `shasum -c` accepts it."""
    target = file.with_name(file.name + ".sha256")
    target.write_bytes(f"{sha256(file.read_bytes()).hexdigest()}  {file.name}\n".encode("ascii"))
    return target


def checks(app, image):
    """The checks against the finished app and its disk image. Returns 0 when all of them pass."""
    asked = {**os.environ, "HOWLBOX_APP": str(app), "HOWLBOX_DMG": str(image)}
    return subprocess.run([sys.executable, "-B", "-m", "unittest", "-v", CHECKS], cwd=ROOT, env=asked).returncode


def main(arguments):
    if sys.platform != "darwin":
        print("Howlbox.app is built on a Mac.", file=sys.stderr)
        return 2
    built_for = kind(arguments)
    if built_for not in KINDS:
        print(f"{built_for} is no kind of Mac to build for. The kinds are: {', '.join(KINDS)}.", file=sys.stderr)
        return 2
    app, image = DIST / f"{NAME}.app", image_path(built_for)
    if "--check" not in arguments:
        wrong = unpinned(pins(PINS.read_text(encoding="utf8")))
        if wrong:
            print("\n".join([*wrong, f"Install what the build asks for: {sys.executable} -m pip install -r {PINS.name}"]), file=sys.stderr)
            return 2
        WORK.mkdir(parents=True, exist_ok=True)
        icon(WORK)
        notices(WORK)
        package(built_for)
        disk_image(app, image)
        print(f"Built {app} and {image}\n{checksum(image).read_text(encoding='ascii').strip()}")
    return checks(app, image)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
