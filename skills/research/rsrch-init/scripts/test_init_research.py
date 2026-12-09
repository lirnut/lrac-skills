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
import yaml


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
            [sys.executable, "-B", str(script), "--project", str(self.root), *args],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return json.loads(result.stdout if code == 0 else result.stderr)

    def marker_path(self):
        return self.root / "RSRCH.yaml"

    def marker(self):
        return yaml.safe_load(self.marker_path().read_text(encoding="utf-8"))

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
        self.assertFalse((self.root / ".records" / ".rsrch.json").exists())
        self.assertEqual(result["configuration"], "RSRCH.yaml")
        self.assertFalse(result["resources_configured"])
        self.assertIn("# llm:", self.marker_path().read_text())
        self.assertEqual(list((self.root / ".records").glob("*.md")), [])
        agents = (self.root / "AGENTS.md").read_text(encoding="utf-8")
        self.assertEqual(agents.count(BEGIN), 1)
        self.assertIn("literature", agents)
        self.assertIn("offline reanalysis in its existing", agents)
        self.assertIn("Skip routine port/path/startup fixes", agents)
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

    def test_scientist_is_opt_in_and_its_configuration_is_preserved(self):
        self.cli()
        self.assertNotIn("rsrch-aisci", self.marker()["enabled_skills"])
        self.assertNotIn("ai_scientist", self.marker())
        settings = (
            "\n# Scientist owned: do not tune from init\n"
            "ai_scientist:\n"
            "  repo: /home/user/Repos/AI-Scientist\n"
            "  task_root: examples\n"
            "  scientists:\n"
            "    method-search:\n"
            "      task_dir: examples/project-method\n"
            "  resources:\n"
            "    max_workers: 1\n"
            "    max_total_cost_usd: 0\n"
            "    execution:\n"
            "      default_target: local\n"
            "      max_concurrent_jobs: 1\n"
            "    local:\n"
            "      max_cpu_threads_total: 2\n"
            "      max_ram_gib_total: 4\n"
            "      gpu:\n"
            "        max_devices_total: 0\n"
            "    agent:\n"
            "      name: codex\n"
            "      model: approved-model\n"
            "      billing: subscription\n"
            "      allow_paid_fallback: false\n"
            "    llm:\n"
            "      project_budget:\n"
            "        max_requests: 0\n"
        )
        with self.marker_path().open("a") as stream:
            stream.write(settings)
        result = self.cli("--enable", "rsrch-aisci")
        self.assertIn("rsrch-aisci", result["enabled_skills"])
        self.assertEqual(result["unrecognized_fields"], [])
        self.assertFalse(result["resources_configured"])
        self.assertEqual(result["configured_sections"], [])
        self.assertTrue(self.marker_path().read_text().endswith(settings))
        self.assertNotIn("local", self.marker())
        before = self.snapshot()
        self.cli()
        self.cli("--check")
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(list((self.root / ".records").glob("*.md")), [])

    def test_invalid_scientist_configuration_never_changes_files(self):
        self.cli()
        base = self.marker_path().read_text()
        for value in (
            None, {"repo": "/"}, {"repo": "relative/repo"}, {"task_root": "../escape"},
            {"remote": {}}, {"resources": None}, {"resources": {"remote": {}}},
            {"resources": {"execution": None}},
            {"resources": {"execution": {"default_target": "remote"}}},
            {"resources": {"max_workers": 0}},
            {"resources": {"max_workers": True}},
            {"resources": {"max_idea_cycles": -1}},
            {"resources": {"max_evals_per_attempt": 1.5}},
            {"resources": {"max_total_cost_usd": -1}},
            {"resources": {"agent": {"api_key": "not-a-real-key"}}},
            {"resources": {"agent": {"allow_paid_fallback": "false"}}},
            {"resources": {"local": {"gpu": {"max_devices_total": 0, "allowed_devices": ["0"]}}}},
            {"resources": {"llm": {"project_budget": {"max_requests": -1}}}},
            {"scientists": []}, {"scientists": {"bad/id": {"task_dir": "examples/task"}}},
            {"scientists": {"method-search": {}}},
            {"scientists": {"method-search": {"task_dir": ".records"}}},
            {"scientists": {"method-search": {"task_dir": "../escape"}}},
        ):
            with self.subTest(value=value):
                self.marker_path().write_text(base + yaml.safe_dump({"ai_scientist": value}))
                before = self.snapshot()
                self.cli("--check", code=1)
                self.cli("--enable", "rsrch-aisci", code=1)
                self.assertEqual(self.snapshot(), before)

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

    def test_composable_optional_resource_sections(self):
        self.cli()
        base = self.marker()
        cases = (
            {"local": {"max_cpu_threads_total": 4, "max_ram_gib_total": 8.5}},
            {"llm": {"per_run": {"max_total_tokens": 1000}, "rate_limits": {"max_concurrent_requests": 2}}},
            {"remote": {"ssh_alias": "gpu-server", "project_root": "/work/project", "launcher": "tmux",
                        "gpu": {"max_devices_total": 1, "allowed_devices": ["0"]}}},
            {"local": {"gpu": {"max_devices_total": 0}},
             "llm": {"per_request": {"max_output_tokens": 0}, "project_budget": {"max_requests": 0}}},
            {"remote": {"launcher": "slurm", "gpu": {"max_devices_total": 2}, "slurm": {"partition": "gpu"}}},
            {"local": {"max_cpu_threads_total": 4}, "llm": {"model": "local-model", "per_run": {"max_requests": 50}}},
        )
        for sections in cases:
            with self.subTest(sections=sections):
                self.marker_path().write_text(yaml.safe_dump(dict(base, **sections)), encoding="utf-8")
                before = self.snapshot()
                result = self.cli("--check")
                self.assertTrue(result["resources_configured"])
                self.assertEqual(set(result["configured_sections"]), set(sections))
                self.assertEqual(self.cli()["changed"], [])
                self.assertEqual(self.snapshot(), before)

    def test_invalid_active_resources_are_rejected_without_writes(self):
        self.cli()
        base = self.marker()
        cases = (
            {"local": None}, {"local": {"cpu_thread": 4}},
            {"local": {"max_cpu_threads_total": True}},
            {"local": {"max_cpu_threads_total": -1}},
            {"local": {"max_ram_gib_total": float("inf")}},
            {"local": {"gpu": {"max_devices_total": 0, "allowed_devices": ["0"]}}},
            {"local": {"gpu": {"allowed_devices": [0]}}},
            {"local": {"gpu": {"allowed_devices": ["0", "0"]}}},
            {"execution": {"max_concurrent_jobs": 0}},
            {"execution": {"default_target": "remote"}},
            {"execution": {"allow_paid_compute": "no"}},
            {"remote": {"ssh_alias": "-oProxyCommand=command"}},
            {"remote": {"project_root": "/"}},
            {"remote": {"project_root": "/./"}},
            {"remote": {"project_root": "/work/../outside"}},
            {"remote": {"launcher": "slurm", "gpu": {"allowed_devices": ["0"]}}},
            {"remote": {"slurm": {"partition": "gpu"}}},
            {"llm": {"api_key": "not-a-real-key"}},
            {"llm": {"api_key_env": "invalid name"}},
            {"llm": {"per_request": {"max_output_tokens": -1}}},
            {"llm": {"per_run": {"max_total_tokens": 1.5}}},
            {"llm": {"retries": {"max_attempts_per_request": 0}}},
            {"llm": {"project_budget": {"max_tokens": 100}}},
            {"sync": {"allow_delete": "false"}},
            {"sync": {"data_upload": [{"source": "../secret", "destination": "/work/project"}]}},
            {"sync": {"result_download": {"include": [".records/"]}}},
            {"remote": {"project_root": "/work/project"},
             "sync": {"data_upload": [{"source": "data", "destination": "/elsewhere/data"}]}},
        )
        for sections in cases:
            with self.subTest(sections=sections):
                self.marker_path().write_text(yaml.safe_dump(dict(base, **sections)), encoding="utf-8")
                before = self.snapshot()
                self.cli("--check", code=1)
                self.cli("--enable", "rsrch-review", code=1)
                self.assertEqual(self.snapshot(), before)

    def test_unsafe_or_ambiguous_yaml_is_rejected_without_writes(self):
        self.cli()
        base = self.marker_path().read_text()
        for suffix in (
            "\nschema_version: 1\n",
            "\nlocal: &resources {max_cpu_threads_total: 4}\nremote: *resources\n",
            "\nextensions: !!python/object/apply:os.system ['false']\n",
            "\nextensions: {repeated: 1, repeated: 2}\n",
            "\n---\nsecond: document\n",
            "\nextensions: .nan\n",
            "\nextensions: {1: value}\n",
        ):
            with self.subTest(suffix=suffix):
                self.marker_path().write_text(base + suffix, encoding="utf-8")
                before = self.snapshot()
                self.cli("--check", code=1)
                self.assertEqual(self.snapshot(), before)

    def test_comments_and_crlf_survive_skill_addition(self):
        self.cli()
        text = self.marker_path().read_text().replace(
            "enabled_skills:\n- rsrch-record\n",
            "enabled_skills:  # keep skill explanation\n  - rsrch-record # keep item note\n",
        )
        text += "\nlocal: # keep local explanation\n  max_cpu_threads_total: 4 # shared\n"
        text = text.replace("\n", "\r\n")
        self.marker_path().write_bytes(text.encode())
        self.cli("--enable", "rsrch-review")
        updated = self.marker_path().read_bytes().decode()
        self.assertEqual(updated.replace('  - "rsrch-review"\r\n', ""), text)
        self.assertEqual(self.marker()["enabled_skills"], ["rsrch-record", "rsrch-review"])
        self.assertEqual(self.cli()["changed"], [])

    def test_flow_and_empty_skill_lists_can_be_updated_without_losing_comments(self):
        self.cli()
        base = self.marker()
        for sequence in ("[]", "[rsrch-record,]", "[rsrch-record # item\n]"):
            with self.subTest(sequence=sequence):
                config = {key: value for key, value in base.items() if key != "enabled_skills"}
                text = yaml.safe_dump(config) + f"enabled_skills: {sequence} # retain\n"
                self.marker_path().write_text(text)
                self.cli("--enable", "rsrch-review")
                self.assertIn("# retain", self.marker_path().read_text())
                self.assertIn("rsrch-review", self.marker()["enabled_skills"])

    def legacy(self, **changes):
        records = self.root / ".records"
        records.mkdir(exist_ok=True)
        marker = {
            "schema_version": 1, "project_type": "research",
            "enabled_skills": [], "created_at": "2020-01-01T00:00:00+00:00",
            "user_metadata": {"owner": "用户", "custom": [1, "two"]},
        }
        marker.update(changes)
        path = records / ".rsrch.json"
        raw = json.dumps(marker, ensure_ascii=False, indent=4).encode()
        path.write_bytes(raw)
        return marker, raw

    def test_legacy_migration_is_explicit_and_preserves_original_bytes(self):
        marker, raw = self.legacy()
        (self.root / ".records" / ".rsrch.json").chmod(0o600)
        before = self.snapshot()
        result = self.cli("--check")
        self.assertTrue(result["migration_required"])
        self.assertFalse(result["initialized"])
        self.cli(code=1)
        self.assertEqual(self.snapshot(), before)
        result = self.cli("--migrate-legacy")
        self.assertTrue(result["initialized"])
        self.assertFalse(result["migration_required"])
        self.assertEqual(self.marker(), marker)
        backup = self.root / ".records" / ".rsrch.json.bak"
        self.assertEqual(backup.read_bytes(), raw)
        self.assertEqual(stat.S_IMODE(backup.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.marker_path().stat().st_mode), 0o600)
        self.assertFalse((self.root / ".records" / ".rsrch.json").exists())
        before = self.snapshot()
        self.assertEqual(self.cli("--migrate-legacy")["changed"], [])
        self.assertEqual(self.snapshot(), before)

    def test_interrupted_migration_can_resume_without_rewriting_yaml(self):
        marker, raw = self.legacy()
        self.marker_path().write_text("# keep migration notes\n" + yaml.safe_dump(marker, allow_unicode=True))
        before = self.marker_path().read_bytes(), self.marker_path().stat().st_mtime_ns
        (self.root / ".records" / ".rsrch.json.bak").write_bytes(raw)
        self.cli(code=1)
        self.cli("--migrate-legacy")
        self.assertEqual((self.marker_path().read_bytes(), self.marker_path().stat().st_mtime_ns), before)

    def test_conflicting_configuration_or_backup_is_never_overwritten(self):
        marker, _ = self.legacy()
        backup = self.root / ".records" / ".rsrch.json.bak"
        backup.write_bytes(b"earlier backup")
        before = self.snapshot()
        self.cli("--migrate-legacy", code=1)
        self.assertEqual(self.snapshot(), before)
        self.marker_path().write_text(yaml.safe_dump(dict(marker, enabled_skills=["rsrch-record"])))
        before = self.snapshot()
        self.cli("--migrate-legacy", code=1)
        self.assertEqual(self.snapshot(), before)

    def test_root_configuration_symlink_is_never_followed(self):
        outside = self.root / "other.yaml"
        outside.write_text("preserve")
        self.marker_path().symlink_to(outside)
        before = self.snapshot()
        self.cli(code=1)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.root / ".records").exists())

    def test_missing_yaml_dependency_does_not_create_partial_initialization(self):
        result = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--project", str(self.root)],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("PyYAML", json.loads(result.stderr)["error"])
        self.assertEqual(list(self.root.iterdir()), [])

    def test_yaml_reader_errors_are_structured_and_preserve_the_file(self):
        self.cli()
        base = self.marker_path().read_text()
        for text in (base + "\nextensions: \x00\n", base + "\n# " + "x" * (1024 * 1024)):
            with self.subTest(kind="control character" if "\x00" in text else "oversize"):
                self.marker_path().write_text(text)
                before = self.snapshot()
                result = self.cli("--check", code=1)
                self.assertIn("RSRCH.yaml", result["error"])
                self.assertEqual(self.snapshot(), before)

    def test_plain_dates_model_names_and_large_token_counts_remain_plain_data(self):
        self.cli()
        text = self.marker_path().read_text()
        text += "\nextensions:\n  date: 2026-12-07\nllm:\n  model: off\n  per_run:\n    max_total_tokens: " + "1" + "0" * 400 + "\n"
        self.marker_path().write_text(text)
        self.cli("--enable", "rsrch-review")
        updated = self.marker_path().read_text()
        self.assertIn("model: off", updated)
        self.assertIn("date: 2026-12-07", updated)

    def test_unrecognized_root_metadata_is_preserved_and_reported(self):
        self.cli()
        text = self.marker_path().read_text() + "\ncustom_metadata: keep\nlocla: {max_cpu_threads_total: 4}\n"
        self.marker_path().write_text(text)
        result = self.cli("--check")
        self.assertEqual(result["unrecognized_fields"], ["custom_metadata", "locla"])
        self.assertFalse(result["resources_configured"])
        self.assertEqual(self.cli()["changed"], [])
        self.assertEqual(self.marker_path().read_text(), text)

    def test_standalone_record_operations_do_not_require_yaml(self):
        records = SCRIPT.parents[2] / "rsrch-record" / "scripts" / "records.py"
        self.cli()
        result = subprocess.run(
            [sys.executable, "-S", str(records), "--project", str(self.root), "check"],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)["records"], [])

    def test_legacy_migration_rejects_mixed_options_and_symlink_backup(self):
        self.legacy()
        before = self.snapshot()
        for args in (("--check",), ("--enable", "rsrch-review"), ("--max-worktrees", "2")):
            self.cli("--migrate-legacy", *args, code=1)
            self.assertEqual(self.snapshot(), before)
        backup = self.root / ".records" / ".rsrch.json.bak"
        target = self.root / "preserve-backup"
        target.write_text("unrelated")
        backup.symlink_to(target)
        before = self.snapshot()
        self.cli("--migrate-legacy", code=1)
        self.assertEqual(self.snapshot(), before)

    def test_config_file_permissions_survive_targeted_updates(self):
        self.cli()
        self.marker_path().chmod(0o640)
        self.cli("--enable", "rsrch-review")
        self.assertEqual(stat.S_IMODE(self.marker_path().stat().st_mode), 0o640)

    def test_unrepresentable_legacy_metadata_is_rejected_before_writing(self):
        self.legacy(user_metadata={"invalid_number": float("nan")})
        before = self.snapshot()
        self.cli("--migrate-legacy", code=1)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.marker_path().exists())

    def test_invalid_installed_template_does_not_leave_partial_setup(self):
        installed = self.root / "installed" / "rsrch-init"
        shutil.copytree(SCRIPT.parent.parent, installed, ignore=shutil.ignore_patterns("__pycache__"))
        (installed / "assets" / "RSRCH.yaml").write_text("not a mapping")
        before = self.snapshot()
        self.cli(script=installed / "scripts" / "init_research.py", code=1)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.root / ".records").exists())


if __name__ == "__main__":
    unittest.main()
