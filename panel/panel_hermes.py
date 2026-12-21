"""The faces of Hermes's agents: the color and the picture each profile was given in Hermes.

Hermes keeps one folder per agent. In it, `profile.yaml` holds the look the user chose in Hermes's own window
(a picture, or a shape in one color) and `assets/avatar.png` holds the picture. Both are only read, and both come
from another app's folder, so nothing in them is taken on trust: a color that is not a plain hex color, a look
that cannot be found, or a picture that is not a small PNG, JPEG or WebP is left out, and the page then falls
back to drawing less.
"""
import base64
import re

from desktop_feeds import hermes_profiles

# Large enough for the pictures Hermes saves, small enough that a stray file never weighs down the page.
LARGEST = 512 * 1024
# A profile.yaml is a few lines; more than this is no look worth reading.
LONGEST_LOOK = 64 * 1024
COLOR = re.compile(r"#[0-9a-fA-F]{6}")
PICTURES = ((b"\x89PNG\r\n\x1a\n", "image/png"), (b"\xff\xd8\xff", "image/jpeg"))
# The only lines of profile.yaml that are read: plain `key: value` pairs under `ui_meta:` and `hermes-bots:`.
PAIR = re.compile(r"^ {4}([A-Za-z]+):\s*(.*?)\s*$")


def chosen(text):
    """What the user chose for an agent in Hermes's window: its look's plain values, by name.

    The file is YAML. Only the one block that holds the look is read, line by line, so that no YAML library is
    needed and nothing else in the file is ever looked at.
    """
    found, inside, block = {}, False, False
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line.startswith(" "):
            inside, block = line.rstrip() == "ui_meta:", False
        elif inside and re.fullmatch(r" {2}\S.*", line):
            block = line.strip() == "hermes-bots:"
        elif block and (pair := PAIR.match(line)):
            found[pair[1]] = pair[2].strip("'\"")
    return found


def kind_of(data):
    """The type of a picture, by its first bytes, or None when it is no picture the page draws."""
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return next((kind for sign, kind in PICTURES if data.startswith(sign)), None)


def picture(path):
    """A picture as an address the page can show, or None."""
    try:
        # Only a plain file, and never more of it than a picture may weigh: a pipe or a device would never end.
        if not path.is_file() or path.stat().st_size > LARGEST:
            return None
        with path.open("rb") as file:
            data = file.read(LARGEST + 1)
    except OSError:
        return None
    kind = kind_of(data) if len(data) <= LARGEST else None
    return f"data:{kind};base64,{base64.b64encode(data).decode('ascii')}" if kind else None


def face(folder):
    """One agent's face: the color it was given and its picture, each one present only when it could be read.

    A look that is a shape has no picture, even where an old one is still in the folder.
    """
    look = {}
    path = folder / "profile.yaml"
    try:
        # Only a plain file, and only its first bytes: a pipe or a huge file would hold up the panel.
        if path.is_file():
            with path.open("rb") as file:
                text = file.read(LONGEST_LOOK + 1)
            if len(text) <= LONGEST_LOOK:
                look = chosen(text.decode("utf8", errors="replace"))
    except OSError:
        pass
    found = {}
    if COLOR.fullmatch(look.get("color", "")):
        found["color"] = look["color"].lower()
    if look.get("imageKind") != "shape":
        drawn = picture(folder / "assets" / "avatar.png")
        if drawn:
            found["picture"] = drawn
    return found


class Faces:
    """The faces of the agents that spoke, read again only when an agent's files have changed."""

    def __init__(self, profiles=hermes_profiles):
        self._profiles = profiles
        self._known = {}

    @staticmethod
    def _marker(folder):
        marks = []
        for path in (folder / "profile.yaml", folder / "assets" / "avatar.png"):
            try:
                stat = path.stat()
                marks.append((stat.st_mtime_ns, stat.st_size))
            except OSError:
                marks.append(None)
        return tuple(marks)

    def __call__(self, names):
        """The faces of the agents named, by name. An agent whose folder is gone is left out."""
        folders = self._profiles()
        faces = {}
        for name in sorted(names):
            folder = folders.get(name)
            if folder is None:
                continue
            marker = self._marker(folder)
            known = self._known.get(name)
            if not known or known[0] != marker:
                known = (marker, face(folder))
                self._known[name] = known
            faces[name] = known[1]
        return faces
