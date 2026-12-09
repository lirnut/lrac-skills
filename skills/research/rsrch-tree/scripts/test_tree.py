#!/usr/bin/env python3
"""Real Git integration tests in disposable repositories, never the development repo."""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import yaml


SKILL = Path(__file__).resolve().parent.parent
TREE = SKILL / "scripts" / "tree.py"
RECORDS = SKILL.parent / "rsrch-record" / "scripts" / "records.py"
INIT = SKILL.parent / "rsrch-init" / "scripts" / "init_research.py"


class TreeTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="rsrch-tree-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "repo with spaces"
        self.root.mkdir()
        self.git("init", "-b", "main")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "Research Tests")
        (self.root / "model.py").write_text("value = 1\n")
        (self.root / ".gitignore").write_text("/cache/\n")
        self.git("add", "model.py", ".gitignore")
        self.git("commit", "-m", "baseline")
        self.primary = self.git("rev-parse", "main")
        self.call(INIT, "--enable", "rsrch-tree", "--primary-branch", "main", "--max-worktrees", "3")
        self.record("create", "direct", "--title", "研究方向")

    def tearDown(self):
        self.assertEqual(self.git("rev-parse", "main"), self.primary)

    def git(self, *args, root=None, code=0):
        result = subprocess.run(
            ["git", "-C", str(root or self.root), *args], text=True, capture_output=True,
        )
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result.stdout.strip()

    def call(self, script, *args, project=None, code=0, content=None):
        result = subprocess.run(
            [sys.executable, str(script), "--project", str(project or self.root), *args],
            input=content, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return json.loads(result.stdout if code == 0 else result.stderr)

    def tree(self, *args, **kwargs):
        return self.call(TREE, *args, **kwargs)

    def record(self, *args, **kwargs):
        return self.call(RECORDS, *args, **kwargs)

    def direction(self):
        return self.tree("create", "direct", "--direction", "001", "--slug", "route")

    def experiment(self, parent="direct/001-route", project=None, no_worktree=False):
        plan = self.record(
            "create", "exp", "--title", "实验", "--direction", "001",
            "--source-branch", parent, project=project,
        )
        extra = ["--no-worktree"] if no_worktree else []
        node = self.tree(
            "create", "exp", "--direction", "001", "--sub", plan["sub"],
            "--slug", "trial", "--parent", parent, *extra,
        )
        return plan, node

    def report(self, sub, project=None):
        return self.record(
            "create", "exprep", "--title", "结果", "--direction", "001", "--sub", sub,
            project=project,
        )

    def brief(self, **changes):
        path = Path(self.temporary.name) / "approved-brief.json"
        brief = {
            "goal": "检验方向 001 的一个假设", "allowed_paths": ["model.py"],
            "evaluation": "固定评价协议", "resource_budget": "仅本地测试",
            "max_experiments": 2, "max_minutes": 60, "max_runs_per_experiment": 2,
            "stop_when": "达到预设标准或用尽预算",
        }
        brief.update(changes)
        path.write_text(json.dumps(brief, ensure_ascii=False))
        return str(path)

    def researcher(self, **changes):
        return self.tree(
            "create", "explr", "--direction", "001", "--slug", "researcher-a",
            "--parent", "direct/001-route", "--brief", self.brief(**changes),
        )

    def complete(self, branch, code=0):
        return self.tree("complete", "--branch", branch, "--idle-confirmed", code=code)

    def state(self):
        return json.loads((self.root / ".records" / ".tree.json").read_text())

    def test_lifecycle_freezes_source_and_reclaims_only_the_workspace(self):
        self.direction()
        plan, node = self.experiment()
        workspace = self.root / node["worktree"]
        (workspace / "model.py").write_text("value = 2\n")
        self.git("add", "model.py", root=workspace)
        self.git("commit", "-m", "experiment", root=workspace)
        run = self.tree("run-start", "--branch", node["branch"], "--run-id", "seed-1")
        self.assertEqual(run["source_commit"], self.git("rev-parse", "HEAD", root=workspace))
        self.assertEqual(self.git("rev-parse", run["snapshot_ref"]), run["source_commit"])
        self.complete(node["branch"], code=1)
        self.tree("run-finish", "--branch", node["branch"], "--run-id", "seed-1", "--status", "finished")
        self.complete(node["branch"], code=1)  # Still missing the report.
        report = self.report(plan["sub"], project=workspace)
        finished = self.complete(node["branch"])
        self.assertEqual(finished["cleanup"], "complete")
        self.assertFalse(workspace.exists())
        self.assertTrue((self.root / report["path"]).exists())
        self.assertTrue(self.git("rev-parse", "refs/heads/" + node["branch"]))
        self.assertEqual(len(self.tree("list")["nodes"]), 1)
        self.assertEqual(len(self.tree("list", "--all")["nodes"]), 2)
        self.tree("prune", "--branch", node["branch"], "--idle-confirmed", code=1)
        self.git("merge", "--no-edit", node["branch"])  # Simulated HUMAN adoption.
        self.primary = self.git("rev-parse", "main")
        self.tree("prune", "--branch", node["branch"], "--idle-confirmed")
        self.git("show-ref", "--verify", "refs/heads/" + node["branch"], code=128)
        self.assertEqual(self.git("rev-parse", finished["snapshot_ref"]), run["source_commit"])
        _, child = self.experiment(parent=node["branch"])
        self.assertEqual(child["base_commit"], run["source_commit"])

    def test_researcher_serial_plans_share_records_tags_and_budget(self):
        self.direction()
        node = self.researcher(max_experiments=1)
        workspace = self.root / node["worktree"]
        plan = self.record("create", "exp", "--title", "自主方案", "--direction", "001", project=workspace)
        text = (self.root / plan["path"]).read_text()
        self.assertIn('tags: ["explr"]', text)
        self.assertIn('researcher_branch: "explr/001/researcher-a"', text)
        self.assertFalse((workspace / ".records").exists())
        self.record("create", "exp", "--title", "超出预算", "--direction", "001", project=workspace, code=1)
        for index in (1, 2):
            self.tree("run-start", "--branch", node["branch"], "--sub", plan["sub"], "--run-id", f"attempt-{index}")
            self.tree("run-finish", "--branch", node["branch"], "--run-id", f"attempt-{index}", "--status", "failed")
        self.tree("run-start", "--branch", node["branch"], "--sub", plan["sub"], "--run-id", "attempt-3", code=1)
        self.complete(node["branch"], code=1)
        report = self.report(plan["sub"])  # Written from the PRIMARY checkout, origin still inherited.
        self.assertIn('tags: ["explr"]', (self.root / report["path"]).read_text())
        self.assertEqual(self.complete(node["branch"])["cleanup"], "complete")
        self.record(
            "create", "exp", "--title", "已关闭", "--direction", "001",
            "--source-branch", node["branch"], code=1,
        )

    def test_parallel_experiment_child_inherits_researcher(self):
        self.direction()
        node = self.researcher()
        plan, child = self.experiment(parent=node["branch"])
        self.assertEqual(child["researcher"], node["branch"])
        report = self.report(plan["sub"], project=self.root / child["worktree"])
        self.assertIn('tags: ["explr"]', (self.root / report["path"]).read_text())
        self.complete(node["branch"], code=1)  # Active child.
        self.complete(child["branch"])
        self.complete(node["branch"])

    def test_deadline_blocks_new_work_but_not_reports(self):
        self.direction()
        node = self.researcher()
        plan = self.record(
            "create", "exp", "--title", "已分配", "--direction", "001",
            "--source-branch", node["branch"],
        )
        state = self.state()
        state["nodes"][node["branch"]]["deadline"] = (
            datetime.now(timezone.utc) - timedelta(seconds=1)
        ).isoformat()
        (self.root / ".records" / ".tree.json").write_text(json.dumps(state))
        self.record(
            "create", "exp", "--title", "超时", "--direction", "001",
            "--source-branch", node["branch"], code=1,
        )
        self.tree("run-start", "--branch", node["branch"], "--sub", plan["sub"], "--run-id", "late", code=1)
        self.report(plan["sub"])

    def test_dirty_and_ignored_artifacts_block_removal_without_loss(self):
        self.direction()
        plan, node = self.experiment()
        self.report(plan["sub"])
        workspace = self.root / node["worktree"]
        cache = workspace / "cache"
        cache.mkdir()
        artifact = cache / "result.bin"
        artifact.write_bytes(b"unique result")
        result = self.complete(node["branch"])
        self.assertEqual(result["cleanup"], "blocked")
        self.assertEqual(artifact.read_bytes(), b"unique result")
        self.assertIn(node["branch"], [n["branch"] for n in self.tree("list")["nodes"]])
        self.tree("cleanup", "--branch", node["branch"], "--idle-confirmed", code=1)
        artifact.unlink()  # Test-owned synthetic data, not a cleanup implementation.
        cache.rmdir()
        (workspace / "uncommitted.txt").write_text("keep")
        self.tree("cleanup", "--branch", node["branch"], "--idle-confirmed", code=1)
        self.assertEqual((workspace / "uncommitted.txt").read_text(), "keep")

    def test_idle_confirmation_locked_worktree_and_live_children(self):
        self.direction()
        plan, node = self.experiment()
        self.report(plan["sub"])
        self.tree("complete", "--branch", node["branch"], code=1)
        self.complete("direct/001-route", code=1)
        self.git("worktree", "lock", str(self.root / node["worktree"]))
        self.assertEqual(self.complete(node["branch"])["cleanup"], "blocked")
        self.assertTrue((self.root / node["worktree"]).exists())

    def test_workspace_quota_no_worktree_and_local_ignore(self):
        self.call(INIT, "--max-worktrees", "1")
        self.direction()
        plan = self.record("create", "exp", "--title", "方案", "--direction", "001")
        self.tree(
            "create", "exp", "--direction", "001", "--sub", plan["sub"],
            "--slug", "bounded", "--parent", "direct/001-route", code=1,
        )
        node = self.tree(
            "create", "exp", "--direction", "001", "--sub", plan["sub"],
            "--slug", "bounded", "--parent", "direct/001-route", "--no-worktree",
        )
        self.assertIsNone(node["worktree"])
        self.git("check-ignore", "--quiet", ".wt/")
        self.assertEqual((self.root / ".gitignore").read_text(), "/cache/\n")
        self.assertEqual(self.git("diff", "--name-only"), "")

    def test_concurrent_allocations_from_sibling_worktrees_use_one_namespace(self):
        direct = self.direction()
        researcher = self.researcher(max_experiments=10)
        processes = [
            subprocess.Popen(
                [sys.executable, str(RECORDS), "--project", str(self.root / node["worktree"]),
                 "create", "exp", "--direction", "001", "--title", "并发方案"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            )
            for node in (direct, researcher, direct, researcher)
        ]
        subs = []
        for process in processes:
            out, err = process.communicate(timeout=30)
            self.assertEqual(process.returncode, 0, out + err)
            subs.append(json.loads(out)["sub"])
        self.assertEqual(set(subs), {"001", "002", "003", "004"})
        self.assertEqual(len(self.record("check")["records"]), 5)

    def test_worktree_local_notes_are_not_silently_replaced(self):
        node = self.direction()
        workspace = self.root / node["worktree"]
        local = workspace / ".records"
        local.mkdir()
        note = local / "001-finding-local.md"
        note.write_text("unsynchronized")
        self.record("create", "finding", "--title", "不应写入", project=workspace, code=1)
        self.assertEqual(note.read_text(), "unsynchronized")
        self.assertEqual(len(self.record("check")["records"]), 1)

    def test_initializer_from_linked_checkout_updates_only_central_context(self):
        node = self.direction()
        workspace = self.root / node["worktree"]
        result = self.call(INIT, "--enable", "rsrch-review", project=workspace)
        self.assertEqual(result["project"], str(self.root))
        self.assertFalse((workspace / ".records").exists())
        self.assertFalse((workspace / "AGENTS.md").exists())
        self.assertIn("rsrch-review", result["enabled_skills"])

    def test_invalid_contracts_parents_and_symlink_workspace_are_refused(self):
        self.direction()
        for paths in (["../outside"], [".git"], [".records"], ["RSRCH.yaml"], ["/tmp"], ["."]):
            self.tree(
                "create", "explr", "--direction", "001", "--slug", "bad",
                "--parent", "direct/001-route", "--brief", self.brief(allowed_paths=paths), code=1,
            )
        self.record("create", "direct", "--title", "另一个方向")
        self.tree(
            "create", "explr", "--direction", "002", "--slug", "wrong",
            "--parent", "direct/001-route", "--brief", self.brief(), code=1,
        )
        target = self.root / ".wt" / "explr-001-researcher-a"
        outside = Path(self.temporary.name) / "outside"
        outside.mkdir()
        target.symlink_to(outside, target_is_directory=True)
        self.tree(
            "create", "explr", "--direction", "001", "--slug", "researcher-a",
            "--parent", "direct/001-route", "--brief", self.brief(), code=1,
        )
        self.assertEqual(list(outside.iterdir()), [])

    def test_archive_requires_nodes_to_close_and_completion_is_not_archival(self):
        self.direction()
        self.record("archive", "--direction", "001", code=1)
        self.complete("direct/001-route")
        self.assertTrue((self.root / ".records" / "001-direct-研究方向.md").exists())
        self.record("archive", "--direction", "001")
        self.assertTrue((self.root / ".records" / "archived" / "001-direct-研究方向.md").exists())

    def test_completed_snapshot_cannot_be_rewritten(self):
        self.direction()
        plan, node = self.experiment(no_worktree=True)
        self.report(plan["sub"])
        result = self.complete(node["branch"])
        old = self.git("rev-parse", result["snapshot_ref"])
        other = self.git("commit-tree", self.git("rev-parse", "HEAD^{tree}"), "-p", old, "-m", "other")
        self.git("update-ref", "refs/heads/" + node["branch"], other, old)
        self.complete(node["branch"], code=1)
        self.assertEqual(self.git("rev-parse", result["snapshot_ref"]), old)

    def test_copied_tree_installation_needs_no_sibling_scripts(self):
        installed = Path(self.temporary.name) / "installed" / "rsrch-tree"
        shutil.copytree(SKILL, installed, ignore=shutil.ignore_patterns("__pycache__"))
        copied = installed / "scripts" / "tree.py"
        node = self.call(copied, "create", "direct", "--direction", "001", "--slug", "copied")
        self.assertEqual(node["branch"], "direct/001-copied")
        self.call(copied, "complete", "--branch", node["branch"], "--idle-confirmed")

    def test_configuration_validation_and_idempotence(self):
        marker = self.root / "RSRCH.yaml"
        before = marker.read_bytes(), marker.stat().st_mtime_ns
        self.assertEqual(self.call(INIT)["changed"], [])
        self.assertEqual((marker.read_bytes(), marker.stat().st_mtime_ns), before)
        for options in (("--max-worktrees", "0"), ("--primary-branch", "missing"), ("--check", "--auto-cleanup")):
            self.call(INIT, *options, code=1)
            self.assertEqual((marker.read_bytes(), marker.stat().st_mtime_ns), before)

    def test_serial_controlled_plans_require_reports_before_direction_closes(self):
        node = self.direction()
        plan = self.record(
            "create", "exp", "--direction", "001", "--title", "串行方案",
            project=self.root / node["worktree"],
        )
        self.complete(node["branch"], code=1)
        self.report(plan["sub"])
        self.complete(node["branch"])

    def test_unrelated_finding_title_does_not_count_as_a_researcher_plan(self):
        self.direction()
        node = self.researcher()
        self.record(
            "create", "finding", "--title", "文献-exp-对比",
            project=self.root / node["worktree"],
        )
        self.complete(node["branch"])

    def test_autonomous_plan_cannot_bypass_budget_through_controlled_branches(self):
        self.direction()
        researcher = self.researcher()
        plan = self.record(
            "create", "exp", "--title", "自主", "--direction", "001",
            "--source-branch", researcher["branch"],
        )
        self.tree(
            "create", "exp", "--direction", "001", "--sub", plan["sub"], "--slug", "wrong-owner",
            "--parent", "direct/001-route", "--no-worktree", code=1,
        )
        self.tree(
            "run-start", "--branch", "direct/001-route", "--sub", plan["sub"],
            "--run-id", "wrong-owner", code=1,
        )

    def test_inherited_committed_records_are_not_overwritten(self):
        self.git("add", ".records", "AGENTS.md", "RSRCH.yaml")
        self.git("commit", "-m", "human saves research setup")
        self.primary = self.git("rev-parse", "main")
        node = self.direction()
        workspace = self.root / node["worktree"]
        inherited = {p.name: p.read_bytes() for p in (workspace / ".records").iterdir() if p.is_file()}
        finding = self.record("create", "finding", "--title", "集中发现", project=workspace)
        self.assertTrue((self.root / finding["path"]).exists())
        self.assertFalse((workspace / finding["path"]).exists())
        self.call(INIT, "--enable", "rsrch-review", project=workspace)
        self.assertEqual(
            {p.name: p.read_bytes() for p in (workspace / ".records").iterdir() if p.is_file()},
            inherited,
        )

    def test_explicit_nested_and_separate_git_directory_projects_stay_independent(self):
        nested = self.root / "nested-research"
        nested.mkdir()
        self.assertEqual(self.call(INIT, project=nested)["project"], str(nested))
        separate = Path(self.temporary.name) / "separate"
        metadata = Path(self.temporary.name) / "separate-git"
        self.git("init", "--separate-git-dir", str(metadata), str(separate))
        self.assertEqual(self.call(INIT, project=separate)["project"], str(separate))
        self.assertTrue((separate / "RSRCH.yaml").exists())

    def test_enabling_tree_without_a_primary_choice_does_not_write(self):
        project = Path(self.temporary.name) / "unconfigured"
        project.mkdir()
        self.git("init", "-b", "main", root=project)
        self.call(INIT, "--enable", "rsrch-tree", project=project, code=1)
        self.assertFalse((project / ".records").exists())
        self.assertFalse((project / "AGENTS.md").exists())

    def test_shared_record_update_rejects_a_second_stale_worktree_writer(self):
        direct = self.direction()
        explorer = self.researcher()
        path = ".records/001-direct-研究方向.md"
        view = self.record("read", "--path", path, project=self.root / direct["worktree"])
        payload = view["content"] + "\n协调后的方向补充。\n"
        self.record(
            "update", "--path", path, "--expected-sha256", view["sha256"],
            project=self.root / direct["worktree"], content=payload,
        )
        self.record(
            "update", "--path", path, "--expected-sha256", view["sha256"],
            project=self.root / explorer["worktree"], content=view["content"], code=1,
        )
        self.assertIn("协调后的方向补充", (self.root / path).read_text())

    def test_a_worker_cannot_remove_its_own_current_directory(self):
        self.direction()
        plan, node = self.experiment()
        self.report(plan["sub"])
        workspace = self.root / node["worktree"]
        result = subprocess.run(
            [sys.executable, str(TREE), "--project", str(self.root), "complete",
             "--branch", node["branch"], "--idle-confirmed"],
            cwd=workspace, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["cleanup"], "blocked")
        self.assertTrue(workspace.exists())
        self.tree("cleanup", "--branch", node["branch"], "--idle-confirmed")

    def configure_compute(self, **sections):
        path = self.root / "RSRCH.yaml"
        config = yaml.safe_load(path.read_text())
        config.update(sections)
        path.write_text(yaml.safe_dump(config))
        return config

    def test_scientist_resources_are_not_inherited_or_modified_by_tree_runs(self):
        self.direction()
        _, node = self.experiment()
        scientist = {
            "repo": "/home/user/Repos/AI-Scientist",
            "resources": {
                "local": {"max_cpu_threads_total": 1},
                "max_total_cost_usd": 0,
                "llm": {"project_budget": {"max_requests": 0}},
            },
        }
        self.configure_compute(
            local={"max_cpu_threads_total": 4},
            execution={"default_target": "local", "max_concurrent_jobs": 1},
            ai_scientist=scientist,
        )
        path = self.root / "RSRCH.yaml"
        before = path.read_bytes()
        run = self.tree("run-start", "--branch", node["branch"], "--run-id", "ordinary")
        self.assertNotIn("ai_scientist", run["execution_config"])
        self.assertEqual(run["execution_config"]["local"]["max_cpu_threads_total"], 4)
        self.assertEqual(path.read_bytes(), before)
        self.record("create", "aisci", "--title", "独立报告", "--scientist-id", "method-search", "--exploration-complete")
        self.tree("list")
        self.assertEqual(path.read_bytes(), before)

    def test_shared_concurrency_limit_and_frozen_execution_configuration(self):
        self.direction()
        _, node = self.experiment()
        self.configure_compute(
            execution={"default_target": "local", "max_concurrent_jobs": 1},
            local={"max_cpu_threads_total": 4, "max_ram_gib_total": 8},
        )
        run = self.tree("run-start", "--branch", node["branch"], "--run-id", "first")
        self.assertEqual(run["execution_target"], "local")
        self.assertEqual(run["execution_config"]["local"]["max_cpu_threads_total"], 4)
        self.assertEqual(len(run["project_config_sha256"]), 64)
        self.tree("run-start", "--branch", node["branch"], "--run-id", "second", code=1)
        self.configure_compute(local={"max_cpu_threads_total": 2})
        frozen = self.state()["nodes"][node["branch"]]["runs"][0]
        self.assertEqual(frozen["execution_config"]["local"]["max_cpu_threads_total"], 4)
        self.tree("run-finish", "--branch", node["branch"], "--run-id", "first", "--status", "failed")
        self.tree("run-start", "--branch", node["branch"], "--run-id", "second")

    def test_target_limit_requires_selection_and_does_not_affect_other_targets(self):
        self.direction()
        _, node = self.experiment()
        self.configure_compute(
            local={"max_cpu_threads_total": 2, "max_concurrent_jobs": 1},
            remote={"ssh_alias": "research-gpu", "max_concurrent_jobs": 1},
        )
        self.tree("run-start", "--branch", node["branch"], "--run-id", "unselected", code=1)
        self.tree("run-start", "--branch", node["branch"], "--run-id", "local-1", "--target", "local")
        self.tree("run-start", "--branch", node["branch"], "--run-id", "local-2", "--target", "local", code=1)
        self.tree("run-start", "--branch", node["branch"], "--run-id", "remote-1", "--target", "remote")

    def test_changed_or_untracked_worktree_configuration_is_not_discarded(self):
        node = self.direction()
        workspace = self.root / node["worktree"]
        path = workspace / "RSRCH.yaml"
        path.write_text("# unsynchronized local configuration\n")
        self.call(INIT, "--check", project=workspace, code=1)
        self.record("check", project=workspace, code=1)
        self.assertEqual(path.read_text(), "# unsynchronized local configuration\n")

    def test_tree_configuration_updates_preserve_yaml_comments(self):
        path = self.root / "RSRCH.yaml"
        text = path.read_text().replace("max_worktrees: 3", "max_worktrees: 3 # retain this comment")
        text += "\n# retain trailing project instructions\n"
        path.write_text(text)
        self.call(INIT, "--max-worktrees", "2")
        self.assertEqual(path.read_text(), text.replace("max_worktrees: 3", "max_worktrees: 2"))

    def test_competing_nodes_cannot_both_reserve_the_last_project_slot(self):
        self.direction()
        _, first = self.experiment()
        _, second = self.experiment()
        self.configure_compute(execution={"max_concurrent_jobs": 1})
        processes = [
            subprocess.Popen(
                [sys.executable, str(TREE), "--project", str(self.root), "run-start",
                 "--branch", node["branch"], "--run-id", f"competing-{index}"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            )
            for index, node in enumerate((first, second))
        ]
        codes = []
        for process in processes:
            out, err = process.communicate(timeout=30)
            codes.append(process.returncode)
            if process.returncode:
                self.assertIn("concurrent-job limit", json.loads(err)["error"])
            else:
                self.assertEqual(json.loads(out)["status"], "running")
        self.assertEqual(sorted(codes), [0, 1])
        self.assertEqual(sum(len(n["runs"]) for n in self.state()["nodes"].values()), 1)

    def test_unknown_target_old_run_reserves_a_target_slot_until_reconciled(self):
        self.direction()
        _, node = self.experiment()
        self.tree("run-start", "--branch", node["branch"], "--run-id", "unknown-target")
        self.configure_compute(local={"max_cpu_threads_total": 2, "max_concurrent_jobs": 1})
        self.tree("run-start", "--branch", node["branch"], "--run-id", "new-local", "--target", "local", code=1)
        self.tree("run-finish", "--branch", node["branch"], "--run-id", "unknown-target", "--status", "cancelled")
        self.tree("run-start", "--branch", node["branch"], "--run-id", "new-local", "--target", "local")

    def test_flow_style_tree_settings_remain_editable(self):
        path = self.root / "RSRCH.yaml"
        config = yaml.safe_load(path.read_text())
        config["research_tree"]["custom_note"] = "preserve"
        path.write_text("# preserve header\n" + json.dumps(config) + " # preserve tail\n")
        self.call(INIT, "--max-worktrees", "2", "--enable", "rsrch-review")
        updated = path.read_text()
        self.assertTrue(updated.startswith("# preserve header\n"))
        self.assertTrue(updated.endswith("# preserve tail\n"))
        self.assertEqual(yaml.safe_load(updated)["research_tree"]["custom_note"], "preserve")

    def test_legacy_tree_requires_explicit_migration_before_use(self):
        path = self.root / "RSRCH.yaml"
        config = yaml.safe_load(path.read_text())
        path.unlink()  # Test-owned setup, not a production migration.
        legacy = self.root / ".records" / ".rsrch.json"
        raw = json.dumps(config).encode()
        legacy.write_bytes(raw)
        self.tree("list", code=1)
        self.call(INIT, "--migrate-legacy")
        self.assertEqual(self.tree("list")["nodes"], [])
        self.assertEqual((self.root / ".records" / ".rsrch.json.bak").read_bytes(), raw)


if __name__ == "__main__":
    unittest.main()
