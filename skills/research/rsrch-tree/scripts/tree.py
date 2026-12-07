#!/usr/bin/env python3
"""Manage Git-backed research nodes; never launch agents or modify the primary branch."""

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sys

from research_context import (
    CONFIG_NAME, COMPUTE_SECTIONS, ContextError, atomic_write, check_researcher_budget,
    digest, directory_lock, git, metadata, read_json, resolve_project, tree_policy,
    tree_state, validate_project_config, yaml_document,
)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def positive(value):
    if not re.fullmatch(r"[0-9]+", value) or int(value) < 1:
        raise argparse.ArgumentTypeError("Use a positive integer")
    return int(value)


def slug(value):
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value) or len(value) > 48:
        raise ContextError("Use a lowercase hyphenated slug of at most 48 characters")
    return value


def worktrees(root):
    result = []
    for block in git(root, "worktree", "list", "--porcelain", "-z").stdout.split("\0\0"):
        fields = block.strip("\0").split("\0")
        if fields and fields[0].startswith("worktree "):
            item = {"path": fields[0][9:]}
            for field in fields[1:]:
                key, _, value = field.partition(" ")
                item[key] = value
            result.append(item)
    return result


def revision(root, ref):
    return git(root, "rev-parse", "--verify", ref + "^{commit}").stdout.strip()


def snapshot(root, ref, commit):
    current = git(root, "show-ref", "--verify", "--hash", ref, check=False)
    if current.returncode == 0:
        if current.stdout.strip() != commit:
            raise ContextError(f"Refusing to replace an immutable snapshot: {ref}")
        return
    git(root, "update-ref", ref, commit, "0" * len(commit))


def save(root, state):
    atomic_write(root / ".records" / ".tree.json", json.dumps(state, ensure_ascii=False, indent=2) + "\n")


def find_record(root, kind, direction, sub=None):
    matches = []
    pattern = re.compile(r"^([0-9]+)-(?:([0-9]+)-)?(direct|finding|exp|exprep)-.+\.md$")
    for path in (root / ".records").glob("*.md"):
        match = pattern.fullmatch(path.name)
        if match:
            main, child, record_kind = match.groups()
            if (record_kind, int(main), int(child) if child else None) == (kind, direction, sub):
                if path.is_symlink():
                    raise ContextError(f"Refusing a symlink: {path}")
                matches.append(path)
    if len(matches) != 1:
        raise ContextError(f"Require exactly one active {kind} record for {direction}/{sub}")
    return matches[0]


def experiment_plans(root, branch, autonomous=True):
    result = []
    for path in (root / ".records").glob("*.md"):
        if re.fullmatch(r"[0-9]+-[0-9]+-exp-.+\.md", path.name):
            if path.is_symlink():
                raise ContextError(f"Refusing a symlink: {path}")
            key = "researcher_branch" if autonomous else "source_branch"
            if metadata(path.read_text(encoding="utf-8"), key) == branch:
                result.append(path)
    return result


def brief_from(path):
    brief = read_json(Path(path).expanduser())
    for key in ("goal", "evaluation", "resource_budget", "stop_when"):
        if not isinstance(brief.get(key), str) or not brief[key].strip():
            raise ContextError(f"Researcher brief requires a nonempty {key}")
    paths = brief.get("allowed_paths")
    if not isinstance(paths, list) or not paths:
        raise ContextError("Researcher brief requires allowed_paths")
    for item in paths:
        if (
            not isinstance(item, str) or not item or Path(item).is_absolute()
            or not Path(item).parts or ".." in Path(item).parts
            or Path(item).parts[0] in (".git", ".wt", ".records", CONFIG_NAME)
        ):
            raise ContextError("allowed_paths must be project-relative code paths, not central config or Git/record internals")
    brief.setdefault("max_runs_per_experiment", 2)
    for key in ("max_experiments", "max_minutes", "max_runs_per_experiment"):
        if type(brief.get(key)) is not int or brief[key] < 1:
            raise ContextError(f"Researcher brief requires a positive integer {key}")
    return brief


