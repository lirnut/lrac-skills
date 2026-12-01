#!/usr/bin/env python3
"""Initialization regression tests; never initialize the skills repository."""

import json
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).with_name("init_research.py")
BEGIN = "<!-- rsrch-init:begin -->"
END = "<!-- rsrch-init:end -->"


class InitResearchTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="rsrch-init-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def cli(self, *args, code=0, script=SCRIPT):
        result = subprocess.run(
            [sys.executable, str(script), "--project", str(self.root), *args],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return json.loads(result.stdout if code == 0 else result.stderr)

    def marker_path(self):
        return self.root / ".records" / ".rsrch.json"

    def marker(self):
        return json.loads(self.marker_path().read_text(encoding="utf-8"))

    def snapshot(self):
        return {
            str(p.relative_to(self.root)): (p.read_bytes(), p.stat().st_mtime_ns)
            for p in self.root.rglob("*") if p.is_file()
        }

    def test_check_does_not_initialize_a_project(self):
        result = self.cli("--check")
        self.assertFalse(result["research"])
        self.assertFalse(result["initialized"])
        self.assertEqual(list(self.root.iterdir()), [])

    def test_initialization_creates_context_but_no_fabricated_records(self):
        result = self.cli()
        self.assertTrue(result["initialized"])
        self.assertEqual(result["enabled_skills"], ["rsrch-record"])
        marker = self.marker()
        self.assertEqual(marker["project_type"], "research")
        self.assertEqual(marker["schema_version"], 1)
        self.assertTrue((self.root / ".records" / "archived").is_dir())
        self.assertEqual(list((self.root / ".records").glob("*.md")), [])
        agents = (self.root / "AGENTS.md").read_text(encoding="utf-8")
        self.assertEqual(agents.count(BEGIN), 1)
        self.assertIn("literature", agents)
        self.assertNotIn("loaded_skills", result)
        self.assertTrue(self.cli("--check")["initialized"])

    def test_rerun_is_byte_and_timestamp_idempotent(self):
        self.cli()
        before = self.snapshot()
        self.assertEqual(self.cli()["changed"], [])
        self.cli("--check")
        self.assertEqual(self.snapshot(), before)

    def test_existing_instructions_and_file_mode_are_preserved(self):
        path = self.root / "AGENTS.md"
        existing = b"# User instructions\n\nDo not change my work."
        path.write_bytes(existing)
        path.chmod(0o640)
        self.cli()
        self.assertTrue(path.read_bytes().startswith(existing + b"\n\n"))
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o640)

    def test_crlf_and_content_outside_updated_block_are_preserved(self):
        path = self.root / "AGENTS.md"
        prefix = "# 用户规则\r\n\r\n".encode()
        suffix = "\r\n\r\n## Other rules\r\nKeep these.\r\n".encode()
        path.write_bytes(prefix + (BEGIN + "\r\nold\r\n" + END).encode() + suffix)
        self.cli()
        updated = path.read_bytes()
        self.assertTrue(updated.startswith(prefix))
        self.assertTrue(updated.endswith(suffix))
        self.assertNotIn(b"\nold\r\n", updated)
        self.assertNotIn(b"\n", updated.replace(b"\r\n", b""))
        before = self.snapshot()
        self.cli()
        self.assertEqual(self.snapshot(), before)

    def test_malformed_or_multiple_managed_blocks_are_not_overwritten(self):
        for text in (
            BEGIN, END, BEGIN + END + BEGIN + END,
            END + "\n" + BEGIN, "prefix" + BEGIN + "\n" + END,
        ):
            with self.subTest(text=text):
                path = self.root / "AGENTS.md"
                path.write_text(text, encoding="utf-8")
                before = self.snapshot()
                self.cli(code=1)
                self.assertEqual(self.snapshot(), before)
                self.assertFalse((self.root / ".records").exists())

    def test_custom_marker_fields_and_paused_skill_list_are_preserved(self):
        self.cli()
        marker = self.marker()
        marker["enabled_skills"] = []
        marker["user_metadata"] = {"owner": "researcher"}
        self.marker_path().write_text(json.dumps(marker), encoding="utf-8")
        before = self.snapshot()
        result = self.cli()
        self.assertEqual(result["enabled_skills"], [])
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.marker(), marker)

    def test_explicit_future_skill_enable_preserves_existing_metadata(self):
        self.cli()
        before = self.marker()
        result = self.cli("--enable", "rsrch-review")
        self.assertEqual(result["enabled_skills"], ["rsrch-record", "rsrch-review"])
        self.assertEqual(self.marker()["created_at"], before["created_at"])
        snapshot = self.snapshot()
        self.assertEqual(self.cli("--enable", "rsrch-review")["changed"], [])
        self.assertEqual(self.snapshot(), snapshot)

    def test_invalid_or_recursive_skill_enable_is_rejected_without_writes(self):
        for name in ("rsrch-init", "slide-share", "../rsrch-record", "rsrch--bad", "rsrch-x" * 20):
            with self.subTest(name=name):
                self.cli("--enable", name, code=1)
                self.assertEqual(list(self.root.iterdir()), [])
        self.cli("--check", "--enable", "rsrch-record", code=1)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_incompatible_markers_are_never_replaced(self):
        self.cli()
        valid = self.marker()
        for changes in (
            {"schema_version": 2}, {"schema_version": True}, {"project_type": "software"},
            {"enabled_skills": "rsrch-record"}, {"enabled_skills": ["rsrch-init"]},
            {"enabled_skills": ["rsrch-record", "rsrch-record"]}, {"created_at": None},
        ):
            with self.subTest(changes=changes):
                self.marker_path().write_text(json.dumps(dict(valid, **changes)), encoding="utf-8")
                before = self.snapshot()
                self.cli(code=1)
                self.cli("--check", code=1)
                self.assertEqual(self.snapshot(), before)

    def test_invalid_json_marker_is_preserved(self):
        self.cli()
        self.marker_path().write_text("{broken", encoding="utf-8")
        before = self.snapshot()
        self.cli(code=1)
        self.assertEqual(self.snapshot(), before)

    def test_partial_initialization_can_be_reconciled(self):
        self.cli()
        agents = self.root / "AGENTS.md"
        agents.unlink()
        self.assertFalse(self.cli("--check")["initialized"])
        self.assertTrue(self.cli()["initialized"])
        self.assertEqual(self.marker()["enabled_skills"], ["rsrch-record"])

    def test_existing_records_are_not_changed_or_renumbered(self):
        directory = self.root / ".records"
        directory.mkdir()
        record = directory / "7-direct-已有方向.md"
        record.write_bytes(b"# Existing scientific direction\n")
        before = (record.read_bytes(), record.stat().st_mtime_ns)
        self.cli()
        self.assertEqual((record.read_bytes(), record.stat().st_mtime_ns), before)

    def test_symlink_agents_is_refused_without_touching_its_target(self):
        target = self.root / "other-instructions"
        target.write_bytes(b"user instructions")
        (self.root / "AGENTS.md").symlink_to(target)
        self.cli(code=1)
        self.assertEqual(target.read_bytes(), b"user instructions")
        self.assertFalse((self.root / ".records").exists())

    def test_symlink_records_is_refused(self):
        target = self.root / "outside"
        target.mkdir()
        (self.root / ".records").symlink_to(target, target_is_directory=True)
        self.cli(code=1)
        self.cli("--check", code=1)
        self.assertEqual(list(target.iterdir()), [])

    def test_symlink_marker_or_archive_is_refused(self):
        directory = self.root / ".records"
        directory.mkdir()
        target = self.root / "outside"
        target.mkdir()
        marker = directory / ".rsrch.json"
        marker.symlink_to(target / "missing")
        self.cli(code=1)
        marker.unlink()
        (directory / "archived").symlink_to(target, target_is_directory=True)
        self.cli(code=1)
        self.assertFalse((self.root / "AGENTS.md").exists())
        self.assertEqual(list(target.iterdir()), [])

    def test_concurrent_initializers_merge_enabled_skills(self):
        processes = [
            subprocess.Popen(
                [sys.executable, str(SCRIPT), "--project", str(self.root), "--enable", name],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            )
            for name in ("rsrch-review", "rsrch-method", "rsrch-review")
        ]
        for process in processes:
            out, err = process.communicate(timeout=30)
            self.assertEqual(process.returncode, 0, out + err)
        self.assertEqual(
            set(self.marker()["enabled_skills"]), {"rsrch-record", "rsrch-review", "rsrch-method"}
        )
        agents = (self.root / "AGENTS.md").read_text(encoding="utf-8")
        self.assertEqual(agents.count(BEGIN), 1)
        self.assertTrue(self.cli("--check")["initialized"])

    def test_copied_installation_does_not_need_record_skill_files(self):
        installed = self.root / "installed" / "rsrch-init"
        shutil.copytree(SCRIPT.parent.parent, installed, ignore=shutil.ignore_patterns("__pycache__"))
        script = installed / "scripts" / "init_research.py"
        result = self.cli(script=script)
        self.assertTrue(result["initialized"])
        self.assertEqual(result["enabled_skills"], ["rsrch-record"])
        self.assertTrue(self.cli("--check", script=script)["initialized"])


if __name__ == "__main__":
    unittest.main()
