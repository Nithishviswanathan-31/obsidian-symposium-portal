"""Run only this fresh foundation's standard-library checks; never modify files."""

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.discover(
        str(ROOT / "tests"), pattern="test_foundation.py"
    )
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