def workspace_path(root, node):
    path = root / ".wt" / node["branch"].replace("/", "-")
    if node.get("worktree") != str(path.relative_to(root)):
        raise ContextError("Unexpected managed workspace path")
    if (root / ".wt").is_symlink() or path.is_symlink():
        raise ContextError("Refusing a symlinked workspace")
    return path


def checked_workspace(root, node):
    if node.get("worktree") is None:
        return None
    path = workspace_path(root, node)
    matches = [item for item in worktrees(root) if Path(item["path"]).resolve() == path]
    if not matches:
        if path.exists():
            raise ContextError(f"Unregistered contents at {path}; do not remove automatically")
        return None
    if matches[0].get("branch") != "refs/heads/" + node["branch"]:
        raise ContextError(f"Workspace ownership changed: {path}")
    if "locked" in matches[0] or "prunable" in matches[0]:
        raise ContextError(f"Workspace is locked or unavailable: {path}")
    return path


def prepare_workspace(root, policy, branch):
    folder = root / ".wt"
    if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
        raise ContextError("Refusing an unsafe .wt directory")
    if git(root, "ls-files", "--", ".wt").stdout:
        raise ContextError("Tracked .wt contents must be repaired explicitly before creating workspaces")
    occupied = [
        item for item in worktrees(root)
        if Path(item["path"]).resolve().is_relative_to(folder)
    ]
    if len(occupied) >= policy["max_worktrees"]:
        raise ContextError("Live worktree limit reached; retire an idle workspace first")
    target = folder / branch.replace("/", "-")
    if target.exists() or target.is_symlink():
        raise ContextError(f"Workspace already exists: {target}")
    if git(root, "check-ignore", "--quiet", "--no-index", ".wt/", check=False).returncode:
        exclude = Path(git(root, "rev-parse", "--git-path", "info/exclude").stdout.strip())
        if not exclude.is_absolute():
            exclude = root / exclude
        if exclude.parent.is_symlink() or exclude.is_symlink():
            raise ContextError("Refusing a symlinked Git exclude file")
        previous = exclude.read_text(encoding="utf-8") if exclude.exists() else ""
        atomic_write(exclude, previous + ("" if not previous or previous.endswith("\n") else "\n") + "/.wt/\n")
    return target


