"""Tests of the shared readers, platform layer, and macOS build. Run from the repository root: python3 -B -m unittest"""
from pathlib import Path
import sys

# What the tests import by its bare name: the shared readers and the macOS build script.
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src" / "howlbox"), str(ROOT / "scripts" / "macos")]
