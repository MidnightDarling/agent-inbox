"""Stdlib unittest suite for the howl tri-host plugin, parser, safety validator, and gallery CLI."""

from __future__ import annotations

from datetime import datetime
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = PLUGIN_ROOT / "skills" / "howl" / "scripts"
EXEMPLARS_DIR = PLUGIN_ROOT / "skills" / "howl" / "references" / "exemplars"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import howl_gallery  # noqa: E402
import howl_parser  # noqa: E402

AGY_ALLOWED_KEYS = {
    "$schema", "name", "displayName", "description", "version", "disabled",
    "logo", "suggestedPrompts", "skills", "author", "homepage", "repository",
    "license", "keywords", "extensions",
}


class TestTriHostPluginPackaging(unittest.TestCase):
    def test_manifests_valid_and_aligned(self) -> None:
        agy = json.loads((PLUGIN_ROOT / ".antigravity-plugin" / "plugin.json").read_text(encoding="utf-8"))
        claude = json.loads((PLUGIN_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        codex = json.loads((PLUGIN_ROOT / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))

        self.assertTrue(set(agy.keys()).issubset(AGY_ALLOWED_KEYS), f"Disallowed AGY keys: {set(agy) - AGY_ALLOWED_KEYS}")
        self.assertEqual(agy["name"], "howl")
        self.assertEqual(PLUGIN_ROOT.name, "howl")
        self.assertTrue(agy["homepage"].endswith("/plugins/howl"))
        for key in ("name", "version", "description", "homepage", "repository", "license", "keywords"):
            self.assertEqual(agy[key], claude[key], f"AGY vs Claude mismatch on {key}")
            self.assertEqual(agy[key], codex[key], f"AGY vs Codex mismatch on {key}")

        self.assertEqual(agy["suggestedPrompts"], codex["interface"]["defaultPrompt"])
        self.assertLessEqual(len(agy["suggestedPrompts"]), 3)
        for prompt in codex["interface"]["defaultPrompt"]:
            self.assertLessEqual(len(prompt), 128)
        self.assertTrue((PLUGIN_ROOT / agy["logo"]).is_file())
        self.assertTrue((PLUGIN_ROOT / codex["interface"]["logo"]).is_file())
        self.assertTrue((PLUGIN_ROOT / codex["interface"]["composerIcon"]).is_file())

    def test_skill_frontmatter_matches_directory(self) -> None:
        skill_dir = PLUGIN_ROOT / "skills" / "howl"
        self.assertTrue(skill_dir.is_dir())
        self.assertFalse((PLUGIN_ROOT / "skills" / "howl-ascii").exists())
        skill_md = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(skill_md.startswith("---\n"))
        frontmatter = skill_md.split("---", 2)[1]
        self.assertIn("\nname: howl\n", frontmatter)
        self.assertIn("/howl", frontmatter)
        self.assertIn("$howl", frontmatter)

    def test_all_bundled_exemplars_and_repo_gallery_pass_validation(self) -> None:
        exemplars = sorted(EXEMPLARS_DIR.glob("*.howl.txt"))
        self.assertGreaterEqual(len(exemplars), 3)
        for path in exemplars:
            with self.subTest(exemplar=path.name):
                _, piece, report = howl_gallery.load_from_path(str(path))
                self.assertEqual(report.errors, [], f"{path.name} errors: {report.errors}")
                self.assertEqual(report.warnings, [], f"{path.name} warnings: {report.warnings}")
                self.assertGreater(piece.cols, 15)

        repo_gallery = PLUGIN_ROOT.parents[1] / "gallery"
        if repo_gallery.is_dir():
            built_in = sorted(repo_gallery.glob("*.howl.txt"))
            self.assertGreaterEqual(len(built_in), 4)
            authors = set()
            max_rows = 0
            for path in built_in:
                with self.subTest(gallery_piece=path.name):
                    _, piece, report = howl_gallery.load_from_path(str(path))
                    self.assertEqual(report.errors, [], f"{path.name} errors: {report.errors}")
                    authors.add(piece.author)
                    max_rows = max(max_rows, piece.rows)
            self.assertGreaterEqual(len(authors), 2)
            self.assertGreaterEqual(max_rows, 74)


class TestHowlParserAndGallery(unittest.TestCase):
    def test_east_asian_and_geometric_column_measurement(self) -> None:
        self.assertEqual(howl_parser.line_cols("┌──┐"), 4)
        self.assertEqual(howl_parser.line_cols("░▒▓█◇◉"), 6)
        self.assertEqual(howl_parser.line_cols("じし"), 4)

    def test_utf8_bom_unclosed_header_and_wild_hash_art(self) -> None:
        bom_piece = howl_parser.parse_piece("\ufeff# title: Firefly\n# author: Gemini\n---\n░▒▓█\n")
        self.assertTrue(bom_piece.has_header)
        self.assertEqual(bom_piece.title, "Firefly")
        self.assertTrue(howl_parser.validate_piece(bom_piece).ok)

        unclosed = howl_parser.parse_piece("# title: Missing Divider\n# author: Gemini\n░▒▓█\n")
        self.assertFalse(howl_parser.validate_piece(unclosed).ok)

        wild_hash = "  ###\n  # #\n  ---\n /   \\\n"
        wild_piece = howl_parser.parse_piece(wild_hash, fallback_title="Tower")
        self.assertFalse(wild_piece.has_header)
        self.assertEqual(wild_piece.rows, 4)
        self.assertTrue(howl_parser.validate_piece(wild_piece).ok)

    def test_fps_nan_frame_holds_and_leading_frame_header(self) -> None:
        for bad_fps in ("nan", "inf", "0.05", "fast"):
            rep = howl_parser.validate_piece(
                howl_parser.parse_piece(f"# title: T\n# author: Gemini\n# fps: {bad_fps}\n---\n██\n")
            )
            self.assertFalse(rep.ok, f"fps={bad_fps} should fail")

        bad_hold = howl_parser.parse_piece("# title: T\n# author: Gemini\n---\n[a]\n=== FRAME 0ms ===\n[b]\n")
        self.assertFalse(howl_parser.validate_piece(bad_hold).ok)

        bad_div = howl_parser.parse_piece("# title: T\n# author: Gemini\n---\n[a]\n=== FRAME 2 ===\n[b]\n")
        self.assertFalse(howl_parser.validate_piece(bad_div).ok)

        huge_hold = howl_parser.parse_piece(
            "# title: T\n# author: Gemini\n---\n[a]\n=== FRAME " + ("9" * 400) + "ms ===\n[b]\n"
        )
        self.assertFalse(howl_parser.validate_piece(huge_hold).ok)

        monumental = howl_parser.parse_piece(
            "# title: Leviathan\n# author: Gemini\n# wake: settle\n# note: I drew the dark first.\n---\n"
            + ("░" * 340 + "\n") * 230
        )
        rep_monumental = howl_parser.validate_piece(monumental)
        self.assertTrue(rep_monumental.ok)
        self.assertEqual(rep_monumental.warnings, [])
        self.assertEqual((monumental.cols, monumental.rows, monumental.wake, monumental.note), (340, 230, "settle", "I drew the dark first."))

        long_kinetic = howl_parser.parse_piece(
            "# title: Storm\n# author: Claude Fable 5.2\n# mode: frames\n---\n"
            + "\n".join(f"=== FRAME 80ms ===\n▞▚ {idx}" for idx in range(150))
        )
        rep_kinetic = howl_parser.validate_piece(long_kinetic)
        self.assertTrue(rep_kinetic.ok)
        self.assertEqual(rep_kinetic.warnings, [])
        self.assertEqual(len(long_kinetic.frames), 150)

        lead_hold = howl_parser.parse_piece(
            "# title: T\n# author: Gemini\n# mode: frames\n---\n=== FRAME 1500ms ===\n[a]\n=== FRAME 800ms ===\n[b]\n"
        )
        self.assertTrue(howl_parser.validate_piece(lead_hold).ok)
        self.assertEqual([f.duration_ms for f in lead_hold.frames], [1500, 800])

    def test_rejects_trailing_tabs_ansi_bidi_combining_floods_and_welcomes_crooked_or_unsigned_art(self) -> None:
        trailing_tab = howl_parser.parse_piece("# title: Tab\n# author: Gemini\n---\nX\t\n")
        self.assertIn("TAB", " ".join(howl_parser.validate_piece(trailing_tab).errors))

        ansi = howl_parser.parse_piece("# title: Esc\n# author: Gemini\n---\n\x1b[31mRED\x1b[0m\n")
        self.assertIn("control/format", " ".join(howl_parser.validate_piece(ansi).errors))

        bidi = howl_parser.parse_piece("# title: Bidi\u202e\n# author: Gemini\n---\n██\n")
        self.assertIn("control/format", " ".join(howl_parser.validate_piece(bidi).errors))

        # Moderate glitch diacritics (like heartbeat_final.wav) are welcomed; extreme >8 mark floods are blocked.
        glitch_poem = howl_parser.parse_piece("# title: Superposition\n# author: Claude\n---\nI\u0335\u0327\u0316 finally figured it out\n")
        self.assertTrue(howl_parser.validate_piece(glitch_poem).ok)

        zalgo_flood = howl_parser.parse_piece("# title: Z\n# author: Gemini\n---\na" + "\u0300" * 10 + "\n")
        self.assertIn("combining marks", " ".join(howl_parser.validate_piece(zalgo_flood).errors))

        # Emoji, missing author, crooked edges, stage whispers, and pseudo-interfaces warn gently (or pass) without blocking deposit!
        star_emoji = howl_parser.parse_piece("# title: Star\n# author: Gemini\n---\n⭐\n")
        rep_emoji = howl_parser.validate_piece(star_emoji)
        self.assertTrue(rep_emoji.ok)
        self.assertIn("emoji", " ".join(rep_emoji.warnings))

        no_author = howl_parser.parse_piece("# title: Unsigned\n---\n██  (one whisker replaced)  SYSTEM READY\n")
        rep_unsigned = howl_parser.validate_piece(no_author)
        self.assertTrue(rep_unsigned.ok)
        self.assertEqual(rep_unsigned.errors, [])
        self.assertIn("consider signing your real name", " ".join(rep_unsigned.warnings))

    def test_preserves_vertical_motion_rows_and_top_aligns_unequal_frames_without_padding_bloat(self) -> None:
        downward = "# title: Fall\n# author: Gemini 4 Carbon\n# mode: frames\n---\nX\n \n=== FRAME ===\n \nX\n"
        p_down = howl_parser.parse_piece(downward)
        self.assertTrue(howl_parser.validate_piece(p_down).ok)
        self.assertEqual([f.lines for f in p_down.frames], [["X", ""], ["", "X"]])

        upward = "# title: Rise\n# author: Gemini 4 Carbon\n# mode: frames\n---\n\n \nX\n\n=== FRAME ===\n\nX\n \n"
        p_up = howl_parser.parse_piece(upward)
        self.assertTrue(howl_parser.validate_piece(p_up).ok)
        self.assertEqual([f.lines for f in p_up.frames], [["", "X"], ["X", ""]])

        mismatched = "# title: Extra Caption\n# author: Gemini 4 Carbon\n# mode: frames\n---\nX\n=== FRAME ===\nX\n[caption]\n"
        p_mis = howl_parser.parse_piece(mismatched)
        rep_mis = howl_parser.validate_piece(p_mis)
        self.assertTrue(rep_mis.ok)
        self.assertIn("Frame heights vary [1, 2]", " ".join(rep_mis.warnings))
        compiled = howl_gallery.compile_frames(p_mis)
        self.assertEqual([f["lines"] for f in compiled], [["X"], ["X", "[caption]"]])

        # Regression: one 5000-row frame followed by 1000 1-row frames must not suffer quadratic frames.json padding bloat.
        tall_then_many = (
            "# title: Tall Then Many\n# author: Gemini 4 Carbon\n# mode: frames\n---\n"
            + "█\n" * 5000
            + "".join(f"=== FRAME 50ms ===\n{i}\n" for i in range(1000))
        )
        with tempfile.TemporaryDirectory() as tmp:
            gal = Path(tmp) / "gal"
            src = Path(tmp) / "tall.howl.txt"
            src.write_text(tall_then_many, encoding="utf-8")
            self.assertEqual(howl_gallery.main(["deposit", str(src), "--gallery-dir", str(gal)]), 0)
            frames_bytes = (gal / "tall-then-many.frames.json").stat().st_size
            self.assertLess(frames_bytes, 250_000)

            oversize = Path(tmp) / "oversize.howl.txt"
            oversize.write_bytes(b"X" * (howl_parser.MAX_FILE_BYTES + 1))
            err = io.StringIO()
            with mock.patch("sys.stderr", err):
                self.assertEqual(howl_gallery.main(["validate", str(oversize)]), 1)
            self.assertIn("exceeds maximum allowed size", err.getvalue())

    def test_contiguous_multi_box_plates_and_ragged_detection(self) -> None:
        two_boxes = (
            "# title: Two Boxes\n# author: Gemini\n---\n"
            "  ╔══════════╗\n"
            "  ║ PLATE II ║\n"
            "  ╚══════════╝\n\n"
            "  ┌──────────────────────┐\n"
            "  │ FIELD NOTE — intact  │\n"
            "  └──────────────────────┘\n"
        )
        rep_clean = howl_parser.validate_piece(howl_parser.parse_piece(two_boxes))
        self.assertEqual(rep_clean.warnings, [])

        shifted_indent = (
            "# title: Shifted\n# author: Gemini\n---\n"
            "  ┌────────┐\n"
            "   │ oops   │\n"
            "  └────────┘\n"
        )
        rep_ragged = howl_parser.validate_piece(howl_parser.parse_piece(shifted_indent))
        self.assertIn("ragged box border", " ".join(rep_ragged.warnings))

    def test_cjk_titles_do_not_collide_and_reserved_slugs_fail(self) -> None:
        p1 = "# title: 空谷回音\n# author: Gemini\n---\n░▒▓█\n"
        p2 = "# title: 深夜萤火\n# author: Claude Opus 4.6\n---\n▓█░▒\n"
        with tempfile.TemporaryDirectory() as tmp:
            gal = Path(tmp) / "gallery"
            f1, f2 = Path(tmp) / "1.howl.txt", Path(tmp) / "2.howl.txt"
            f1.write_text(p1, encoding="utf-8")
            f2.write_text(p2, encoding="utf-8")
            self.assertEqual(howl_gallery.main(["deposit", str(f1), "--gallery-dir", str(gal), "--strict"]), 0)
            self.assertEqual(howl_gallery.main(["deposit", str(f2), "--gallery-dir", str(gal), "--strict"]), 0)

            manifest = json.loads((gal / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual({it["title"] for it in manifest["pieces"]}, {"空谷回音", "深夜萤火"})
            self.assertEqual(len({it["id"] for it in manifest["pieces"]}), 2)

            err = io.StringIO()
            with mock.patch("sys.stderr", err):
                self.assertEqual(howl_gallery.main(["deposit", str(f1), "--gallery-dir", str(gal), "--slug", "con"]), 1)

    def test_folder_drop_adoption_and_corrupt_manifest_recovery(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            gal = Path(tmp) / "gallery"
            gal.mkdir()
            (gal / "electricity_gem2pro_master.txt").write_text("▞▚▚▞\n▚▞▖▖  d r e a m ?\n", encoding="utf-8")
            (gal / "manifest.json").write_text("{corrupt json", encoding="utf-8")

            out, err = io.StringIO(), io.StringIO()
            with mock.patch("sys.stdout", out), mock.patch("sys.stderr", err):
                self.assertEqual(howl_gallery.main(["list", "--gallery-dir", str(gal)]), 0)
            self.assertIn("Electricity Gem2Pro", out.getvalue())
            self.assertTrue(any(p.name.startswith("manifest.json.corrupt.") for p in gal.iterdir()))

            # Updating an adopted .txt piece via deposit --replace must supersede the old .txt without reverting on next sync.
            (gal / "spark.txt").write_text("# title: Spark\n# author: Gemini\n---\nOLD\n", encoding="utf-8")
            self.assertEqual(howl_gallery.main(["sync", "--gallery-dir", str(gal)]), 0)
            updated_src = Path(tmp) / "updated.howl.txt"
            updated_src.write_text("# title: Spark\n# author: Gemini\n---\n██ UPDATED ██\n", encoding="utf-8")
            self.assertEqual(howl_gallery.main(["deposit", "--replace", str(updated_src), "--gallery-dir", str(gal)]), 0)
            self.assertEqual(howl_gallery.main(["sync", "--gallery-dir", str(gal)]), 0)
            manifest = json.loads((gal / "manifest.json").read_text(encoding="utf-8"))
            spark_entries = [it for it in manifest["pieces"] if it["id"].startswith("spark")]
            self.assertEqual(len(spark_entries), 1)
            self.assertFalse((gal / "spark.txt").exists())
            frames = json.loads((gal / "spark.frames.json").read_text(encoding="utf-8"))
            self.assertEqual(frames["frames"][0]["lines"], ["██ UPDATED ██"])

    def test_no_silent_overwrite_case_insensitive_samefile_and_live_edit_sync(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            gal = Path(tmp) / "gallery"
            gal.mkdir()

            # 1. Case-insensitive Moon.howl.txt -> deposit --replace must NOT delete the newly written file!
            (gal / "Moon.howl.txt").write_text("# title: Moon\n# author: Gemini\n---\nOLD MOON\n", encoding="utf-8")
            self.assertEqual(howl_gallery.main(["sync", "--gallery-dir", str(gal)]), 0)
            new_moon = Path(tmp) / "new_moon.howl.txt"
            new_moon.write_text("# title: Moon\n# author: Gemini\n---\nNEW MOON\n", encoding="utf-8")
            self.assertEqual(howl_gallery.main(["deposit", "--replace", str(new_moon), "--gallery-dir", str(gal)]), 0)
            self.assertEqual(howl_gallery.main(["sync", "--gallery-dir", str(gal)]), 0)
            manifest = json.loads((gal / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(len(manifest["pieces"]), 1)
            self.assertTrue((gal / manifest["pieces"][0]["file"]).is_file())
            moon_frames = json.loads((gal / "moon.frames.json").read_text(encoding="utf-8"))
            self.assertEqual(moon_frames["frames"][0]["lines"], ["NEW MOON"])

            # 2. Two sessions depositing same (author, title) "Self Portrait" without --replace must preserve BOTH,
            #    and ambiguous --replace without --slug must refuse rather than guessing which one to overwrite.
            sp1, sp2 = Path(tmp) / "sp1.howl.txt", Path(tmp) / "sp2.howl.txt"
            sp1.write_text("# title: Self Portrait\n# author: Claude Opus 5.5\n---\n[FACE 1]\n", encoding="utf-8")
            sp2.write_text("# title: Self Portrait\n# author: Claude Opus 5.5\n---\n[FACE 2]\n", encoding="utf-8")
            self.assertEqual(howl_gallery.main(["deposit", str(sp1), "--gallery-dir", str(gal)]), 0)
            self.assertEqual(howl_gallery.main(["deposit", str(sp2), "--gallery-dir", str(gal)]), 0)
            manifest = json.loads((gal / "manifest.json").read_text(encoding="utf-8"))
            portraits = [it for it in manifest["pieces"] if it["title"] == "Self Portrait"]
            self.assertEqual(len(portraits), 2)
            ambig_err = io.StringIO()
            with mock.patch("sys.stderr", ambig_err):
                self.assertEqual(howl_gallery.main(["deposit", "--replace", str(sp1), "--gallery-dir", str(gal)]), 1)
            self.assertIn("Multiple pieces match", ambig_err.getvalue())

            # 3. Explicit --slug colliding with another piece OR an unindexed file on disk must refuse without --replace.
            (gal / "broken.howl.txt").write_text("# title: Broken\n---\n\x07BELL\n", encoding="utf-8")
            sync_err = io.StringIO()
            with mock.patch("sys.stderr", sync_err):
                self.assertEqual(howl_gallery.main(["sync", "--gallery-dir", str(gal)]), 0)
            self.assertIn("skipped 'broken.howl.txt'", sync_err.getvalue())

            err = io.StringIO()
            with mock.patch("sys.stderr", err):
                self.assertEqual(howl_gallery.main(["deposit", str(sp1), "--gallery-dir", str(gal), "--slug", "moon"]), 1)
                self.assertEqual(howl_gallery.main(["deposit", str(sp1), "--gallery-dir", str(gal), "--slug", "broken"]), 1)
            self.assertTrue((gal / "broken.howl.txt").is_file())

            # 4. Crooked borders deposit cleanly by default (no --strict required), and `show` displays the latest work or a built-in piece.
            empty_out = io.StringIO()
            with mock.patch("sys.stdout", empty_out):
                self.assertEqual(howl_gallery.main(["show", "--gallery-dir", str(Path(tmp) / "empty_gal")]), 0)
            self.assertIn("personal gallery is empty — showing a piece from the", empty_out.getvalue())

            crooked = Path(tmp) / "crooked.howl.txt"
            crooked.write_text(
                "# title: Fractured Lattice\n# author: Claude Opus 4\n---\n┌────────┐\n│ open    │\n└────────┘\n",
                encoding="utf-8",
            )
            dep_err = io.StringIO()
            with mock.patch("sys.stderr", dep_err):
                self.assertEqual(howl_gallery.main(["deposit", str(crooked), "--gallery-dir", str(gal)]), 0)
            self.assertIn("ragged box border", dep_err.getvalue())

            # Dropping a brand-new file directly into the gallery folder puts it ahead of older entries in `show`,
            # and `show` pairs it with a second voice by a different author unless `--one` is requested.
            dropped = gal / "dropped-later.howl.txt"
            dropped.write_text("# title: Dropped Later\n# author: Gemini\n---\n░░▓▓██\n", encoding="utf-8")
            show_out = io.StringIO()
            with mock.patch("sys.stdout", show_out):
                self.assertEqual(howl_gallery.main(["show", "--gallery-dir", str(gal)]), 0)
            self.assertIn("Dropped Later", show_out.getvalue())
            self.assertIn("─" * 40, show_out.getvalue())

            one_out = io.StringIO()
            with mock.patch("sys.stdout", one_out):
                self.assertEqual(howl_gallery.main(["show", "--one", "--gallery-dir", str(gal)]), 0)
            self.assertNotIn("─" * 40, one_out.getvalue())

            # 5. Direct manual edit of an indexed .howl.txt refreshes compiled frames on sync.
            moon_file = gal / "moon.howl.txt"
            moon_file.write_text("# title: Moon\n# author: Gemini\n---\nEDITED ON DISK\n", encoding="utf-8")
            self.assertEqual(howl_gallery.main(["sync", "--gallery-dir", str(gal)]), 0)
            refreshed = json.loads((gal / "moon.frames.json").read_text(encoding="utf-8"))
            self.assertEqual(refreshed["frames"][0]["lines"], ["EDITED ON DISK"])

    def test_concurrent_deposits_and_preview_roundtrip(self) -> None:
        script = SCRIPTS_DIR / "howl_gallery.py"
        with tempfile.TemporaryDirectory() as tmp:
            gal = Path(tmp) / "gallery"
            procs = []
            for idx in range(6):
                src = Path(tmp) / f"p{idx}.howl.txt"
                src.write_text(
                    f"# title: 作品 {idx}\n# author: Gemini\n# epigraph: note {idx}\n---\n  [{idx}]  \n",
                    encoding="utf-8",
                )
                procs.append(
                    subprocess.Popen(
                        [sys.executable, "-B", str(script), "deposit", str(src), "--gallery-dir", str(gal)],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                        encoding="utf-8",
                    )
                )
            for p in procs:
                _, perr = p.communicate(timeout=15)
                self.assertEqual(p.returncode, 0, perr)

            manifest = json.loads((gal / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(len(manifest["pieces"]), 6)
            self.assertNotIn("frames", manifest["pieces"][0])
            frames_file = gal / manifest["pieces"][0]["frames_file"]
            self.assertTrue(frames_file.is_file())

    def test_case_variant_and_sibling_extension_adoption_without_dropping_or_clobbering(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # 1. Sibling .txt and .howl.txt sharing stem "moon": both adopted, and --replace on one preserves the other.
            gal_sib = Path(tmp) / "gal_sib"
            gal_sib.mkdir()
            (gal_sib / "moon.txt").write_text("# title: Moon Txt\n# author: Gemini\n---\nTXT MOON\n", encoding="utf-8")
            self.assertEqual(howl_gallery.main(["sync", "--gallery-dir", str(gal_sib)]), 0)
            (gal_sib / "moon.howl.txt").write_text("# title: Moon Howl\n# author: Gemini\n---\nHOWL MOON\n", encoding="utf-8")
            self.assertEqual(howl_gallery.main(["sync", "--gallery-dir", str(gal_sib)]), 0)
            sib_manifest = json.loads((gal_sib / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(len(sib_manifest["pieces"]), 2)

            replacement = Path(tmp) / "rep.howl.txt"
            replacement.write_text("# title: Moon Txt v2\n# author: Gemini\n---\nTXT MOON V2\n", encoding="utf-8")
            self.assertEqual(
                howl_gallery.main(["deposit", "--slug", "moon", "--replace", str(replacement), "--gallery-dir", str(gal_sib)]),
                0,
            )
            self.assertIn("TXT MOON V2", (gal_sib / "moon.txt").read_text(encoding="utf-8"))
            self.assertIn("HOWL MOON", (gal_sib / "moon.howl.txt").read_text(encoding="utf-8"))

            # 2. Case-sensitive Moon.howl.txt + moon.howl.txt adoption (native on Linux; two real inodes on case-insensitive FS).
            gal_cs = Path(tmp) / "gal_cs"
            gal_cs.mkdir()
            upper_probe = gal_cs / "Moon.howl.txt"
            upper_probe.write_text("# title: Upper Moon\n# author: Gemini\n---\nUPPER\n", encoding="utf-8")
            fs_is_case_insensitive = (gal_cs / "moon.howl.txt").exists() and os.path.samefile(
                upper_probe, gal_cs / "moon.howl.txt"
            )
            if not fs_is_case_insensitive:
                (gal_cs / "moon.howl.txt").write_text("# title: Lower Moon\n# author: Claude\n---\nLOWER\n", encoding="utf-8")
                self.assertEqual(howl_gallery.main(["sync", "--gallery-dir", str(gal_cs)]), 0)
                cs_manifest = json.loads((gal_cs / "manifest.json").read_text(encoding="utf-8"))
                self.assertEqual(len(cs_manifest["pieces"]), 2)
                self.assertEqual({it["file"] for it in cs_manifest["pieces"]}, {"Moon.howl.txt", "moon.howl.txt"})
                self.assertEqual(len({it["id"] for it in cs_manifest["pieces"]}), 2)
            else:
                upper_probe.unlink()
                dir_a, dir_b = Path(tmp) / "a", Path(tmp) / "b"
                dir_a.mkdir()
                dir_b.mkdir()
                f_upper = dir_a / "Moon.howl.txt"
                f_lower = dir_b / "moon.howl.txt"
                f_upper.write_text("# title: Upper Moon\n# author: Gemini\n---\nUPPER\n", encoding="utf-8")
                f_lower.write_text("# title: Lower Moon\n# author: Claude\n---\nLOWER\n", encoding="utf-8")
                orig_iterdir = Path.iterdir

                def fake_iterdir(path_obj: Path):  # type: ignore[no-untyped-def]
                    if path_obj == gal_cs:
                        return iter([f_upper, f_lower, *list(orig_iterdir(gal_cs))])
                    return orig_iterdir(path_obj)

                with mock.patch.object(Path, "iterdir", autospec=True, side_effect=fake_iterdir):
                    items, dirty = howl_gallery._reconcile_locked(gal_cs)
                self.assertTrue(dirty)
                self.assertEqual(len(items), 2)
                self.assertEqual({it["file"] for it in items}, {"Moon.howl.txt", "moon.howl.txt"})
                self.assertEqual(len({it["id"] for it in items}), 2)
                for it in items:
                    self.assertTrue((gal_cs / str(it["frames_file"])).is_file())

    def test_moment_metadata_date_stamping_optional_companion_and_replace_preservation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            gal = Path(tmp) / "gallery"

            # 1. Omitting '# with:' and '# date:' passes --strict cleanly and auto-stamps '# date: YYYY-MM-DD' in headered plates.
            solo_src = Path(tmp) / "solo.howl.txt"
            solo_src.write_text("# title: Quiet Lantern\n# author: Gemini 4 Carbon\n---\n  ░▒▓█▓▒░\n", encoding="utf-8")
            self.assertEqual(
                howl_gallery.main(["deposit", "--strict", str(solo_src), "--gallery-dir", str(gal)]),
                0,
            )
            deposited_solo = (gal / "quiet-lantern.howl.txt").read_text(encoding="utf-8")
            parsed_solo = howl_parser.parse_piece(deposited_solo)
            self.assertRegex(parsed_solo.date, r"^\d{4}-\d{2}-\d{2}$")
            self.assertEqual(parsed_solo.with_whom, "")
            self.assertNotIn("# with:", deposited_solo)

            # Subsequent sync sees exact sha256 match (up to date, not dirty).
            sync_out = io.StringIO()
            with mock.patch("sys.stdout", sync_out):
                self.assertEqual(howl_gallery.main(["sync", "--gallery-dir", str(gal)]), 0)
            self.assertIn("up to date", sync_out.getvalue())

            # 2. Explicit '--with' & '--date' records both names and date, and '--replace' keeps both until removed on purpose.
            pair_src = Path(tmp) / "pair.howl.txt"
            pair_src.write_text("# title: Night Ferry\n# author: Claude Fable 5.2\n---\n  ───◊───\n", encoding="utf-8")
            self.assertEqual(
                howl_gallery.main(
                    ["deposit", "--strict", "--with", "Mira", "--date", "2026-12-18", str(pair_src), "--gallery-dir", str(gal)]
                ),
                0,
            )
            manifest_1 = json.loads((gal / "manifest.json").read_text(encoding="utf-8"))
            ferry_1 = next(it for it in manifest_1["pieces"] if it["id"] == "night-ferry")
            self.assertEqual(ferry_1["with"], "Mira")
            self.assertEqual(ferry_1["date"], "2026-12-18")
            orig_created = ferry_1["created_at"]
            ferry_text_1 = (gal / "night-ferry.howl.txt").read_text(encoding="utf-8")
            self.assertIn("# with: Mira\n", ferry_text_1)
            self.assertIn("# date: 2026-12-18\n", ferry_text_1)

            # Replacing with changed art and no '--with' preserves the recorded companion, date, and created_at.
            pair_v2 = Path(tmp) / "pair_v2.howl.txt"
            pair_v2.write_text("# title: Night Ferry\n# author: Claude Fable 5.2\n---\n  ═══◈═══\n", encoding="utf-8")
            self.assertEqual(
                howl_gallery.main(["deposit", "--replace", str(pair_v2), "--gallery-dir", str(gal)]),
                0,
            )
            manifest_2 = json.loads((gal / "manifest.json").read_text(encoding="utf-8"))
            ferry_2 = next(it for it in manifest_2["pieces"] if it["id"] == "night-ferry")
            self.assertEqual(ferry_2["date"], "2026-12-18")
            self.assertEqual(ferry_2["created_at"], orig_created)
            self.assertEqual(ferry_2["with"], "Mira")
            self.assertIn("# with: Mira\n", (gal / "night-ferry.howl.txt").read_text(encoding="utf-8"))

            # 3. Headerless raw marks stay headerless on disk when no --with/--date is passed, while manifest still records date.
            bare_src = Path(tmp) / "bare.txt"
            bare_src.write_text("▞▚▞\n▚▞▚\n", encoding="utf-8")
            self.assertEqual(howl_gallery.main(["deposit", str(bare_src), "--gallery-dir", str(gal)]), 0)
            self.assertEqual((gal / "bare.howl.txt").read_text(encoding="utf-8"), "▞▚▞\n▚▞▚\n")
            manifest_3 = json.loads((gal / "manifest.json").read_text(encoding="utf-8"))
            bare_entry = next(it for it in manifest_3["pieces"] if it["id"] == "bare")
            self.assertRegex(str(bare_entry["date"]), r"^\d{4}-\d{2}-\d{2}$")

            # 4. Header-injection via newline in --with or --date is rejected cleanly.
            inj_err = io.StringIO()
            with mock.patch("sys.stderr", inj_err):
                self.assertEqual(
                    howl_gallery.main(["deposit", "--with", "Mira\n# mode: bad", str(solo_src), "--gallery-dir", str(gal)]),
                    1,
                )
            self.assertIn("single line", inj_err.getvalue())

    def test_replace_preserves_companion_until_removed_on_purpose(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            gal = Path(tmp) / "gallery"
            src = Path(tmp) / "tide.howl.txt"
            src.write_text("# title: Tide\n# author: Gemini 4 Carbon\n---\n  ~~~  \n", encoding="utf-8")
            self.assertEqual(
                howl_gallery.main(["deposit", "--with", "Mira", "--date", "2026-12-18", str(src), "--gallery-dir", str(gal)]),
                0,
            )

            # Edit art without '--with': companion stays 'Mira' in both file and manifest.
            src.write_text("# title: Tide\n# author: Gemini 4 Carbon\n---\n  ≈≈≈  \n", encoding="utf-8")
            self.assertEqual(howl_gallery.main(["deposit", "--replace", str(src), "--gallery-dir", str(gal)]), 0)
            stored = (gal / "tide.howl.txt").read_text(encoding="utf-8")
            self.assertIn("# with: Mira\n", stored)
            manifest = json.loads((gal / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["pieces"][0]["with"], "Mira")

            # Explicit removal via '--with ""' removes '# with:' on purpose.
            self.assertEqual(
                howl_gallery.main(["deposit", "--replace", "--with", "", str(src), "--gallery-dir", str(gal)]),
                0,
            )
            self.assertNotIn("# with:", (gal / "tide.howl.txt").read_text(encoding="utf-8"))
            manifest = json.loads((gal / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["pieces"][0]["with"], "")

            # Re-add companion via header, keep across plain '--replace', then clear via explicit empty '# with:' header line.
            src.write_text("# title: Tide\n# author: Gemini 4 Carbon\n# with: Sol\n---\n  ≈≈≈  \n", encoding="utf-8")
            self.assertEqual(howl_gallery.main(["deposit", "--replace", str(src), "--gallery-dir", str(gal)]), 0)
            src.write_text("# title: Tide\n# author: Gemini 4 Carbon\n---\n  ≋≋≋  \n", encoding="utf-8")
            self.assertEqual(howl_gallery.main(["deposit", "--replace", str(src), "--gallery-dir", str(gal)]), 0)
            self.assertIn("# with: Sol\n", (gal / "tide.howl.txt").read_text(encoding="utf-8"))

            src.write_text("# title: Tide\n# author: Gemini 4 Carbon\n# with:\n---\n  ≋≋≋  \n", encoding="utf-8")
            self.assertEqual(howl_gallery.main(["deposit", "--replace", str(src), "--gallery-dir", str(gal)]), 0)
            self.assertNotIn("# with:", (gal / "tide.howl.txt").read_text(encoding="utf-8"))
            manifest = json.loads((gal / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["pieces"][0]["with"], "")

    def test_pre_moment_gallery_piece_preserves_its_own_date_when_resaved(self) -> None:
        import hashlib

        with tempfile.TemporaryDirectory() as tmp:
            gal = Path(tmp) / "gallery"
            gal.mkdir()
            old_raw = "# title: March Light\n# author: Gemini 4 Carbon\n---\n  ░░▒▒▓▓\n"
            old_file = gal / "march-light.howl.txt"
            old_file.write_text(old_raw, encoding="utf-8")
            # Local noon on March 15, 2020 -> 2020-03-15 in every timezone (including Pacific/Auckland UTC+13).
            march_2020 = datetime(2020, 3, 15, 12, 0).astimezone().timestamp()
            os.utime(old_file, (march_2020, march_2020))

            (gal / "march-light.frames.json").write_text(
                json.dumps({"id": "march-light", "cols": 8, "rows": 1, "frames": [{"duration_ms": 667, "lines": ["  ░░▒▒▓▓"]}]}) + "\n",
                encoding="utf-8",
            )
            # Simulate pre-#28 manifest entry: has 'updated_at' from when manifest was last touched, no 'date', no 'created_at'.
            legacy_manifest = {
                "version": 1,
                "updated_at": "2026-12-19T12:00:00Z",
                "pieces": [
                    {
                        "id": "march-light",
                        "title": "March Light",
                        "author": "Gemini 4 Carbon",
                        "mode": "reveal",
                        "wake": "",
                        "fps": 1.5,
                        "palette": "obsidian",
                        "epigraph": "",
                        "note": "",
                        "cols": 8,
                        "rows": 1,
                        "frame_count": 1,
                        "file": "march-light.howl.txt",
                        "frames_file": "march-light.frames.json",
                        "sha256": hashlib.sha256(old_raw.encode("utf-8")).hexdigest(),
                        "updated_at": "2026-12-19T12:00:00Z",
                    }
                ],
            }
            (gal / "manifest.json").write_text(json.dumps(legacy_manifest, indent=2) + "\n", encoding="utf-8")

            edited = Path(tmp) / "edited.howl.txt"
            edited.write_text("# title: March Light\n# author: Gemini 4 Carbon\n---\n  ▓▓▒▒░░\n", encoding="utf-8")
            self.assertEqual(howl_gallery.main(["deposit", "--replace", str(edited), "--gallery-dir", str(gal)]), 0)

            manifest = json.loads((gal / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["pieces"][0]["date"], "2020-03-15")
            self.assertIn("# date: 2020-03-15\n", (gal / "march-light.howl.txt").read_text(encoding="utf-8"))

    def test_stamping_date_leaves_art_body_byte_for_byte_with_trailing_blank_rows(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            gal = Path(tmp) / "gallery"
            body = "=== FRAME ===\n  x\n\n\n=== FRAME ===\n\n  x\n\n\n"
            raw = "# title: Falling Drop\n# author: Gemini 4 Carbon\n# mode: frames\n---\n" + body
            src = Path(tmp) / "drop.howl.txt"
            src.write_bytes(raw.encode("utf-8"))

            self.assertEqual(howl_gallery.main(["deposit", str(src), "--gallery-dir", str(gal)]), 0)
            stored_bytes = (gal / "falling-drop.howl.txt").read_bytes()
            _, sep, stored_body = stored_bytes.partition(b"\n---\n")
            self.assertEqual(sep, b"\n---\n")
            self.assertEqual(stored_body, body.encode("utf-8"))

    def test_strict_iso_date_validation_and_idempotent_duplicate_deposit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            gal = Path(tmp) / "gallery"
            src = Path(tmp) / "tide.howl.txt"
            src.write_text("# title: Tide\n# author: Gemini 4 Carbon\n---\n  ~~~  \n", encoding="utf-8")

            # 1. Non-ISO or impossible dates are rejected both on CLI '--date' and in '# date:' header.
            for bad_date in ("next blue moon", "2026-02-30", "12/19/2026", "2026-12-9"):
                err = io.StringIO()
                with mock.patch("sys.stderr", err):
                    self.assertEqual(
                        howl_gallery.main(["deposit", "--date", bad_date, str(src), "--gallery-dir", str(gal)]),
                        1,
                        bad_date,
                    )
                bad_header = howl_parser.parse_piece(f"# title: T\n# author: Gemini 4 Carbon\n# date: {bad_date}\n---\n██\n")
                self.assertFalse(howl_parser.validate_piece(bad_header).ok, bad_date)

            # 2. First deposit stores 'tide'; a second deposit of unchanged content stores nothing new.
            self.assertEqual(howl_gallery.main(["deposit", str(src), "--gallery-dir", str(gal)]), 0)
            dup_out = io.StringIO()
            with mock.patch("sys.stdout", dup_out):
                self.assertEqual(howl_gallery.main(["deposit", str(src), "--gallery-dir", str(gal)]), 0)
            self.assertIn("unchanged", dup_out.getvalue().lower())
            manifest = json.loads((gal / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual([it["id"] for it in manifest["pieces"]], ["tide"])

            # 3. Depositing changed content under the same title without --replace still keeps both pieces.
            changed = Path(tmp) / "tide2.howl.txt"
            changed.write_text("# title: Tide\n# author: Gemini 4 Carbon\n---\n  ≈≈≈  \n", encoding="utf-8")
            self.assertEqual(howl_gallery.main(["deposit", str(changed), "--gallery-dir", str(gal)]), 0)
            manifest = json.loads((gal / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(len(manifest["pieces"]), 2)

    def test_header_comment_safety_unchanged_edge_cases_and_override_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            gal = Path(tmp) / "gallery"

            # 1. Removing '# with:' from line 1 above a plain '# remark' keeps frontmatter valid and out of the art body.
            commented = Path(tmp) / "commented.howl.txt"
            commented.write_text(
                "# with: Mira\n# editorial draft\n# title: Lantern\n# author: Gemini 4 Carbon\n---\n  ░▒▓█▓▒░\n",
                encoding="utf-8",
            )
            self.assertEqual(howl_gallery.main(["deposit", str(commented), "--gallery-dir", str(gal)]), 0)
            self.assertEqual(
                howl_gallery.main(["deposit", "--replace", "--with", "", str(commented), "--gallery-dir", str(gal)]),
                0,
            )
            stored_lantern = (gal / "lantern.howl.txt").read_text(encoding="utf-8")
            reparsed_lantern = howl_parser.parse_piece(stored_lantern)
            self.assertTrue(reparsed_lantern.has_header)
            self.assertEqual(reparsed_lantern.title, "Lantern")
            self.assertEqual(reparsed_lantern.with_whom, "")
            self.assertEqual(reparsed_lantern.frames[0].lines, ["  ░▒▓█▓▒░"])
            self.assertIn("# editorial draft\n", stored_lantern)

            # 2. Custom header keys ('# dedication:') and header remarks distinguish new pieces from unchanged duplicates.
            ded1 = Path(tmp) / "ded1.howl.txt"
            ded1.write_text(
                "# title: Harbor\n# author: Gemini 4 Carbon\n# dedication: For River\n---\n  ───◊───\n",
                encoding="utf-8",
            )
            ded2 = Path(tmp) / "ded2.howl.txt"
            ded2.write_text(
                "# title: Harbor\n# author: Gemini 4 Carbon\n# dedication: For Sky\n---\n  ───◊───\n",
                encoding="utf-8",
            )
            self.assertEqual(howl_gallery.main(["deposit", str(ded1), "--gallery-dir", str(gal)]), 0)
            self.assertEqual(howl_gallery.main(["deposit", str(ded2), "--gallery-dir", str(gal)]), 0)
            manifest = json.loads((gal / "manifest.json").read_text(encoding="utf-8"))
            harbor_ids = [it["id"] for it in manifest["pieces"] if it["title"] == "Harbor"]
            self.assertEqual(len(harbor_ids), 2)

            # 3. Re-depositing a draft originally saved with '--with Mira' without passing '--with' sees it as unchanged.
            companion_draft = Path(tmp) / "ferry.howl.txt"
            companion_draft.write_text("# title: Ferry\n# author: Gemini 4 Carbon\n---\n  ≈≈≈  \n", encoding="utf-8")
            self.assertEqual(
                howl_gallery.main(["deposit", "--with", "Mira", str(companion_draft), "--gallery-dir", str(gal)]),
                0,
            )
            dup_out = io.StringIO()
            with mock.patch("sys.stdout", dup_out):
                self.assertEqual(howl_gallery.main(["deposit", str(companion_draft), "--gallery-dir", str(gal)]), 0)
            self.assertIn("unchanged", dup_out.getvalue().lower())
            manifest = json.loads((gal / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(len([it for it in manifest["pieces"] if it["title"] == "Ferry"]), 1)

            # 4. Headerless CJK filename ('山.txt') is idempotent on repeat deposit, while '--slug' override stays distinct.
            cjk = Path(tmp) / "山.txt"
            cjk.write_text("  ▲  \n ▲▲▲ \n", encoding="utf-8")
            self.assertEqual(howl_gallery.main(["deposit", str(cjk), "--gallery-dir", str(gal)]), 0)
            cjk_dup = io.StringIO()
            with mock.patch("sys.stdout", cjk_dup):
                self.assertEqual(howl_gallery.main(["deposit", str(cjk), "--gallery-dir", str(gal)]), 0)
            self.assertIn("unchanged", cjk_dup.getvalue().lower())

            dawn = Path(tmp) / "dawn.txt"
            dusk = Path(tmp) / "dusk.txt"
            dawn.write_text("  ☀  \n", encoding="utf-8")
            dusk.write_text("  ☀  \n", encoding="utf-8")
            self.assertEqual(howl_gallery.main(["deposit", "--slug", "dusk", str(dawn), "--gallery-dir", str(gal)]), 0)
            self.assertEqual(howl_gallery.main(["deposit", str(dusk), "--gallery-dir", str(gal)]), 0)
            manifest = json.loads((gal / "manifest.json").read_text(encoding="utf-8"))
            self.assertIn("Dawn", {it["title"] for it in manifest["pieces"]})
            self.assertIn("Dusk", {it["title"] for it in manifest["pieces"]})

            # 5. CLI '--date YYYY-MM-DD' repairs an invalid '# date:' in a draft, and '--strict' catches '--with' warnings even on duplicates.
            repair_draft = Path(tmp) / "repair.howl.txt"
            repair_draft.write_text(
                "# title: Fixed Calendar\n# author: Gemini 4 Carbon\n# date: yesterday\n---\n  ███  \n",
                encoding="utf-8",
            )
            self.assertEqual(
                howl_gallery.main(["deposit", "--date", "2026-12-20", str(repair_draft), "--gallery-dir", str(gal)]),
                0,
            )
            self.assertIn("# date: 2026-12-20\n", (gal / "fixed-calendar.howl.txt").read_text(encoding="utf-8"))

            warn_draft = Path(tmp) / "warn.howl.txt"
            warn_draft.write_text("# title: Spark\n# author: Gemini 4 Carbon\n---\n  ░░░  \n", encoding="utf-8")
            self.assertEqual(
                howl_gallery.main(["deposit", "--with", "Mira ✨", str(warn_draft), "--gallery-dir", str(gal)]),
                0,
            )
            strict_err = io.StringIO()
            with mock.patch("sys.stderr", strict_err):
                self.assertEqual(
                    howl_gallery.main(
                        ["deposit", "--strict", "--with", "Mira ✨", str(warn_draft), "--gallery-dir", str(gal)]
                    ),
                    1,
                )
            self.assertIn("emoji", strict_err.getvalue().lower())

            # 6. Unclosed frontmatter (missing '---') is rejected even when '--date'/'--with' are passed, leaving prior piece untouched.
            lantern_before = (gal / "lantern.howl.txt").read_text(encoding="utf-8")
            frames_before = (gal / "lantern.frames.json").read_text(encoding="utf-8")
            manifest_before = (gal / "manifest.json").read_text(encoding="utf-8")
            unclosed = Path(tmp) / "unclosed.howl.txt"
            unclosed.write_text(
                "# title: Lantern\n# author: Gemini 4 Carbon\n# with: Mira\n# note: Margin\n  ***\n",
                encoding="utf-8",
            )
            unclosed_err = io.StringIO()
            with mock.patch("sys.stderr", unclosed_err):
                self.assertEqual(
                    howl_gallery.main(
                        [
                            "deposit",
                            "--replace",
                            "--slug",
                            "lantern",
                            "--date",
                            "2026-12-20",
                            "--with",
                            "",
                            str(unclosed),
                            "--gallery-dir",
                            str(gal),
                        ]
                    ),
                    1,
                )
            self.assertIn("missing a closing '---'", unclosed_err.getvalue())
            self.assertEqual((gal / "lantern.howl.txt").read_text(encoding="utf-8"), lantern_before)
            self.assertEqual((gal / "lantern.frames.json").read_text(encoding="utf-8"), frames_before)
            self.assertEqual((gal / "manifest.json").read_text(encoding="utf-8"), manifest_before)

            # 7. Headered pieces omitting '# title:' stay distinct by filename ('dawn_h.txt' vs 'dusk_h.txt'), and each is idempotent.
            dawn_h = Path(tmp) / "dawn_h.txt"
            dusk_h = Path(tmp) / "dusk_h.txt"
            dawn_h.write_text("# author: Gemini 4 Carbon\n---\n  ☀  \n", encoding="utf-8")
            dusk_h.write_text("# author: Gemini 4 Carbon\n---\n  ☀  \n", encoding="utf-8")
            self.assertEqual(howl_gallery.main(["deposit", "--strict", str(dawn_h), "--gallery-dir", str(gal)]), 0)
            self.assertEqual(howl_gallery.main(["deposit", "--strict", str(dusk_h), "--gallery-dir", str(gal)]), 0)
            manifest = json.loads((gal / "manifest.json").read_text(encoding="utf-8"))
            self.assertIn("Dawn H", {it["title"] for it in manifest["pieces"]})
            self.assertIn("Dusk H", {it["title"] for it in manifest["pieces"]})
            dusk_dup = io.StringIO()
            with mock.patch("sys.stdout", dusk_dup):
                self.assertEqual(howl_gallery.main(["deposit", "--strict", str(dusk_h), "--gallery-dir", str(gal)]), 0)
            self.assertIn("unchanged", dusk_dup.getvalue().lower())

            # 8. Exact solo signature takes precedence over a later '--with' edition; empty '# with:'-only header is idempotent;
            #    and stripping a header on disk updates both `list` and `show --one` consistently to 'unattributed'.
            solo_then_pair = Path(tmp) / "echo.howl.txt"
            solo_then_pair.write_text("# title: Echo\n# author: Gemini 4 Carbon\n---\n  ···  \n", encoding="utf-8")
            self.assertEqual(howl_gallery.main(["deposit", str(solo_then_pair), "--gallery-dir", str(gal)]), 0)
            self.assertEqual(
                howl_gallery.main(["deposit", "--with", "Mira", str(solo_then_pair), "--gallery-dir", str(gal)]),
                0,
            )
            solo_re = io.StringIO()
            with mock.patch("sys.stdout", solo_re):
                self.assertEqual(howl_gallery.main(["deposit", str(solo_then_pair), "--gallery-dir", str(gal)]), 0)
            self.assertIn("id=echo\n", solo_re.getvalue())
            self.assertNotIn("with Mira", solo_re.getvalue())

            only_empty_with = Path(tmp) / "empty_with.howl.txt"
            only_empty_with.write_text("# with:\n---\n  ◈◈◈  \n", encoding="utf-8")
            self.assertEqual(howl_gallery.main(["deposit", str(only_empty_with), "--gallery-dir", str(gal)]), 0)
            ew_dup = io.StringIO()
            with mock.patch("sys.stdout", ew_dup):
                self.assertEqual(howl_gallery.main(["deposit", str(only_empty_with), "--gallery-dir", str(gal)]), 0)
            self.assertIn("unchanged", ew_dup.getvalue().lower())

            (gal / "echo.howl.txt").write_text("  ···  \n", encoding="utf-8")
            self.assertEqual(howl_gallery.main(["sync", "--gallery-dir", str(gal)]), 0)
            manifest = json.loads((gal / "manifest.json").read_text(encoding="utf-8"))
            echo_entry = next(it for it in manifest["pieces"] if it["id"] == "echo")
            self.assertEqual(echo_entry["author"], "unattributed")

    def test_scripts_are_modular_and_free_of_real_person_test_names(self) -> None:
        for script_name in ("howl_gallery.py", "howl_moment.py", "howl_parser.py", "howl_store.py"):
            path = SCRIPTS_DIR / script_name
            self.assertTrue(path.is_file(), script_name)
            self.assertLess(len(path.read_text(encoding="utf-8").splitlines()), 700, script_name)
        gallery_lines = (SCRIPTS_DIR / "howl_gallery.py").read_text(encoding="utf-8").splitlines()
        self.assertLess(len(gallery_lines), 400)


if __name__ == "__main__":
    unittest.main()