def create(root, state, policy, args):
    name = slug(args.slug)
    find_record(root, "direct", args.direction)
    parent = None
    if args.kind != "direct":
        if not args.parent or args.base:
            raise ContextError("A child requires --parent and inherits its exact commit, not --base")
        parent = state["nodes"].get(args.parent)
        if not parent or parent["direction"] != args.direction:
            raise ContextError("Choose a registered parent in the same direction")
        if args.kind == "explr" and (parent["kind"] != "direct" or parent["status"] != "active"):
            raise ContextError("An explr researcher must start from an active direct node")
        if parent["status"] != "active" and parent["kind"] != "exp":
            raise ContextError("Cannot branch from a closed researcher/direction")
        if parent["status"] == "completed" and not parent.get("branch_pruned"):
            if revision(root, "refs/heads/" + args.parent) != parent["snapshot_commit"]:
                raise ContextError("Closed experiment branch changed after its snapshot")
    elif args.parent or args.sub or args.brief:
        raise ContextError("A direct node does not take a parent, experiment sub-ID or brief")
    if args.kind == "exp":
        if not args.sub or args.brief:
            raise ContextError("An exp branch requires --sub and does not take a researcher brief")
        plan = find_record(root, "exp", args.direction, args.sub)
        if any(n["kind"] == "exp" and (n["direction"], n["sub"]) == (args.direction, args.sub) for n in state["nodes"].values()):
            raise ContextError("This experiment already owns a code branch")
        branch = f"exp/{args.direction:03d}/{args.sub:03d}-{name}"
    elif args.kind == "explr":
        if args.sub or not args.brief:
            raise ContextError("An explr researcher requires an approved --brief, not --sub")
        branch = f"explr/{args.direction:03d}/{name}"
    else:
        if any(n["kind"] == "direct" and n["direction"] == args.direction for n in state["nodes"].values()):
            raise ContextError("This direction already owns a direct branch")
        branch = f"direct/{args.direction:03d}-{name}"
    if branch in state["nodes"] or git(root, "show-ref", "--verify", "refs/heads/" + branch, check=False).returncode == 0:
        raise ContextError(f"Branch already exists: {branch}")
    researcher = args.parent if parent and parent["kind"] == "explr" else parent.get("researcher") if parent else None
    if researcher:
        owner = state["nodes"][researcher]
        check_researcher_budget(owner, args.direction, [])  # Allocation is enforced by records.py.
        if metadata(plan.read_text(encoding="utf-8"), "researcher_branch") != researcher:
            raise ContextError("Create this experiment plan with the owning researcher as its source")
    elif args.kind == "exp" and metadata(plan.read_text(encoding="utf-8"), "researcher_branch"):
        raise ContextError("Keep an autonomous experiment under its owning researcher")
    parent_ref = parent["snapshot_ref"] if parent and parent["status"] == "completed" else "refs/heads/" + args.parent if parent else None
    base = revision(root, parent_ref or args.base or "refs/heads/" + policy["primary_branch"])
    node = {
        "branch": branch, "kind": args.kind, "direction": args.direction, "sub": args.sub,
        "parent": args.parent, "base_commit": base, "researcher": researcher,
        "status": "active", "created_at": now(), "runs": [], "worktree": None,
    }
    if args.kind == "explr":
        node["brief"] = brief_from(args.brief)
        node["deadline"] = (datetime.now(timezone.utc) + timedelta(minutes=node["brief"]["max_minutes"])).isoformat(timespec="seconds")
    path = None if args.no_worktree else prepare_workspace(root, policy, branch)
    if path:
        git(root, "worktree", "add", "--no-track", "-b", branch, str(path), base)
        node["worktree"] = str(path.relative_to(root))
    else:
        git(root, "branch", "--no-track", branch, base)
    state["nodes"][branch] = node
    save(root, state)
    return node


def node_for(state, branch):
    if branch not in state["nodes"]:
        raise ContextError("Select a registered research branch")
    return state["nodes"][branch]


def require_idle(node, confirmed):
    if not confirmed:
        raise ContextError("Verify external agents/processes have stopped, then pass --idle-confirmed")
    if any(run.get("status") == "running" for run in node["runs"]):
        raise ContextError("Registered runs are still active; record their actual termination first")


def cleanup(root, state, node, confirmed):
    require_idle(node, confirmed)
    if node["status"] != "completed":
        raise ContextError("Only completed nodes can be cleaned automatically")
    if not node.get("branch_pruned") and revision(root, "refs/heads/" + node["branch"]) != node["snapshot_commit"]:
        raise ContextError("Closed branch changed after its snapshot; inspect before cleanup")
    path = checked_workspace(root, node)
    if path:
        if Path.cwd().resolve().is_relative_to(path):
            raise ContextError("Leave this workspace and stop its worker before reclaiming it")
        changes = git(path, "status", "--porcelain", "--untracked-files=all", "--ignored=matching").stdout
        if changes:
            raise ContextError(f"Workspace contains tracked, untracked or ignored changes: {path}")
        git(root, "worktree", "remove", str(path))  # No --force, stash, reset or broad deletion.
    node["worktree"] = None
    save(root, state)
    return {"branch": node["branch"], "cleanup": "complete"}


