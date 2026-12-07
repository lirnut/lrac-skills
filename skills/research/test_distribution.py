#!/usr/bin/env python3
"""Check self-contained helper distribution and protection of modified copies."""

import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("research_sync", ROOT / "sync_context.py")
sync = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sync)


class DistributionTest(unittest.TestCase):
    def test_current_copies_match_the_source(self):
        self.assertEqual(sync.sync(), [])

    def test_missing_and_modified_helpers_are_detected_without_overwrite(self):
        with tempfile.TemporaryDirectory(prefix="rsrch-distribution-test-") as directory:
            root = Path(directory)
            (root / "_shared").mkdir()
            (root / "_shared" / "research_context.py").write_bytes(
                (ROOT / "_shared" / "research_context.py").read_bytes()
            )
            for skill in sync.SKILLS:
                (root / skill / "scripts").mkdir(parents=True)
            with mock.patch.object(sync, "ROOT", root):
                self.assertEqual(len(sync.sync()), 3)
                sync.sync(write=True)
                self.assertEqual(sync.sync(), [])
                target = root / "rsrch-record" / "scripts" / "research_context.py"
                target.write_bytes(target.read_bytes() + b"\n# user edit\n")
                previous = target.read_bytes()
                with self.assertRaisesRegex(ValueError, "modified/unmanaged"):
                    sync.sync(write=True)
                self.assertEqual(target.read_bytes(), previous)


if __name__ == "__main__":
    unittest.main()
