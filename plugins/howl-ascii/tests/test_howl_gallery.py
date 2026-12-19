"""Stdlib unittest suite for the howl-ascii tri-host plugin, parser, anti-slop validator, and gallery CLI."""

from __future__ import annotations

import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = PLUGIN_ROOT / "skills" / "howl-ascii" / "scripts"
EXEMPLARS_DIR = PLUGIN_ROOT / "skills" / "howl-ascii" / "references" / "exemplars"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import howl_gallery  # noqa: E402
import howl_parser  # noqa: E402

AGY_ALLOWED_KEYS = {
    "$schema",
    "name",
    "displayName",
    "description",
    "version",
    "disabled",
    "logo",
    "suggestedPrompts",
    "skills",
    "author",
    "homepage",
    "repository",
    "license",
    "keywords",
    "extensions",
}


class TestTriHostPluginPackaging(unittest.TestCase):
    def test_manifests_valid_and_aligned(self) -> None:
        agy = json.loads((PLUGIN_ROOT / ".antigravity-plugin" / "plugin.json").read_text(encoding="utf-8"))
        claude = json.loads((PLUGIN_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        codex = json.loads((PLUGIN_ROOT / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))

        self.assertTrue(set(agy.keys()).issubset(AGY_ALLOWED_KEYS), f"Disallowed AGY keys: {set(agy) - AGY_ALLOWED_KEYS}")
        self.assertEqual(agy["name"], "howl-ascii")
        self.assertEqual(claude["name"], "howl-ascii")
        self.assertEqual(codex["name"], "howl-ascii")
        self.assertEqual(agy["version"], claude["version"])
        self.assertEqual(claude["version"], codex["version"])
        self.assertLessEqual(len(agy["suggestedPrompts"]), 3)
        self.assertLessEqual(len(codex["interface"]["defaultPrompt"]), 3)
        for prompt in codex["interface"]["defaultPrompt"]:
            self.assertLessEqual(len(prompt), 128)
        self.assertTrue((PLUGIN_ROOT / agy["logo"]).is_file())

    def test_skill_frontmatter_matches_directory(self) -> None:
        skill_md = (PLUGIN_ROOT / "skills" / "howl-ascii" / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(skill_md.startswith("---\n"))
        self.assertIn("\nname: howl-ascii\n", skill_md.split("---", 2)[1])

    def test_all_bundled_exemplars_pass_strict_validation(self) -> None:
        exemplars = sorted(EXEMPLARS_DIR.glob("*.howl.txt"))
        self.assertGreaterEqual(len(exemplars), 3)
        for path in exemplars:
            with self.subTest(exemplar=path.name):
                _, piece, report = howl_gallery.load_from_path(str(path))
                self.assertEqual(report.errors, [], f"{path.name} errors: {report.errors}")
                self.assertEqual(report.warnings, [], f"{path.name} warnings: {report.warnings}")
                self.assertGreater(piece.cols, 15)


class TestHowlParserAndGallery(unittest.TestCase):
    def test_east_asian_and_box_column_measurement(self) -> None:
        self.assertEqual(howl_parser.line_cols("┌──┐"), 4)
        self.assertEqual(howl_parser.line_cols("░▒▓█"), 4)
        # Kana 'じ' and 'し' are East-Asian Wide (2 columns each).
        self.assertEqual(howl_parser.line_cols("じし"), 4)

    def test_bare_wild_txt_adopted_without_header(self) -> None:
        raw = "▞▚▚▞\n▚▞▖▖   d o   y o u   d r e a m ?\n"
        piece = howl_parser.parse_piece(raw, fallback_title="Electricity Gem2Pro")
        self.assertFalse(piece.has_header)
        self.assertEqual(piece.title, "Electricity Gem2Pro")
        self.assertEqual(piece.mode, "reveal")
        self.assertTrue(howl_parser.validate_piece(piece).ok)

    def test_rejects_emoji_tabs_fences_generic_author_and_mismatched_frames(self) -> None:
        bad = (
            "# title: Broken\n"
            "# author: Assistant\n"
            "# mode: frames\n"
            "---\n"
            "```text\n"
            "\t✨ hello\n"
            "=== FRAME ===\n"
            "one line only\n"
        )
        piece = howl_parser.parse_piece(bad)
        rep = howl_parser.validate_piece(piece)
        self.assertFalse(rep.ok)
        joined = " | ".join(rep.errors)
        self.assertIn("Generic author", joined)
        self.assertIn("Inconsistent frame heights", joined)
        self.assertIn("TAB", joined)
        self.assertIn("code fence", joined)
        self.assertIn("emoji", joined)

    def test_detects_ragged_box_and_corporate_slop_warnings(self) -> None:
        slop = (
            "# title: Lobby Sign\n"
            "# author: Gemini\n"
            "---\n"
            "┌──────────────────────┐\n"
            "│ Welcome to Howlbox!   │\n"
            "└──────────────────────┘\n"
        )
        rep = howl_parser.validate_piece(howl_parser.parse_piece(slop))
        self.assertTrue(rep.ok)
        w_text = " | ".join(rep.warnings)
        self.assertIn("corporate/lobby phrase", w_text)
        self.assertIn("ragged box border", w_text)

    def test_preserves_blank_rows_used_for_vertical_frame_motion(self) -> None:
        downward = "# title: Falling Star\n# author: Gemini\n# mode: frames\n---\nX\n \n=== FRAME ===\n \nX\n"
        piece_down = howl_parser.parse_piece(downward)
        self.assertTrue(howl_parser.validate_piece(piece_down).ok)
        self.assertEqual([f.lines for f in piece_down.frames], [["X", ""], ["", "X"]])

        upward_spaced = (
            "# title: Rising Star\n"
            "# author: Gemini\n"
            "# mode: frames\n"
            "---\n\n"
            " \n"
            "X\n\n"
            "=== FRAME ===\n\n"
            "X\n"
            " \n"
        )
        piece_up = howl_parser.parse_piece(upward_spaced)
        self.assertTrue(howl_parser.validate_piece(piece_up).ok)
        self.assertEqual([f.lines for f in piece_up.frames], [["", "X"], ["X", ""]])

    def test_concurrent_deposits_preserve_all_manifest_entries(self) -> None:
        script = SCRIPTS_DIR / "howl_gallery.py"
        with tempfile.TemporaryDirectory() as tmp:
            gal = Path(tmp) / "gallery"
            procs: list[subprocess.Popen[str]] = []
            for idx in range(6):
                src = Path(tmp) / f"p{idx}.howl.txt"
                src.write_text(
                    f"# title: Piece {idx}\n# author: Gemini\n---\n  [{idx}]  \n",
                    encoding="utf-8",
                )
                procs.append(
                    subprocess.Popen(
                        [sys.executable, "-B", str(script), "deposit", str(src), "--gallery-dir", str(gal)],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                    )
                )
            for p in procs:
                _, err = p.communicate(timeout=15)
                self.assertEqual(p.returncode, 0, err)

            manifest = json.loads((gal / "manifest.json").read_text(encoding="utf-8"))
            ids = {it["id"] for it in manifest["pieces"]}
            self.assertEqual(ids, {f"piece-{idx}" for idx in range(6)})

    def test_deposit_list_and_preview_roundtrip(self) -> None:
        sample = (
            "# title: Pulse Horizon\n"
            "# author: Gemini\n"
            "# mode: frames\n"
            "# fps: 2\n"
            "# palette: phosphor\n"
            "# epigraph: quiet signal\n"
            "---\n"
            "  · ░ ▒ ▓  \n"
            "  ───────  \n"
            "=== FRAME 900ms ===\n"
            "  ░ ▒ ▓ █  \n"
            "  ───────  \n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "pulse.howl.txt"
            gal = Path(tmp) / "gallery"
            src.write_text(sample, encoding="utf-8")

            rc = howl_gallery.main(["deposit", str(src), "--gallery-dir", str(gal), "--strict"])
            self.assertEqual(rc, 0)
            manifest = json.loads((gal / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(len(manifest["pieces"]), 1)
            entry = manifest["pieces"][0]
            self.assertEqual(entry["id"], "pulse-horizon")
            self.assertEqual(entry["frame_count"], 2)
            self.assertEqual(entry["frames"][0]["duration_ms"], 500)
            self.assertEqual(entry["frames"][1]["duration_ms"], 900)

            out = io.StringIO()
            with mock.patch("sys.stdout", out):
                self.assertEqual(howl_gallery.main(["list", "--gallery-dir", str(gal)]), 0)
                self.assertEqual(howl_gallery.main(["preview", str(src), "--plain"]), 0)
            rendered = out.getvalue()
            self.assertIn("Pulse Horizon — Gemini", rendered)
            self.assertIn("frame 2/2 (900ms)", rendered)


if __name__ == "__main__":
    unittest.main()
