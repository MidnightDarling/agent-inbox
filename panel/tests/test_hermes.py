"""The faces of Hermes's agents, read from made-up profile folders in a throwaway folder."""
import base64
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import service  # noqa: F401  (puts the shared readers on the search path)
import panel_hermes

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 24
LOOK = """description: A made-up agent
ui_meta:
  other-app:
    color: '#000000'
  hermes-bots:
    imageKind: {kind}
    custom: true
    color: '{color}'
    shape: orb:12
_ui_meta_revisions:
  hermes-bots: 2
color: '#ffffff'
"""


class Faces(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def agent(self, name, kind="photo", color="#7A3EC8", picture=PNG, look=True):
        folder = self.root / name
        (folder / "assets").mkdir(parents=True)
        (folder / "state.db").write_bytes(b"")
        if look:
            (folder / "profile.yaml").write_text(LOOK.format(kind=kind, color=color), "utf8")
        if picture is not None:
            (folder / "assets" / "avatar.png").write_bytes(picture)
        return folder

    def faces(self):
        return panel_hermes.Faces(lambda: {path.name: path for path in self.root.iterdir()})

    def test_an_agent_with_a_picture_shows_it_in_its_own_color(self):
        self.agent("scout")
        face = self.faces()({"scout"})["scout"]
        self.assertEqual(face, {"color": "#7a3ec8", "picture": "data:image/png;base64," + base64.b64encode(PNG).decode()})

    def test_only_the_look_hermes_keeps_for_its_window_is_read(self):
        # The color of another block, or of the file's top level, is no agent's color.
        self.assertEqual(panel_hermes.chosen(LOOK.format(kind="shape", color="#2c9e6a")),
                         {"imageKind": "shape", "custom": "true", "color": "#2c9e6a", "shape": "orb:12"})

    def test_an_agent_drawn_as_a_shape_has_its_color_and_no_picture(self):
        self.agent("muse", kind="shape", color="#d9542b")
        self.assertEqual(self.faces()({"muse"}), {"muse": {"color": "#d9542b"}})

    def test_a_picture_without_a_look_is_still_shown(self):
        self.agent("quiet", look=False)
        self.assertEqual(set(self.faces()({"quiet"})["quiet"]), {"picture"})

    def test_what_cannot_be_trusted_is_left_out(self):
        self.agent("odd", color="red; background: url(x)", picture=b"<svg onload=alert(1)>")
        self.agent("huge", picture=PNG + b"\0" * panel_hermes.LARGEST)
        self.assertEqual(self.faces()({"odd", "huge", "gone"}), {"odd": {}, "huge": {"color": "#7a3ec8"}})

    def test_a_look_too_long_to_be_one_is_not_read(self):
        folder = self.agent("long", kind="shape")
        (folder / "profile.yaml").write_text(LOOK.format(kind="shape", color="#7a3ec8") + "#" * panel_hermes.LONGEST_LOOK, "utf8")
        self.assertEqual(set(self.faces()({"long"})["long"]), {"picture"})

    def test_a_picture_that_is_no_plain_file_is_not_read(self):
        folder = self.agent("odd", picture=None)
        (folder / "assets" / "avatar.png").mkdir()
        self.assertEqual(self.faces()({"odd"}), {"odd": {"color": "#7a3ec8"}})

    def test_webp_and_jpeg_pictures_keep_their_own_type(self):
        self.assertEqual(panel_hermes.kind_of(b"RIFF\0\0\0\0WEBPVP8 "), "image/webp")
        self.assertEqual(panel_hermes.kind_of(b"\xff\xd8\xff\xe0"), "image/jpeg")
        self.assertIsNone(panel_hermes.kind_of(b"GIF89a"))

    def test_a_face_is_read_again_only_after_it_changed(self):
        folder = self.agent("scout")
        faces = self.faces()
        first = faces({"scout"})["scout"]
        self.assertIs(faces({"scout"})["scout"], first)
        (folder / "profile.yaml").write_text(LOOK.format(kind="shape", color="#3a7bd5") + "\n", "utf8")
        self.assertEqual(faces({"scout"})["scout"], {"color": "#3a7bd5"})


if __name__ == "__main__":
    unittest.main()
