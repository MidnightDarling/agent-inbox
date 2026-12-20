"""Tests of the shared readers and of the Qt panel. Run from the repository root: python -B -m unittest"""
from pathlib import Path
import sys

# The shared readers live in src/howlbox; the Qt panel and the build scripts are in the root.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src" / "howlbox"))