def complete(root, state, policy, args):
    node = node_for(state, args.branch)
    require_idle(node, args.idle_confirmed)
    if any(n["parent"] == args.branch and n["status"] == "active" for n in state["nodes"].values()):
        raise ContextError("Complete active children before closing this node")
    if node["kind"] == "exp":
        find_record(root, "exprep", node["direction"], node["sub"])
    if node["kind"] in ("direct", "explr"):
        for plan in experiment_plans(root, args.branch, autonomous=node["kind"] == "explr"):
            sub = int(plan.name.split("-")[1])
            find_record(root, "exprep", node["direction"], sub)
    tip = revision(root, "refs/heads/" + args.branch)
    ref = "refs/tags/rsrch/snapshots/" + args.branch
    snapshot(root, ref, tip)
    node.update(status="completed", snapshot_commit=tip, snapshot_ref=ref)
    node.setdefault("completed_at", now())
    save(root, state)
    result = {"branch": args.branch, "snapshot_ref": ref, "cleanup": "disabled"}
    if policy["auto_cleanup"]:
        try:
            result.update(cleanup(root, state, node, args.idle_confirmed))
        except ContextError as error:
            result.update(cleanup="blocked", reason=str(error))
    return result


def start_run(root, state, args):
    node = node_for(state, args.branch)
    if node["status"] != "active":
        raise ContextError("Start a new node instead of running a completed node")
    sub = node["sub"] if node["kind"] == "exp" else args.sub
    if not sub or (node["kind"] == "exp" and args.sub and args.sub != sub):
        raise ContextError("Select this run's experiment sub-ID")
    plan = find_record(root, "exp", node["direction"], sub)
    researcher = args.branch if node["kind"] == "explr" else node.get("researcher")
    if researcher:
        owner = state["nodes"][researcher]
        check_researcher_budget(owner, node["direction"], [])
        if metadata(plan.read_text(encoding="utf-8"), "researcher_branch") != researcher:
            raise ContextError("Run does not belong to this researcher")
        attempts = sum(
            run.get("sub") == sub for n in state["nodes"].values()
            if n["branch"] == researcher or n.get("researcher") == researcher for run in n["runs"]
        )
        if attempts >= owner["brief"]["max_runs_per_experiment"]:
            raise ContextError("Researcher run/retry budget is exhausted")
    elif metadata(plan.read_text(encoding="utf-8"), "researcher_branch"):
        raise ContextError("Run this autonomous plan on its researcher's code line")
    run_id = slug(args.run_id)
    if any(run["id"] == run_id for n in state["nodes"].values() for run in n["runs"]):
        raise ContextError("Run ID already exists; reconcile it rather than launching a duplicate")
    raw_config = (root / CONFIG_NAME).read_bytes()
    config = validate_project_config(yaml_document(raw_config.decode("utf-8"))[0])
    execution = config.get("execution", {})
    target = args.target or execution.get("default_target")
    if target and not config.get(target):
        raise ContextError("Select a configured execution target; missing resources are not approval")
    if not target and any(config.get(key) for key in ("local", "remote")):
        raise ContextError("Select --target local/remote or configure execution.default_target")
    active = [run for n in state["nodes"].values() for run in n["runs"] if run["status"] == "running"]
    if "max_concurrent_jobs" in execution and len(active) >= execution["max_concurrent_jobs"]:
        raise ContextError("Project concurrent-job limit reached; reconcile existing runs first")
    target_limit = config.get(target, {}).get("max_concurrent_jobs") if target else None
    if target_limit is not None and sum(run.get("execution_target") in (None, target) for run in active) >= target_limit:
        raise ContextError("Execution target concurrent-job limit reached")
    path = checked_workspace(root, node)
    if path and git(path, "status", "--porcelain", "--untracked-files=all").stdout:
        raise ContextError("Commit source changes before registering a run")
    commit = revision(root, "refs/heads/" + args.branch)
    ref = "refs/tags/rsrch/runs/" + run_id
    snapshot(root, ref, commit)
    run = {"id": run_id, "sub": sub, "source_commit": commit, "snapshot_ref": ref, "status": "running", "started_at": now()}
    run.update(
        project_config_sha256=digest(raw_config),
        execution_target=target,
        execution_config={key: config[key] for key in COMPUTE_SECTIONS if key in config},
    )
    node["runs"].append(run)
    save(root, state)
    return run


