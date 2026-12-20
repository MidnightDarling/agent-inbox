"""Tests of the shared readers and of the Qt panel. Run from the repository root: python -B -m unittest"""
from pathlib import Path
import sys

# What the tests import by its bare name: the shared readers, the Qt panel's own modules, and the macOS build script.
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src" / "howlbox"), str(ROOT / "legacy"), str(ROOT / "scripts" / "macos")]
