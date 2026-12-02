#!/usr/bin/env python3
"""List captured experience/web material and append review decisions. Never edit Git."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import uuid


LOG_REL = Path("skills/skill-update/logs")


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args], text=True, capture_output=True, check=True
    ).stdout.strip()


def inbox(repo):
    repo = repo.expanduser().resolve()
    if not (repo / ".git").exists():
        raise ValueError("central repository does not exist or has no .git")
    if Path(git(repo, "rev-parse", "--show-toplevel")).resolve() != repo:
        raise ValueError("--repo must point to the central repository root")
    for name in ("skill-update", "skill-expcap"):
        if not (repo / "skills/skill-update" / name / "SKILL.md").is_file():
            raise ValueError(f"central repository is missing {name}/SKILL.md")
    root = repo / LOG_REL
    for path in (root, root / "events", root / "web", root / "applications"):
        if path.resolve() != path:
            raise ValueError("log paths must not contain symlinks")
        if path.exists() and not path.is_dir():
            raise ValueError(f"log path is not a directory: {path}")
    return repo, root


def read_records(directory, versions=(1,)):
    records = []
    for path in sorted(directory.glob("*.json")):
        if path.is_symlink():
            raise ValueError(f"refuse symlinked log: {path.name}")
        item = json.loads(path.read_text(encoding="utf-8"))
        if (
            not isinstance(item, dict) or type(item.get("schema_version")) is not int
            or item["schema_version"] not in versions
        ):
            raise ValueError(f"unsupported record: {path.name}")
        if (
            not isinstance(item.get("id"), str) or not item["id"]
            or not isinstance(item.get("recorded_at"), str) or not item["recorded_at"]
        ):
            raise ValueError(f"invalid record identity: {path.name}")
        records.append(item)
    if len({item["id"] for item in records}) != len(records):
        raise ValueError(f"duplicate record IDs in {directory.name}")
    return sorted(records, key=lambda item: (item["recorded_at"], item["id"]))


def web_records(root):
    records = read_records(root / "web")
    for record in records:
        kind = record.get("record_kind")
        source = record.get("source")
        if (
            kind not in ("repository-lead", "reference-candidate")
            or not isinstance(source, dict) or not isinstance(source.get("repo_url"), str)
            or not isinstance(record.get("topics"), list) or not record["topics"]
            or not all(isinstance(topic, str) and topic.strip() for topic in record["topics"])
            or not isinstance(record.get("rationale"), str) or not record["rationale"].strip()
            or not isinstance(record.get("references"), list)
        ):
            raise ValueError(f"invalid web record: {record['id']}")
        expected = "source-observed" if kind == "reference-candidate" else "discovered"
        if record.get("evidence_status") != expected:
            raise ValueError(f"invalid web evidence status: {record['id']}")
        if kind == "reference-candidate":
            for field in ("local_gap", "recommendation", "scope", "validation_plan"):
                if not isinstance(record.get(field), str) or not record[field].strip():
                    raise ValueError(f"web candidate is missing {field}: {record['id']}")
            if not record["references"]:
                raise ValueError(f"web candidate is missing references: {record['id']}")
            for reference in record["references"]:
                if not isinstance(reference, dict) or not all(
                    isinstance(reference.get(field), str) and reference[field].strip()
                    for field in ("url", "path", "locator", "summary")
                ):
                    raise ValueError(f"invalid web reference: {record['id']}")
    return records


def decisions(root):
    latest = {}
    for record in read_records(root / "applications", versions=(1, 2)):
        if record.get("decision") not in ("pending", "applied", "deferred", "rejected"):
            raise ValueError("invalid application decision")
        if record["schema_version"] == 1:
            ids = record.get("event_ids")
            if not isinstance(ids, list) or not ids or not all(isinstance(i, str) and i for i in ids):
                raise ValueError("invalid application event_ids")
            refs = [("experience", event_id) for event_id in ids]
        else:
            entries = record.get("record_refs")
            if not isinstance(entries, list) or not entries:
                raise ValueError("invalid application record_refs")
            refs = []
            for entry in entries:
                if (
                    not isinstance(entry, dict) or set(entry) != {"source_type", "id"}
                    or entry["source_type"] not in ("experience", "webcap")
                    or not isinstance(entry["id"], str) or not entry["id"]
                ):
                    raise ValueError("invalid application record reference")
                refs.append((entry["source_type"], entry["id"]))
        for ref in refs:
            latest[ref] = record
    return latest


def list_material(root, args):
    latest = decisions(root)
    result = []
    material = []
    if args.source in ("experience", "all"):
        material.extend(("experience", item) for item in read_records(root / "events"))
    if args.source in ("webcap", "all"):
        material.extend(("webcap", item) for item in web_records(root))
    material.sort(key=lambda pair: (pair[1]["recorded_at"], pair[0], pair[1]["id"]))
    for source_type, item in material:
        application = latest.get((source_type, item["id"]))
        state = application["decision"] if application else "pending"
        if not args.all and state not in {"pending", "deferred"}:
            continue
        if args.topic and args.topic not in item.get("topics", []):
            continue
        if args.source == "experience":
            # Preserve the legacy default command and its output envelope.
            result.append({"event": item, "decision": state, "application": application})
        else:
            result.append({
                "source_type": source_type, "record": item,
                "decision": state, "application": application,
            })
    print(json.dumps(result, ensure_ascii=False, indent=2))


def record_decision(repo, root, args):
    if git(repo, "ls-files", "--", str(LOG_REL)):
        raise ValueError("logs are tracked by Git; refuse to write")
    git(repo, "check-ignore", "-q", "--", str(LOG_REL / "applications/probe.json"))
    if not args.event and not args.webcap:
        raise ValueError("provide at least one --event or --webcap reference")
    decisions(root)
    available = {}
    if args.event:
        available.update((("experience", item["id"]), item) for item in read_records(root / "events"))
    if args.webcap:
        available.update((("webcap", item["id"]), item) for item in web_records(root))
    refs = sorted(
        {("experience", item_id) for item_id in args.event}
        | {("webcap", item_id) for item_id in args.webcap}
    )
    missing = set(refs) - set(available)
    if missing:
        raise ValueError(f"unknown record references: {missing}")
    if not args.reason.strip() or len(args.reason) > 8000:
        raise ValueError("provide a concise nonempty reason")
    commit = args.commit
    if args.decision == "applied":
        if any(
            source_type == "webcap" and available[(source_type, item_id)]["record_kind"] != "reference-candidate"
            for source_type, item_id in refs
        ):
            raise ValueError("repository leads cannot be marked applied; capture a reference candidate first")
        if not args.branch or not commit:
            raise ValueError("applied requires --branch and --commit")
        if not args.branch.startswith("feat/") or not args.branch.endswith("-skill"):
            raise ValueError("expected feat/<skill>-skill branch")
        git(repo, "check-ref-format", "--branch", args.branch)
        if not re.fullmatch(r"[a-fA-F0-9]{40}|[a-fA-F0-9]{64}", commit):
            raise ValueError("--commit must be a full commit hash")
        commit = git(repo, "rev-parse", "--verify", f"{commit}^{{commit}}")
        git(repo, "merge-base", "--is-ancestor", commit, f"refs/heads/{args.branch}")
    elif args.branch or commit:
        raise ValueError("branch and commit are only valid for applied decisions")
    now = datetime.now(timezone.utc)
    record_id = str(uuid.uuid4())
    record = {
        "schema_version": 2 if args.webcap else 1,
        "id": record_id,
        "recorded_at": now.isoformat(),
        "decision": args.decision,
        "reason": args.reason.strip(),
        "branch": args.branch,
        "commit": commit,
    }
    if args.webcap:
        record["record_refs"] = [
            {"source_type": source_type, "id": item_id} for source_type, item_id in refs
        ]
    else:
        record["event_ids"] = sorted(set(args.event))
    directory = root / "applications"
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    target = directory / f"{now:%Y%m%dT%H%M%S%fZ}-{record_id}.json"
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=directory, prefix=".application-", delete=False
        ) as handle:
            temporary = Path(handle.name)
            json.dump(record, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    print(json.dumps({"status": "recorded", "path": str(target)}, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("~/Repos/lrac-skills"))
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list", help="list pending and deferred review material")
    listing.add_argument("--all", action="store_true")
    listing.add_argument("--topic")
    listing.add_argument("--source", choices=("experience", "webcap", "all"), default="experience")
    recording = commands.add_parser("record", help="append a decision without modifying capture records")
    recording.add_argument("--event", action="append", default=[])
    recording.add_argument("--webcap", action="append", default=[])
    recording.add_argument(
        "--decision", required=True, choices=("pending", "applied", "deferred", "rejected")
    )
    recording.add_argument("--reason", required=True)
    recording.add_argument("--branch")
    recording.add_argument("--commit")
    args = parser.parse_args()
    try:
        repo, root = inbox(args.repo)
        if args.command == "list":
            list_material(root, args)
        else:
            record_decision(repo, root, args)
        return 0
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(f"Experience operation failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
