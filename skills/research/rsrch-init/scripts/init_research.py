#!/usr/bin/env python3
"""Initialize root RSRCH.yaml and preserve existing project instructions."""

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import stat
import sys

from research_context import (
    CONFIG_NAME, COMPUTE_SECTIONS, ContextError, atomic_write, digest, directory_lock,
    git, read_json, read_yaml, resolve_project, validate_project_config,
    validate_skills, validate_tree_policy, yaml_document, yaml_module,
)


BEGIN = "<!-- rsrch-init:begin -->"
END = "<!-- rsrch-init:end -->"
BLOCK = """<!-- rsrch-init:begin -->
## Research project workflow

This is a scientific research project. In a linked Git worktree, resolve the
primary working directory first; the research scripts do this automatically.
Read its root `RSRCH.yaml` as the single source of project configuration, including
enabled skills, Git-tree settings, compute resources, LLM budgets, and remote sync.
At the start of research work, try to load each enabled,
available skill using the current harness's normal skill-loading mechanism.

- Apply `rsrch-record`, when enabled, throughout research: directions, literature
  investigations, findings, reasoning, experiment plans, and result reports.
  Do not wait for an experiment or a separate request to record substantive work.
  Reserve findings for independent research investigations and theoretical reasoning.
  Keep experiment exploration, diagnostics and offline reanalysis in its existing
  exprep (Scientist-internal work in aisci), not separate findings.
  Skip routine port/path/startup fixes without scientific consequences; record
  consequential faults only where they affect the relevant experiment report.
- Write records to the primary project's `.records/`, including from worktrees.
  Do not create a second notebook or replace unsynchronized local records.
  Use the record tool's locked, hash-checked updates for shared documents.
  Preserve historical IDs, and never
  delete abandoned directions or their plans/reports; archive them together.
- When enabled, use rsrch-tree for direct/exp/explr branches and root .wt/
  workspaces. Main-branch commits and merges remain human-controlled.
  Autonomous explr work requires a separately approved, bounded direction brief;
  enabling a skill alone is not permission to launch agents or experiments.
- When explicitly enabled, use rsrch-aisci for local AI Scientist delegations.
  Only rsrch-aisci may configure ai_scientist, including its dedicated resources.
  Other skills preserve/check that section without filling or changing it.
  Do not start/resume a Scientist on skill restoration. Allocate an aisci main-ID
  report only after a complete exploration; rewrite the same report for that Scientist.
- Before ordinary experiments, read the active resource fields in `RSRCH.yaml`. All agents
  and worktrees share the project ceilings; task budgets may only narrow them.
  Commented/missing fields are unconfigured, not unlimited or automatic approval.
  Ask before using needed but unapproved resources, uploading sensitive data,
  installing dependencies, or incurring new costs. Configuration is not a sandbox.
  Scientist work instead uses ai_scientist.resources, not these ordinary ceilings.
- Keep local code and research records authoritative. Deploy fixed Git snapshots
  to separate remote run directories; transfer only approved data/results.
  Never mirror `.records/`, credentials, or `.wt/` to an execution node. Do not
  edit code remotely, sync-delete files, or relaunch a job after an SSH disconnect
  without explicit authorization and reconciliation of the existing run.
- Record the effective configuration/hash, code/data/environment versions, job ID,
  actual usage and artifacts. LLM budgets refer to experiment model calls, not
  the agent's own chat settings; count retries and distinguish estimates from usage.
- Respect explicit recording pauses, permissions, and Plan/read-only mode.
  Record meaningful scientific developments, not every tool call or trivial edit.
- Report unavailable enabled skills rather than claiming they were loaded.
  Do not install skills, run experiments, or change harness settings implicitly.

If initialization is incomplete, try `rsrch-init` to reconcile it. A saved marker
does not guarantee automatic activation in a harness that ignores these instructions.
<!-- rsrch-init:end -->"""
TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / CONFIG_NAME


class InitError(ValueError):
    pass


def regular_path(path, directory=False):
    if path.is_symlink():
        raise InitError(f"Refusing a symlink: {path}")
    if path.exists() and not (path.is_dir() if directory else path.is_file()):
        raise InitError(f"Unexpected file type: {path}")


