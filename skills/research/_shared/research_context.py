"""Standalone research helpers; distribute with sync_context.py, not sibling imports."""

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile

try:
    import fcntl
except ImportError:
    fcntl = None


class ContextError(ValueError):
    pass


def git(root, *args, check=True):
    result = subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True,
    )
    if check and result.returncode:
        raise ContextError(result.stderr.strip() or f"Git failed: {args[0]}")
    return result


def resolve_project(value):
    """Redirect linked checkouts, but preserve non-Git and nested project boundaries."""
    root = Path(value).expanduser().resolve()
    if not root.is_dir():
        raise ContextError(f"Project directory does not exist: {root}")
    if not (root / ".git").is_file():
        return root
    own = git(root, "rev-parse", "--absolute-git-dir").stdout.strip()
    common = git(root, "rev-parse", "--git-common-dir").stdout.strip()
    if Path(own).resolve() == (root / common).resolve():
        return root  # A submodule or a checkout with a separate Git directory.
    entries = git(root, "worktree", "list", "--porcelain", "-z").stdout.split("\0")
    if not entries or not entries[0].startswith("worktree "):
        raise ContextError("Cannot resolve the primary working directory")
    primary = Path(entries[0][9:]).resolve()
    if "bare" in entries[:entries.index("") if "" in entries else len(entries)]:
        raise ContextError("A bare repository has no central research working directory")
    if primary != root:
        local = root / ".records"
        if local.is_symlink():
            raise ContextError(f"Refusing a symlink: {local}")
        changes = git(
            root, "status", "--porcelain", "--untracked-files=all",
            "--ignored=matching", "--", ".records",
        ).stdout
        if changes:
            raise ContextError(
                f"Unsynchronized worktree records at {local}; inspect/import explicitly "
                "before using the central notebook"
            )
    if not primary.is_dir():
        raise ContextError(f"Primary working directory is unavailable: {primary}")
    return primary


@contextmanager
def directory_lock(directory, create=False):
    if fcntl is None:
        raise ContextError("Unix flock support is required")
    if directory.is_symlink():
        raise ContextError(f"Refusing a symlink: {directory}")
    if create:
        directory.mkdir(exist_ok=True)
    if not directory.exists():
        yield
        return
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(directory, flags)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def atomic_write(path, text):
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ContextError(f"Refusing an unsafe file: {path}")
    mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o644
    fd, temporary = tempfile.mkstemp(prefix=".rsrch-", dir=path.parent)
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


def read_json(path):
    if path.is_symlink():
        raise ContextError(f"Refusing a symlink: {path}")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, UnicodeError) as error:
        raise ContextError(f"Invalid JSON at {path}: {error}") from error
    if not isinstance(value, dict):
        raise ContextError(f"Expected a JSON object: {path}")
    return value


def tree_state(root):
    path = root / ".records" / ".tree.json"
    if not path.exists() and not path.is_symlink():
        return {"schema_version": 1, "nodes": {}}
    state = read_json(path)
    if (
        type(state.get("schema_version")) is not int or state["schema_version"] != 1
        or not isinstance(state.get("nodes"), dict)
    ):
        raise ContextError(f"Incompatible research tree: {path}")
    for branch, node in state["nodes"].items():
        if (
            not isinstance(node, dict) or node.get("branch") != branch
            or node.get("kind") not in ("direct", "exp", "explr")
            or node.get("status") not in ("active", "completed")
            or not isinstance(node.get("runs"), list)
            or type(node.get("direction")) is not int or node["direction"] < 1
            or not isinstance(node.get("base_commit"), str)
            or not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", node["base_commit"])
            or (node["kind"] == "exp" and (type(node.get("sub")) is not int or node["sub"] < 1))
            or (node["kind"] != "exp" and node.get("sub") is not None)
        ):
            raise ContextError(f"Malformed tree node: {branch}")
        if node["kind"] == "explr":
            brief = node.get("brief")
            if (
                not isinstance(brief, dict)
                or any(type(brief.get(k)) is not int or brief[k] < 1 for k in (
                    "max_experiments", "max_minutes", "max_runs_per_experiment",
                ))
            ):
                raise ContextError(f"Malformed researcher contract: {branch}")
            try:
                deadline = datetime.fromisoformat(node["deadline"])
                if deadline.tzinfo is None:
                    raise ValueError("Missing timezone")
            except (KeyError, TypeError, ValueError) as error:
                raise ContextError(f"Malformed researcher deadline: {branch}") from error
        for run in node["runs"]:
            if (
                not isinstance(run, dict) or not isinstance(run.get("id"), str)
                or run.get("status") not in ("running", "finished", "failed", "cancelled")
                or type(run.get("sub")) is not int or run["sub"] < 1
            ):
                raise ContextError(f"Malformed run registration: {branch}")
    return state


