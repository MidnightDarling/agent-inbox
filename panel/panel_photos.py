"""The photos of Grok's bots, as Grok keeps them on this computer.

A bot in Grok has a drawn head or a photo. Its record then names the photo (`avatarPhoto`), and Grok keeps a copy of it
in a folder of its own, in a file of that name. The files are only read. The name comes from another app's record, so it
is taken only when it is a plain name, and the file only when it is a small PNG, JPEG or WebP.
"""
import re

import grok
from panel_hermes import picture

FOLDER = "roster-avatars"
NAME = re.compile(r"[A-Za-z0-9_-]{1,128}")
# What the photos go by among the faces on the page, so that none can be taken for the face of an agent of Hermes.
BOT_FACE = "grok:"


def photo_name(row):
    """The name of the photo a bot's record speaks of, or None when it has none."""
    photo = row.get("avatarPhoto")
    name = photo.get("key") if isinstance(photo, dict) and photo.get("kind") == "file" else None
    return name if isinstance(name, str) and NAME.fullmatch(name) else None


class Photos:
    """The photos of the bots that spoke, each read again only when its file has changed."""

    def __init__(self, folder=None):
        self._folder = folder
        self._known = {}

    def __call__(self, names):
        """The photos named, by the name the page knows them by. One that is not there, or cannot be used, is left out."""
        folder = grok.RECORDS.parent / FOLDER if self._folder is None else self._folder
        found = {}
        for face in sorted(names):
            path = folder / face.removeprefix(BOT_FACE)
            try:
                state = path.stat()
            except OSError:
                continue
            mark = (state.st_mtime_ns, state.st_size)
            if self._known.get(face, (None,))[0] != mark:
                self._known[face] = (mark, picture(path))
            if self._known[face][1]:
                found[face] = {"picture": self._known[face][1]}
        return found
