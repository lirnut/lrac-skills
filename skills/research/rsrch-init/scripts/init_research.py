#!/usr/bin/env python3
"""Persist research context without replacing existing project instructions."""

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile

try:
    import fcntl
except ImportError:
    fcntl = None


BEGIN = "<!-- rsrch-init:begin -->"
END = "<!-- rsrch-init:end -->"
BLOCK = """<!-- rsrch-init:begin -->
## Research project workflow

This is a scientific research project. Read `.records/.rsrch.json` for the
enabled research skills. At the start of research work, try to load each enabled,
available skill using the current harness's normal skill-loading mechanism.

- Apply `rsrch-record`, when enabled, throughout research: directions, literature
  investigations, findings, reasoning, experiment plans, and result reports.
  Do not wait for an experiment or a separate request to record substantive work.
- Keep records in this project's `.records/`, preserve historical IDs, and never
  delete abandoned directions or their plans/reports; archive them together.
- Respect explicit recording pauses, permissions, and Plan/read-only mode.
  Record meaningful scientific developments, not every tool call or trivial edit.
- Report unavailable enabled skills rather than claiming they were loaded.
  Do not install skills, run experiments, or change harness settings implicitly.

If initialization is incomplete, try `rsrch-init` to reconcile it. A saved marker
does not guarantee automatic activation in a harness that ignores these instructions.
<!-- rsrch-init:end -->"""
SKILL_NAME = re.compile(r"rsrch-[a-z0-9]+(?:-[a-z0-9]+)*")


class InitError(ValueError):
    pass


def validate_skills(skills):
    if not isinstance(skills, list):
        raise InitError("enabled_skills must be a list")
    for name in skills:
        if (
            not isinstance(name, str)
            or not SKILL_NAME.fullmatch(name)
            or len(name) > 64
            or name == "rsrch-init"
        ):
            raise InitError(f"Invalid enabled research skill: {name!r}")
    if len(skills) != len(set(skills)):
        raise InitError("enabled_skills must not contain duplicates")


def regular_path(path, directory=False):
    if path.is_symlink():
        raise InitError(f"Refusing a symlink: {path}")
    if path.exists() and not (path.is_dir() if directory else path.is_file()):
        raise InitError(f"Unexpected file type: {path}")


def read_marker(path):
    regular_path(path)
    if not path.exists():
        return None
    try:
        marker = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, UnicodeError) as exc:
        raise InitError(f"Invalid research marker: {path}: {exc}") from exc
    if (
        not isinstance(marker, dict)
        or type(marker.get("schema_version")) is not int
        or marker["schema_version"] != 1
        or marker.get("project_type") != "research"
        or not isinstance(marker.get("created_at"), str)
        or not marker["created_at"]
    ):
        raise InitError(f"Incompatible research marker: {path}")
    validate_skills(marker.get("enabled_skills"))
    return marker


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
    if fcntl is None:
        raise InitError("Unix flock support is required")
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(directory, flags)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def atomic_write(path, text):
    """Replace only a preflighted marker or managed instructions file."""
    mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o644
    fd, temporary = tempfile.mkstemp(prefix=".rsrch-init-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
            os.fchmod(stream.fileno(), mode)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def inspect_state(root):
    records = root / ".records"
    regular_path(records, directory=True)
    regular_path(records / "archived", directory=True)
    marker = read_marker(records / ".rsrch.json")
    text = read_agents(root / "AGENTS.md")
    rendered = render_agents(text)
    return marker, text, rendered


def status(root, marker, text, rendered):
    managed = BEGIN in text and text == rendered
    archive = (root / ".records" / "archived").is_dir()
    return {
        "project": str(root),
        "research": marker is not None,
        "initialized": marker is not None and managed and archive,
        "managed_instructions": managed,
        "archive_directory": archive,
        "enabled_skills": marker["enabled_skills"] if marker is not None else [],
    }


def initialize(root, enabled=(), check=False):
    validate_skills(list(enabled))
    marker, text, rendered = inspect_state(root)
    if check:
        if not (root / ".records").exists():
            return status(root, marker, text, rendered)
        with project_lock(root / ".records"):
            return status(root, *inspect_state(root))
    records = root / ".records"
    records.mkdir(exist_ok=True)
    with project_lock(records):
        marker, text, rendered = inspect_state(root)
        changed = []
        fresh = marker is None
        if fresh:
            marker = {
                "schema_version": 1,
                "project_type": "research",
                "enabled_skills": ["rsrch-record"],
                "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
        skills = list(marker["enabled_skills"])
        for name in enabled:
            if name not in skills:
                skills.append(name)
        if fresh or skills != marker["enabled_skills"]:
            marker["enabled_skills"] = skills
            atomic_write(
                records / ".rsrch.json",
                json.dumps(marker, ensure_ascii=False, indent=2) + "\n",
            )
            changed.append(".records/.rsrch.json")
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
    parser.add_argument("--check", action="store_true", help="Inspect without writing")
    args = parser.parse_args()
    try:
        root = Path(args.project).expanduser().resolve()
        if not root.is_dir():
            raise InitError(f"Project directory does not exist: {root}")
        if args.check and args.enable:
            raise InitError("--check cannot be combined with --enable")
        print(json.dumps(initialize(root, args.enable, args.check), ensure_ascii=False, indent=2))
        return 0
    except (InitError, OSError, UnicodeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
