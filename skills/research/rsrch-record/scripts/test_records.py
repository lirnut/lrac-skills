#!/usr/bin/env python3
"""Regression tests using isolated projects and a copied skill installation."""

import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


SCRIPT = Path(__file__).with_name("records.py")
SPEC = importlib.util.spec_from_file_location("rsrch_records", SCRIPT)
records = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = records
SPEC.loader.exec_module(records)


class RecordsTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="rsrch-record-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def cli(self, *args, code=0, script=SCRIPT):
        result = subprocess.run(
            [sys.executable, str(script), "--project", str(self.root), *args],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return json.loads(result.stdout if code == 0 else result.stderr)

    def create(self, kind="direct", title="研究记录", *args):
        return self.cli("create", kind, "--title", title, *args)

    def manual(self, name, archived=False):
        directory = self.root / ".records"
        if archived:
            directory = directory / "archived"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / name
        path.write_text("# Existing record\n", encoding="utf-8")
        return path

    def snapshot(self):
        return {
            str(p.relative_to(self.root)): p.read_bytes()
            for p in self.root.rglob("*") if p.is_file()
        }

    def test_check_is_read_only_on_an_uninitialized_project(self):
        result = self.cli("check")
        self.assertFalse(result["exists"])
        self.assertEqual(result["records"], [])
        self.assertFalse((self.root / ".records").exists())

    def test_four_templates_and_plan_report_pairing(self):
        direction = self.create()
        finding = self.create("finding", "调研-发现")
        plan = self.create("exp", "初始方案", "--direction", "001")
        self.create("exp", "后续方案", "--direction", "001")
        report = self.create("exprep", "初始结果", "--direction", "001", "--sub", "001")
        self.assertEqual((direction["main"], finding["main"]), ("001", "002"))
        self.assertEqual((plan["main"], plan["sub"]), ("001", "001"))
        self.assertEqual((report["main"], report["sub"]), ("001", "001"))
        for item in (direction, finding, plan, report):
            text = (self.root / item["path"]).read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\n"))
            self.assertNotIn("{{", text)
            self.assertIn(f'main_id: "{item["main"]}"', text)
            label = f'rsrch-{item["type"]}-{item["main"]}'
            if item["sub"]:
                label += "-" + item["sub"]
            self.assertIn(f"({label})=\n", text)
            self.assertIn("待补充", text)
        report_text = (self.root / report["path"]).read_text(encoding="utf-8")
        self.assertIn("{ref}`rsrch-exp-001-001`", report_text)
        self.assertIn("补充分析、复核与结论修正", report_text)
        self.assertIn("端口占用", report_text)
        self.assertIn("不另开 finding", report_text)
        finding_text = (self.root / finding["path"]).read_text(encoding="utf-8")
        self.assertIn("独立研究问题", finding_text)
        self.assertIn("对应 exprep", finding_text)
        self.assertIn("独立研究结论", finding_text)
        self.assertEqual(len(self.cli("check")["records"]), 5)

    def test_sub_sequences_are_independent_and_gaps_are_not_reused(self):
        self.create()
        self.create("direct", "另一方向")
        first = self.create("exp", "第一轮", "--direction", "001")
        second = self.create("exp", "另一方向首轮", "--direction", "002")
        self.manual("001-003-exp-已有历史方案.md")
        fourth = self.create("exp", "下一轮", "--direction", "001")
        self.assertEqual((first["sub"], second["sub"], fourth["sub"]), ("001", "001", "004"))

    def scientist(self, identity="method-search", title="完整探索"):
        return self.create("aisci", title, "--scientist-id", identity, "--exploration-complete")

    def test_aisci_completion_and_identity_are_required_before_allocation(self):
        for options in (
            (), ("--scientist-id", "method-search"), ("--exploration-complete",),
            ("--scientist-id", "../escape", "--exploration-complete"),
            ("--scientist-id", "method-search", "--exploration-complete", "--direction", "001"),
        ):
            with self.subTest(options=options):
                self.cli("create", "aisci", "--title", "尚未收尾", *options, code=1)
                self.assertFalse((self.root / ".records").exists())
        self.cli(
            "create", "finding", "--title", "普通发现",
            "--scientist-id", "method-search", "--exploration-complete", code=1,
        )
        self.assertFalse((self.root / ".records").exists())

    def test_aisci_shares_main_ids_and_has_an_exhaustive_template(self):
        self.create()
        self.create("finding", "发现")
        self.manual("010-finding-归档发现.md", archived=True)
        report = self.scientist()
        self.assertEqual((report["main"], report["sub"]), ("011", None))
        text = (self.root / report["path"]).read_text()
        self.assertIn("record_type: aisci", text)
        self.assertIn('scientist_id: "method-search"', text)
        self.assertIn("(rsrch-aisci-011)=", text)
        self.assertIn("sub_id: null", text)
        self.assertNotIn("{{", text)
        self.assertGreaterEqual(text.count("\n## "), 14)
        self.assertEqual(self.create("finding", "下一发现")["main"], "012")
        self.cli("check")

    def test_same_scientist_cannot_allocate_another_report_even_when_archived(self):
        report = self.scientist()
        before = self.snapshot()
        self.cli(
            "create", "aisci", "--title", "新标题不等于新身份",
            "--scientist-id", "method-search", "--exploration-complete", code=1,
        )
        self.assertEqual(self.snapshot(), before)
        archive = self.root / ".records" / "archived"
        archive.mkdir()
        path = self.root / report["path"]
        path.rename(archive / path.name)
        before = self.snapshot()
        self.cli(
            "create", "aisci", "--title", "不绕过归档",
            "--scientist-id", "method-search", "--exploration-complete", code=1,
        )
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.scientist("independent-search")["main"], "002")

    def test_aisci_cannot_own_experiments_or_be_archived_with_a_direction(self):
        direction = self.create()
        report = self.scientist()
        self.cli("create", "exp", "--title", "错误归属", "--direction", report["main"], code=1)
        self.cli("archive", "--direction", report["main"], code=1)
        self.cli("archive", "--direction", direction["main"])
        self.assertTrue((self.root / report["path"]).exists())
        self.manual("002-001-exp-不允许的子记录.md")
        self.cli("check", code=1)

    def test_aisci_rewrite_preserves_identity_and_rejects_stale_or_active_round_writes(self):
        report = self.scientist()
        view = records.read_record(self.root, report["path"])
        updated = view["content"].replace("待补充：", "已核实：", 1)
        with self.assertRaisesRegex(records.RecordError, "complete"):
            records.update_record(self.root, report["path"], view["sha256"], updated)
        records.update_record(self.root, report["path"], view["sha256"], updated, exploration_complete=True)
        with self.assertRaisesRegex(records.RecordError, "changed since"):
            records.update_record(self.root, report["path"], view["sha256"], updated, exploration_complete=True)
        current = records.read_record(self.root, report["path"])
        for replacement in (
            current["content"].replace('scientist_id: "method-search"', 'scientist_id: "different-search"'),
            current["content"].replace('scientist_id: "method-search"\n', ""),
            current["content"].replace("(rsrch-aisci-001)=", ""),
        ):
            with self.assertRaises(records.RecordError):
                records.update_record(self.root, report["path"], current["sha256"], replacement, exploration_complete=True)
        self.assertEqual(len(self.cli("check")["records"]), 1)

    def test_aisci_conflicts_and_missing_identity_block_structural_checks(self):
        report = self.scientist()
        path = self.root / report["path"]
        text = path.read_text()
        duplicate = self.root / ".records" / "002-aisci-重复身份.md"
        duplicate.write_text(text)
        self.cli("check", code=1)
        duplicate.unlink()
        path.write_text(text.replace('scientist_id: "method-search"\n', ""))
        self.cli("check", code=1)
        path.write_text(text)
        self.manual("001-finding-主编号冲突.md")
        self.cli("check", code=1)

    def test_aisci_completion_update_cli_and_independent_installation(self):
        installed = self.root / "installed" / "rsrch-record"
        shutil.copytree(SCRIPT.parent.parent, installed, ignore=shutil.ignore_patterns("__pycache__"))
        script = installed / "scripts" / "records.py"
        report = self.cli(
            "create", "aisci", "--title", "完整负结果",
            "--scientist-id", "method-search", "--exploration-complete", script=script,
        )
        for round_number in (1, 2):
            view = self.cli("read", "--path", report["path"], script=script)
            text = view["content"] + f"\n已完成第 {round_number} 轮，保留前轮失败证据。\n"
            result = subprocess.run(
                [
                    sys.executable, str(script), "--project", str(self.root), "update",
                    "--path", report["path"], "--expected-sha256", view["sha256"],
                    "--exploration-complete",
                ],
                input=text, text=True, capture_output=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["path"], report["path"])
        self.assertEqual(len(self.cli("check", script=script)["records"]), 1)

    def test_concurrent_same_scientist_creates_only_one_report(self):
        command = [
            sys.executable, str(SCRIPT), "--project", str(self.root),
            "create", "aisci", "--title", "并发收尾", "--scientist-id", "method-search",
            "--exploration-complete",
        ]
        processes = [
            subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            for _ in range(4)
        ]
        statuses = []
        for process in processes:
            process.communicate(timeout=30)
            statuses.append(process.returncode)
        self.assertEqual(sorted(statuses), [0, 1, 1, 1])
        self.assertEqual(len(self.cli("check")["records"]), 1)

    def test_archive_preserves_bytes_and_ids_and_leaves_findings(self):
        self.create()
        finding = self.create("finding", "独立发现")
        self.create("exp", "方案", "--direction", "001")
        self.create("exprep", "结果", "--direction", "001", "--sub", "001")
        before = self.snapshot()
        moved = self.cli("archive", "--direction", "001")["archived"]
        self.assertEqual(len(moved), 3)
        for item in moved:
            self.assertEqual((self.root / item["to"]).read_bytes(), before[item["from"]])
            self.assertFalse((self.root / item["from"]).exists())
        self.assertTrue((self.root / finding["path"]).exists())
        self.assertEqual(self.cli("archive", "--direction", "001")["archived"], [])
        self.assertEqual(len(self.cli("check")["records"]), 4)
        new = self.create("direct", "新方向")
        self.assertEqual(new["main"], "003")

    def test_highest_archived_id_is_not_reused(self):
        self.manual("1-direct-旧编号.md")
        self.manual("010-direct-归档方向.md", archived=True)
        result = self.create("finding", "新发现")
        self.assertEqual(result["main"], "011")
        self.assertTrue((self.root / ".records" / "1-direct-旧编号.md").exists())

    def test_nested_archive_is_included_in_allocation(self):
        directory = self.root / ".records" / "archived" / "older"
        directory.mkdir(parents=True)
        (directory / "123-direct-旧方向.md").write_text("# Direction\n", encoding="utf-8")
        self.assertEqual(self.create()["main"], "124")

    def test_duplicate_main_id_across_types_blocks_writes(self):
        self.manual("001-direct-方向.md")
        self.manual("1-finding-冲突.md", archived=True)
        before = self.snapshot()
        self.cli("check", code=1)
        self.cli("create", "finding", "--title", "不要写入", code=1)
        self.assertEqual(self.snapshot(), before)

    def test_duplicate_plans_and_reports_are_rejected(self):
        for kind in ("exp", "exprep"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                target = root / ".records"
                target.mkdir()
                for name in (
                    "001-direct-D.md", "001-001-exp-A.md",
                    f"1-1-{kind}-B.md", "001-001-exprep-C.md",
                ):
                    (target / name).write_text("# Record\n", encoding="utf-8")
                with self.assertRaises(records.RecordError):
                    records.scan_records(target)

    def test_orphan_experiments_and_reports_are_rejected(self):
        self.manual("001-001-exp-无方向.md")
        self.cli("check", code=1)
        self.manual("001-direct-方向.md")
        self.manual("001-002-exprep-无方案.md")
        self.cli("check", code=1)

    def test_finding_cannot_own_an_experiment(self):
        self.create("finding", "发现")
        self.cli("create", "exp", "--title", "方案", "--direction", "001", code=1)
        self.manual("001-001-exp-错误归属.md")
        self.cli("check", code=1)

    def test_report_cannot_be_created_before_plan_or_twice(self):
        self.create()
        self.cli(
            "create", "exprep", "--title", "无方案报告",
            "--direction", "001", "--sub", "001", code=1,
        )
        self.create("exp", "方案", "--direction", "001")
        self.create("exprep", "报告", "--direction", "001", "--sub", "001")
        before = self.snapshot()
        self.cli(
            "create", "exprep", "--title", "同编号另一标题",
            "--direction", "001", "--sub", "001", code=1,
        )
        self.assertEqual(self.snapshot(), before)

    def test_archived_direction_cannot_receive_new_work(self):
        self.create()
        self.create("exp", "方案", "--direction", "001")
        self.cli("archive", "--direction", "001")
        before = self.snapshot()
        self.cli("create", "exp", "--title", "新方案", "--direction", "001", code=1)
        self.cli(
            "create", "exprep", "--title", "新报告",
            "--direction", "001", "--sub", "001", code=1,
        )
        self.assertEqual(self.snapshot(), before)

    def test_mixed_archive_placement_is_rejected(self):
        self.manual("001-direct-方向.md", archived=True)
        self.manual("001-001-exp-仍在活动区.md")
        self.cli("check", code=1)

    def test_malformed_markdown_and_zero_ids_block_allocation(self):
        for name in ("notes.md", "000-direct-零.md", "001-000-exp-零.md", "001-direct-A.MD"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / name
                path.write_text("# Existing\n", encoding="utf-8")
                with self.assertRaises(records.RecordError):
                    records.scan_records(Path(directory))

    def test_unsafe_titles_are_rejected_before_writing(self):
        for title in ("", " spaced ", "../escape", "a/b", "a\\b", "a\nb", "a:b", "a?b", "a."):
            with self.subTest(title=title):
                self.cli("create", "finding", "--title", title, code=1)
                self.assertFalse((self.root / ".records").exists())

    def test_inappropriate_id_arguments_are_rejected(self):
        for arguments in (
            ("direct", "--direction", "001"),
            ("finding", "--sub", "001"),
            ("exp",),
            ("exp", "--direction", "001", "--sub", "001"),
            ("exprep", "--direction", "001"),
        ):
            self.cli("create", *arguments, "--title", "方案", code=1)
        self.assertFalse((self.root / ".records").exists())

    def test_symlink_records_directory_is_rejected(self):
        with tempfile.TemporaryDirectory() as outside:
            (self.root / ".records").symlink_to(outside, target_is_directory=True)
            self.cli("check", code=1)
            self.cli("create", "direct", "--title", "方向", code=1)
            self.assertEqual(list(Path(outside).iterdir()), [])

    def test_symlink_record_or_archive_and_unknown_directory_are_rejected(self):
        self.create()
        directory = self.root / ".records"
        link = directory / "002-finding-link.md"
        link.symlink_to(directory / "001-direct-研究记录.md")
        self.cli("check", code=1)
        link.unlink()
        (directory / "archived").symlink_to(self.root, target_is_directory=True)
        self.cli("check", code=1)
        (directory / "archived").unlink()
        (directory / "unknown").mkdir()
        self.cli("check", code=1)

    def test_archive_path_must_be_a_directory(self):
        self.create()
        (self.root / ".records" / "archived").write_bytes(b"user file")
        before = self.snapshot()
        self.cli("check", code=1)
        self.cli("create", "finding", "--title", "不要写入", code=1)
        self.assertEqual(self.snapshot(), before)

    def test_archive_collision_preserves_every_file(self):
        self.create()
        self.manual("001-direct-研究记录.md", archived=True)
        before = self.snapshot()
        self.cli("archive", "--direction", "001", code=1)
        self.assertEqual(self.snapshot(), before)

    def test_exclusive_move_never_replaces_existing_file(self):
        source = self.root / "source"
        target = self.root / "target"
        source.write_bytes(b"source")
        target.write_bytes(b"user content")
        with self.assertRaises(FileExistsError):
            records.move_exclusive(source, target)
        self.assertEqual(target.read_bytes(), b"user content")
        self.assertEqual(source.read_bytes(), b"source")

    def test_archive_failure_rolls_back_completed_moves(self):
        self.create()
        self.create("exp", "方案", "--direction", "001")
        before = self.snapshot()
        original = records.move_exclusive
        calls = 0

        def fail_second(source, destination):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError("injected move failure")
            original(source, destination)

        with mock.patch.object(records, "move_exclusive", side_effect=fail_second):
            with self.assertRaisesRegex(records.RecordError, "rolled back"):
                records.archive_direction(self.root, 1)
        self.assertEqual(self.snapshot(), before)
        self.cli("check")

    def test_archive_failure_reports_incomplete_rollback(self):
        self.create()
        self.create("exp", "方案", "--direction", "001")
        original = records.move_exclusive
        calls = 0

        def fail_after_first(source, destination):
            nonlocal calls
            calls += 1
            if calls >= 2:
                raise OSError("injected recovery failure")
            original(source, destination)

        with mock.patch.object(records, "move_exclusive", side_effect=fail_after_first):
            with self.assertRaisesRegex(records.RecordError, "recovery:.*archived"):
                records.archive_direction(self.root, 1)
        self.assertEqual(len(self.snapshot()), 2)
        self.cli("check", code=1)

    def test_concurrent_allocations_are_unique(self):
        def batch(arguments):
            processes = [
                subprocess.Popen(
                    [sys.executable, str(SCRIPT), "--project", str(self.root), *arguments],
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                )
                for _ in range(6)
            ]
            results = []
            for process in processes:
                out, err = process.communicate(timeout=30)
                self.assertEqual(process.returncode, 0, out + err)
                results.append(json.loads(out))
            return results

        mains = batch(["create", "direct", "--title", "并发方向"])
        self.assertEqual({r["main"] for r in mains}, {f"{i:03d}" for i in range(1, 7)})
        subs = batch(["create", "exp", "--title", "并发方案", "--direction", "001"])
        self.assertEqual({r["sub"] for r in subs}, {f"{i:03d}" for i in range(1, 7)})
        self.assertEqual(len(self.cli("check")["records"]), 12)

    def test_copied_installation_does_not_need_sibling_skills(self):
        installed = self.root / "installed" / "rsrch-record"
        shutil.copytree(SCRIPT.parent.parent, installed, ignore=shutil.ignore_patterns("__pycache__"))
        script = installed / "scripts" / "records.py"
        result = self.cli("create", "direct", "--title", "独立安装", script=script)
        self.assertEqual(result["main"], "001")
        self.cli("archive", "--direction", "001", script=script)
        self.assertTrue(self.cli("check", script=script)["records"][0]["archived"])

    def test_hash_checked_update_rejects_stale_writer_and_preserves_identity(self):
        item = self.create()
        view = self.cli("read", "--path", item["path"])
        updated = view["content"].replace("待补充：", "已核实：", 1)
        result = records.update_record(self.root, item["path"], view["sha256"], updated)
        self.assertNotEqual(result["sha256"], view["sha256"])
        with self.assertRaisesRegex(records.RecordError, "changed since"):
            records.update_record(self.root, item["path"], view["sha256"], view["content"])
        current = records.read_record(self.root, item["path"])
        for replacement in (
            current["content"].replace('record_id: "001-direct"', 'record_id: "002-direct"'),
            current["content"].replace("sub_id: null", 'sub_id: "001"'),
            current["content"].replace("sub_id: null\n", ""),
            current["content"].replace("(rsrch-direct-001)=", ""),
            "",
        ):
            with self.subTest(replacement=replacement[:60]), self.assertRaises(records.RecordError):
                records.update_record(self.root, item["path"], current["sha256"], replacement)

    def test_explr_reports_inherit_plan_provenance_and_preserve_it_on_adoption(self):
        self.create()
        self.cli(
            "create", "exp", "--title", "自主方案", "--direction", "001",
            "--source-branch", "explr/001/researcher-a",
        )
        item = self.create("exprep", "自主报告", "--direction", "001", "--sub", "001")
        view = records.read_record(self.root, item["path"])
        self.assertIn('tags: ["explr"]', view["content"])
        self.assertIn('researcher_branch: "explr/001/researcher-a"', view["content"])
        with self.assertRaisesRegex(records.RecordError, "explr"):
            records.update_record(
                self.root, item["path"], view["sha256"],
                view["content"].replace('tags: ["explr"]', "tags: []"),
            )
        result = records.update_record(
            self.root, item["path"], view["sha256"], view["content"] + "\n人工采纳，保留探索来源。\n",
        )
        self.assertTrue(result["sha256"])

    def test_legacy_plain_and_block_explr_tags_are_inherited(self):
        self.create()
        plan = self.create("exp", "旧格式", "--direction", "001")
        path = self.root / plan["path"]
        text = path.read_text(encoding="utf-8")
        for tags in ("tags: [explr]", "tags:\n  - explr"):
            with self.subTest(tags=tags):
                path.write_text(text.replace("tags: []", tags), encoding="utf-8")
                report = self.create("exprep", "结果", "--direction", "001", "--sub", "001")
                report_path = self.root / report["path"]
                self.assertIn('tags: ["explr"]', report_path.read_text(encoding="utf-8"))
                report_path.unlink()  # Only this test's synthetic report; permit the next case.

    def test_update_path_cannot_escape_the_notebook(self):
        self.create()
        outside = self.root / "user.md"
        outside.write_text("do not modify", encoding="utf-8")
        self.cli("read", "--path", "user.md", code=1)
        self.assertEqual(outside.read_text(), "do not modify")


if __name__ == "__main__":
    unittest.main()