def finish_run(root, state, args):
    node = node_for(state, args.branch)
    runs = [run for run in node["runs"] if run["id"] == args.run_id]
    if not runs or runs[0]["status"] != "running":
        raise ContextError("Select a currently registered running task")
    runs[0].update(status=args.status, finished_at=now())
    save(root, state)
    return runs[0]


def prune(root, state, policy, args):
    node = node_for(state, args.branch)
    require_idle(node, args.idle_confirmed)
    if node["status"] != "completed" or node.get("worktree"):
        raise ContextError("Complete and clean the node before pruning its branch")
    if args.branch == policy["primary_branch"]:
        raise ContextError("The primary branch is human-controlled")
    tip = revision(root, "refs/heads/" + args.branch)
    if revision(root, node["snapshot_ref"]) != tip:
        raise ContextError("Branch differs from its retained snapshot")
    primary = "refs/heads/" + policy["primary_branch"]
    if git(root, "merge-base", "--is-ancestor", tip, primary, check=False).returncode:
        raise ContextError("Unmerged branch retained; do not infer a squash/rebase merge")
    git(root, "branch", "-d", "--", args.branch)
    node["branch_pruned"] = True
    save(root, state)
    return {"branch": args.branch, "branch_pruned": True, "snapshot_ref": node["snapshot_ref"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list", help="Show active nodes and blocked cleanup; --all includes completed history")
    listing.add_argument("--all", action="store_true")
    creation = commands.add_parser("create")
    creation.add_argument("kind", choices=("direct", "exp", "explr"))
    creation.add_argument("--direction", type=positive, required=True)
    creation.add_argument("--sub", type=positive)
    creation.add_argument("--slug", required=True)
    creation.add_argument("--parent")
    creation.add_argument("--base")
    creation.add_argument("--brief", help="User-approved researcher contract as JSON")
    creation.add_argument("--no-worktree", action="store_true")
    for name in ("complete", "cleanup", "prune"):
        command = commands.add_parser(name)
        command.add_argument("--branch", required=True)
        command.add_argument("--idle-confirmed", action="store_true")
    start = commands.add_parser("run-start", help="Register a source snapshot BEFORE launching externally")
    start.add_argument("--branch", required=True)
    start.add_argument("--sub", type=positive)
    start.add_argument("--run-id", required=True)
    start.add_argument("--target", choices=("local", "remote"), help="Approved target; otherwise use RSRCH.yaml execution.default_target")
    finish = commands.add_parser("run-finish", help="Record actual termination; does not stop a process")
    finish.add_argument("--branch", required=True)
    finish.add_argument("--run-id", required=True)
    finish.add_argument("--status", choices=("finished", "failed", "cancelled"), required=True)
    args = parser.parse_args()
    try:
        root = resolve_project(args.project)
        with directory_lock(root / ".records"):
            policy = tree_policy(root)
            state = tree_state(root)
            if args.command == "list":
                result = {
                    "project": str(root), "nodes": [
                        node for node in state["nodes"].values()
                        if args.all or node["status"] == "active" or node.get("worktree")
                    ],
                }
            elif args.command == "create":
                result = create(root, state, policy, args)
            elif args.command == "complete":
                result = complete(root, state, policy, args)
            elif args.command == "cleanup":
                result = cleanup(root, state, node_for(state, args.branch), args.idle_confirmed)
            elif args.command == "prune":
                result = prune(root, state, policy, args)
            elif args.command == "run-start":
                result = start_run(root, state, args)
            else:
                result = finish_run(root, state, args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ContextError, OSError, UnicodeError, KeyError, TypeError, ValueError) as error:
        print(json.dumps({"ok": False, "error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