def read_marker(path):
    """Read a legacy marker only for checking or explicit migration."""
    regular_path(path)
    if not path.exists():
        return None
    return validate_project_config(read_json(path))


def read_agents(path):
    regular_path(path)
    return path.read_bytes().decode("utf-8") if path.exists() else ""


def render_agents(text):
    newline = "\r\n" if "\r\n" in text else "\n"
    block = BLOCK.replace("\n", newline)
    if BEGIN not in text and END not in text:
        separator = "" if not text or text.endswith(newline * 2) else (
            newline if text.endswith(newline) else newline * 2
        )
        return text + separator + block + newline
    if text.count(BEGIN) != 1 or text.count(END) != 1:
        raise InitError("Malformed or multiple rsrch-init blocks in AGENTS.md")
    start, end = text.index(BEGIN), text.index(END) + len(END)
    if (
        end < start
        or (start and text[start - 1] != "\n")
        or (end < len(text) and text[end] not in "\r\n")
    ):
        raise InitError("Malformed rsrch-init block boundaries in AGENTS.md")
    return text[:start] + block + text[end:]


@contextmanager
def project_lock(directory):
    with directory_lock(directory):
        yield


def dump_mapping(value):
    return yaml_module().safe_dump(value, allow_unicode=True, sort_keys=False)


def render_config(config):
    template = TEMPLATE.read_text(encoding="utf-8")
    head, separator, optional = template.partition("# ── 项目信息")
    if not separator:
        raise InitError("The installed RSRCH.yaml template is incomplete")
    comments = head.split("schema_version:", 1)[0]
    rendered = comments + dump_mapping(config) + "\n" + separator + optional
    if validate_project_config(yaml_document(rendered)[0]) != config:
        raise InitError("Cannot represent all configuration fields losslessly in RSRCH.yaml")
    return rendered


def content_end(node):
    """Exclude trailing comments from block-collection end marks."""
    if isinstance(node.value, list) and node.value and not node.flow_style:
        child = node.value[-1]
        return content_end(child[1] if isinstance(child, tuple) else child)
    return node.end_mark.index


def after_line(text, end):
    if end and text[end - 1] == "\n":
        return end
    newline = text.find("\n", end)
    return len(text) if newline < 0 else newline + 1


def set_yaml_field(text, path, value):
    """Change only a managed scalar/addition; retain unrelated text and comments."""
    _, node = yaml_document(text)
    for index, key in enumerate(path):
        found = next(((k, v) for k, v in node.value if k.value == key), None)
        if found:
            if index < len(path) - 1:
                node = found[1]
                continue
            start, end = found[1].start_mark.index, found[1].end_mark.index
            # Only existing scalar fields reach this branch.
            return text[:start] + json.dumps(value, ensure_ascii=False) + text[end:]
        addition = value
        for child in reversed(path[index + 1:]):
            addition = {child: addition}
        if node.flow_style:
            field = json.dumps(key) + ": " + json.dumps(addition, ensure_ascii=False)
            position = node.value[-1][1].end_mark.index if node.value else node.start_mark.index + 1
            return text[:position] + (", " if node.value else "") + field + text[position:]
        newline = "\r\n" if "\r\n" in text else "\n"
        indentation = node.value[0][0].start_mark.column
        block = "".join(
            " " * indentation + line + newline
            for line in dump_mapping({key: addition}).splitlines()
        )
        position = after_line(text, content_end(node))
        prefix = "" if not position or text[position - 1] == "\n" else newline
        return text[:position] + prefix + block + text[position:]
    raise InitError("Empty configuration field path")


def append_enabled_skill(text, name):
    _, root = yaml_document(text)
    sequence = next(value for key, value in root.value if key.value == "enabled_skills")
    quoted = json.dumps(name)
    if sequence.flow_style:
        position = sequence.value[-1].end_mark.index if sequence.value else sequence.start_mark.index + 1
        return text[:position] + (", " if sequence.value else "") + quoted + text[position:]
    newline = "\r\n" if "\r\n" in text else "\n"
    position = after_line(text, sequence.value[-1].end_mark.index)
    indentation = sequence.value[0].start_mark.column - 2
    prefix = "" if position and text[position - 1] == "\n" else newline
    return text[:position] + prefix + " " * indentation + "- " + quoted + newline + text[position:]