def validate_tree_policy(policy):
    if (
        not isinstance(policy, dict)
        or not isinstance(policy.get("primary_branch"), str)
        or not policy["primary_branch"]
        or policy.get("worktree_dir") != ".wt"
        or type(policy.get("max_worktrees")) is not int or policy["max_worktrees"] < 1
        or type(policy.get("auto_cleanup")) is not bool
    ):
        raise ContextError("Invalid research_tree configuration; confirm it with rsrch-init")
    return policy


def tree_policy(root):
    marker = read_json(root / ".records" / ".rsrch.json")
    if (
        type(marker.get("schema_version")) is not int or marker["schema_version"] != 1
        or marker.get("project_type") != "research"
        or not isinstance(marker.get("enabled_skills"), list)
        or "rsrch-tree" not in marker["enabled_skills"]
    ):
        raise ContextError("Enable rsrch-tree through rsrch-init after user confirmation")
    return validate_tree_policy(marker.get("research_tree"))


def metadata(text, key):
    """Read tool-generated JSON-compatible YAML values and simple legacy tags."""
    text = text.replace("\r\n", "\n")
    if not text.startswith("---\n") or "\n---\n" not in text[4:]:
        return None
    header = text[4:].split("\n---\n", 1)[0]
    match = re.search(rf"^{re.escape(key)}:[ \t]*(.*)$", header, re.MULTILINE)
    if match is None:
        return None
    raw = match[1].strip()
    try:
        return json.loads(raw)
    except ValueError:
        if key == "tags":
            if raw.startswith("[") and raw.endswith("]"):
                return [s.strip().strip("\"'") for s in raw[1:-1].split(",") if s.strip()]
            if not raw:
                rest = header[match.end():]
                block = re.match(r"\n((?:[ \t]+[^\n]*(?:\n|$))*)", rest)
                return re.findall(
                    r"^[ \t]+-[ \t]+['\"]?([a-z0-9-]+)['\"]?[ \t]*$",
                    block[1] if block else "", re.MULTILINE,
                )
            raise ContextError("Use an inline or block list for record tags")
        return raw.strip("\"'")


def researcher_for(root, source_branch):
    nodes = tree_state(root)["nodes"]
    node = nodes.get(source_branch)
    branch = node.get("researcher") if node else None
    if source_branch and source_branch.startswith("explr/"):
        branch = source_branch
        if nodes and node is None:
            raise ContextError("Register this explr branch with rsrch-tree first")
    if branch and branch in nodes:
        owner = nodes[branch]
        if owner.get("kind") != "explr":
            raise ContextError("Researcher must resolve to an explr node")
        return branch, owner
    return branch, None


def check_researcher_budget(owner, direction, plans):
    if owner["status"] != "active" or owner["direction"] != direction:
        raise ContextError("Researcher is closed or belongs to another direction")
    brief = owner["brief"]
    deadline = datetime.fromisoformat(owner["deadline"])
    if datetime.now(timezone.utc) >= deadline:
        raise ContextError("Researcher time budget has expired")
    if len(plans) >= brief["max_experiments"]:
        raise ContextError("Researcher experiment budget is exhausted")


def digest(data):
    return hashlib.sha256(data).hexdigest()