def update_config_text(text, before, after):
    for name in after["enabled_skills"]:
        if name not in before["enabled_skills"]:
            text = append_enabled_skill(text, name)
    if after.get("research_tree") != before.get("research_tree"):
        if "research_tree" not in before:
            text = set_yaml_field(text, ("research_tree",), after["research_tree"])
        else:
            for key, value in after["research_tree"].items():
                if value != before["research_tree"].get(key):
                    text = set_yaml_field(text, ("research_tree", key), value)
    if validate_project_config(yaml_document(text)[0]) != after:
        raise InitError("Configuration edit changed unexpected fields; preserve the file and edit explicitly")
    return text


def inspect_state(root):
    records = root / ".records"
    regular_path(records, directory=True)
    regular_path(records / "archived", directory=True)
    regular_path(root / CONFIG_NAME)
    marker = validate_project_config(read_yaml(root / CONFIG_NAME)) if (root / CONFIG_NAME).exists() else None
    legacy = read_marker(records / ".rsrch.json")
    if marker is not None and legacy is not None and marker != legacy:
        raise InitError("RSRCH.yaml and legacy marker conflict; reconcile explicitly without overwriting either file")
    text = read_agents(root / "AGENTS.md")
    rendered = render_agents(text)
    return marker if marker is not None else legacy, text, rendered


def status(root, marker, text, rendered):
    managed = BEGIN in text and text == rendered
    archive = (root / ".records" / "archived").is_dir()
    legacy = (root / ".records" / ".rsrch.json").exists()
    configured = (root / CONFIG_NAME).is_file()
    sections = [key for key in COMPUTE_SECTIONS if marker and key in marker] if configured else []
    return {
        "project": str(root),
        "research": marker is not None,
        "initialized": marker is not None and configured and not legacy and managed and archive,
        "configuration": CONFIG_NAME if configured else None,
        "migration_required": legacy,
        "configured_sections": sections,
        "unrecognized_fields": sorted(set(marker or {}) - {
            "schema_version", "project_type", "created_at", "enabled_skills",
            "research_tree", "project", "extensions", "ai_scientist", *COMPUTE_SECTIONS,
        }),
        "resources_configured": any(marker.get(key) for key in ("local", "remote", "llm")) if configured else False,
        "configuration_sha256": digest((root / CONFIG_NAME).read_bytes()) if configured else None,
        "managed_instructions": managed,
        "archive_directory": archive,
        "enabled_skills": marker["enabled_skills"] if marker is not None else [],
    }


def configured_tree(root, marker, skills, options):
    policy = dict((marker or {}).get("research_tree") or {})
    if options and "rsrch-tree" not in skills:
        raise InitError("Enable rsrch-tree explicitly before configuring it")
    if "rsrch-tree" in skills:
        policy = {"worktree_dir": ".wt", "max_worktrees": 2, "auto_cleanup": True, **policy}
        policy.update(options)
        validate_tree_policy(policy)
        if Path(git(root, "rev-parse", "--show-toplevel").stdout.strip()).resolve() != root:
            raise InitError("Research trees require an explicit Git checkout root")
        git(root, "check-ref-format", "refs/heads/" + policy["primary_branch"])
        git(root, "show-ref", "--verify", "refs/heads/" + policy["primary_branch"])
    return policy or None


def migrate_marker(root, marker, changed):
    legacy = root / ".records" / ".rsrch.json"
    backup = legacy.with_suffix(".json.bak")
    regular_path(backup)
    raw = legacy.read_bytes()
    if validate_project_config(json.loads(raw.decode("utf-8"))) != marker:
        raise InitError("Legacy configuration changed during migration; reread before retrying")
    if backup.exists() and backup.read_bytes() != raw:
        raise InitError("Legacy backup already exists with different content; refusing to overwrite it")
    if not (root / CONFIG_NAME).exists():
        atomic_write(root / CONFIG_NAME, render_config(marker), mode=stat.S_IMODE(legacy.stat().st_mode))
        changed.append(CONFIG_NAME)
    # An interrupted migration can resume if both configuration values still agree.
    if not backup.exists():
        os.link(legacy, backup)  # Exclusive publication preserves the original bytes/mode.
    if legacy.read_bytes() != raw or backup.read_bytes() != raw:
        raise InitError("Legacy configuration changed during migration; retain both files and reconcile")
    legacy.unlink()
    changed.append(".records/.rsrch.json -> .records/.rsrch.json.bak")


def initialize(root, enabled=(), check=False, tree_options=None, migrate_legacy=False):
    validate_skills(list(enabled))
    tree_options = tree_options or {}
    if migrate_legacy and (enabled or tree_options or check):
        raise InitError("--migrate-legacy must be used separately from --check or configuration changes")
    marker, text, rendered = inspect_state(root)
    if check:
        if not (root / ".records").exists():
            return status(root, marker, text, rendered)
        with project_lock(root / ".records"):
            return status(root, *inspect_state(root))
    legacy = root / ".records" / ".rsrch.json"
    if legacy.exists() and not migrate_legacy:
        raise InitError("Legacy configuration found; review it and pass --migrate-legacy explicitly")
    if migrate_legacy and not legacy.exists() and not (root / CONFIG_NAME).exists():
        raise InitError("No legacy configuration to migrate")
    yaml_module()  # Check the dependency and installed template before any writes.
    validate_project_config(yaml_document(TEMPLATE.read_text(encoding="utf-8"))[0])
    skills = list(marker["enabled_skills"]) if marker else ["rsrch-record"]
    skills.extend(name for name in enabled if name not in skills)
    configured_tree(root, marker, skills, tree_options)  # Preflight before creating paths.
    records = root / ".records"
    records.mkdir(exist_ok=True)
    with project_lock(records):
        marker, text, rendered = inspect_state(root)
        changed = []
        if legacy.exists():
            if not migrate_legacy:
                raise InitError("Legacy configuration appeared; migrate it explicitly")
            migrate_marker(root, marker, changed)
        fresh = marker is None
        if fresh:
            marker = {
                "schema_version": 1,
                "project_type": "research",
                "enabled_skills": ["rsrch-record"],
                "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
        before = marker
        marker = dict(marker)
        skills = list(marker["enabled_skills"])
        for name in enabled:
            if name not in skills:
                skills.append(name)
        policy = configured_tree(root, marker, skills, tree_options)
        marker["enabled_skills"] = skills
        if policy is not None:
            marker["research_tree"] = policy
        original = (root / CONFIG_NAME).read_bytes().decode("utf-8") if not fresh else render_config(before)
        updated = update_config_text(original, before, marker)
        if fresh or updated != original:
            atomic_write(root / CONFIG_NAME, updated)
            changed.append(CONFIG_NAME)
        if text != rendered:
            atomic_write(root / "AGENTS.md", rendered)
            changed.append("AGENTS.md")
        if not (records / "archived").exists():
            (records / "archived").mkdir()
            changed.append(".records/archived/")
        result = status(root, marker, rendered, rendered)
        result["changed"] = changed
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, help="Explicit research project root")
    parser.add_argument("--enable", action="append", default=[], help="Enable an approved research skill")
    parser.add_argument("--primary-branch", help="User-confirmed human-controlled branch for rsrch-tree")
    parser.add_argument("--max-worktrees", type=int, help="Maximum live workspaces under .wt/")
    cleanup = parser.add_mutually_exclusive_group()
    cleanup.add_argument("--auto-cleanup", action="store_true", dest="auto_cleanup", default=None)
    cleanup.add_argument("--no-auto-cleanup", action="store_false", dest="auto_cleanup")
    parser.add_argument("--check", action="store_true", help="Inspect without writing")
    parser.add_argument("--migrate-legacy", action="store_true", help="Explicitly migrate .records/.rsrch.json to RSRCH.yaml and retain a .json.bak")
    args = parser.parse_args()
    try:
        root = resolve_project(args.project)
        options = {key: value for key, value in {
            "primary_branch": args.primary_branch, "max_worktrees": args.max_worktrees,
            "auto_cleanup": args.auto_cleanup,
        }.items() if value is not None}
        if args.check and (args.enable or options):
            raise InitError("--check cannot be combined with configuration changes")
        print(json.dumps(initialize(root, args.enable, args.check, options, args.migrate_legacy), ensure_ascii=False, indent=2))
        return 0
    except (InitError, ContextError, OSError, UnicodeError, ValueError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
