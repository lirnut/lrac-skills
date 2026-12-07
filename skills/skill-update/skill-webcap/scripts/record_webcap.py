#!/usr/bin/env python3
"""Validate and atomically capture one external-skill lead or candidate from stdin."""

import argparse
from datetime import datetime, timezone
import hashlib
import ipaddress
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit, urlunsplit
import uuid


LOG_REL = Path("skills/skill-update/logs")
KINDS = {"repository-lead", "reference-candidate"}
IMPROVEMENT_FIELDS = {"local_gap", "recommendation", "scope", "validation_plan"}
REQUIRED_FIELDS = {"record_kind", "topics", "source", "discovery", "rationale", "references"}
GENERATED_FIELDS = {"schema_version", "id", "recorded_at", "fingerprint", "evidence_status"}
SECRET_PATTERN = re.compile(
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"
    r"|\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"
    r"|\bsk-[A-Za-z0-9_-]{20,}"
    r"|(?:api[_-]?key|access[_-]?token|password|authorization)"
    r"""\s*["']?\s*[:=]\s*["']?(?:bearer\s+)?[A-Za-z0-9_./+=-]{12,}""",
    re.IGNORECASE,
)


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
    for name in ("skill-update", "skill-expcap", "skill-webcap"):
        if not (repo / "skills/skill-update" / name / "SKILL.md").is_file():
            raise ValueError(f"central repository is missing {name}/SKILL.md")
    root = repo / LOG_REL
    for path in (root, root / "web", root / "events", root / "applications"):
        if path.resolve() != path:
            raise ValueError("log paths must not contain symlinks")
        if path.exists() and not path.is_dir():
            raise ValueError(f"log path is not a directory: {path}")
    lock = root / ".capture.lock"
    if lock.is_symlink() or (lock.exists() and not lock.is_file()):
        raise ValueError("capture lock must be a regular file, not a symlink")
    if git(repo, "ls-files", "--", str(LOG_REL)):
        raise ValueError("logs are tracked by Git; refuse to write")
    for directory in ("web", "applications"):
        git(repo, "check-ignore", "-q", "--", str(LOG_REL / directory / "probe.json"))
    return root


def nonempty(value, field, limit=8000):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"{field} must be a nonempty string of at most {limit} characters")
    return value.strip()


def fields(value, required, optional, label):
    if not isinstance(value, dict) or not required <= set(value) or set(value) - required - optional:
        raise ValueError(f"invalid fields in {label}")
    return value


def public_url(value, field, repository=False):
    value = nonempty(value, field, 2000)
    parsed = urlsplit(value)
    host = parsed.hostname
    if (
        parsed.scheme not in {"http", "https"} or not host
        or parsed.username is not None or parsed.password is not None
        or "\\" in value
        or any(character.isspace() or ord(character) < 32 for character in value)
    ):
        raise ValueError(f"{field} must be a public HTTP(S) URL without credentials")
    host = host.lower()
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None and not address.is_global:
        raise ValueError(f"{field} must not point to a private or reserved IP address")
    if address is None and (
        "." not in host or host == "localhost" or host.endswith((".localhost", ".local", ".internal"))
    ):
        raise ValueError(f"{field} must not point to a local host")
    port = parsed.port
    netloc = f"[{host}]" if ":" in host else host
    if port is not None and (parsed.scheme, port) not in {("http", 80), ("https", 443)}:
        netloc += f":{port}"
    path = parsed.path
    if repository:
        if parsed.query or parsed.fragment:
            raise ValueError("source.repo_url must not contain query strings or fragments")
        path = path.rstrip("/")
        if path.lower().endswith(".git"):
            path = path[:-4]
        if not path:
            raise ValueError("source.repo_url must identify a repository, not only a host")
        if host == "github.com":
            if len(path.strip("/").split("/")) != 2:
                raise ValueError("source.repo_url must identify a GitHub repository root")
            path = path.lower()
    return urlunsplit((parsed.scheme, netloc, path, parsed.query, parsed.fragment))


def relative_path(value, field):
    value = nonempty(value, field, 1000)
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or "\\" in value or str(path) != value or value == ".":
        raise ValueError(f"{field} must be a normalized relative repository path")
    return value


def identifier(value, field):
    value = nonempty(value, field, 36)
    if str(uuid.UUID(value)) != value:
        raise ValueError(f"{field} must be a canonical UUID")
    return value


def timestamp(value, field):
    value = nonempty(value, field, 40)
    observed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if observed.tzinfo is None or observed.utcoffset() is None:
        raise ValueError(f"{field} requires a timezone")
    return observed.astimezone(timezone.utc).isoformat()


def validate(data):
    fields(data, REQUIRED_FIELDS, IMPROVEMENT_FIELDS | {"derived_from"}, "capture")
    kind = data["record_kind"]
    if not isinstance(kind, str) or kind not in KINDS:
        raise ValueError("invalid record_kind")
    topics = data["topics"]
    if not isinstance(topics, list) or not topics or len(topics) > 20:
        raise ValueError("topics must contain 1 to 20 strings")
    topics = sorted({nonempty(topic, "topic", 200) for topic in topics})
    source = fields(
        data["source"], {"repo_url"},
        {"skill_name", "skill_path", "revision", "license"}, "source",
    )
    revision = source.get("revision")
    if revision is not None:
        revision = nonempty(revision, "source.revision", 64).lower()
        if not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", revision):
            raise ValueError("source.revision must be a full commit hash or null")
    source = {
        "repo_url": public_url(source["repo_url"], "source.repo_url", repository=True),
        "skill_name": nonempty(source["skill_name"], "source.skill_name", 200)
        if source.get("skill_name") is not None else None,
        "skill_path": relative_path(source["skill_path"], "source.skill_path")
        if source.get("skill_path") is not None else None,
        "revision": revision,
        "license": nonempty(source["license"], "source.license", 1000)
        if source.get("license") is not None else None,
    }
    discovery = fields(
        data["discovery"], {"method", "url", "retrieved_at"}, {"query"}, "discovery",
    )
    if discovery["method"] not in ("find-skills", "web-search", "user-url"):
        raise ValueError("invalid discovery.method")
    discovery = {
        "method": discovery["method"],
        "url": public_url(discovery["url"], "discovery.url"),
        "query": nonempty(discovery["query"], "discovery.query", 1000)
        if discovery.get("query") is not None else None,
        "retrieved_at": timestamp(discovery["retrieved_at"], "discovery.retrieved_at"),
    }
    references = data["references"]
    if not isinstance(references, list) or len(references) > 10:
        raise ValueError("references must be an array of at most 10 entries")
    normalized_references = []
    for reference in references:
        fields(reference, {"url", "path", "locator", "summary"}, {"content_sha256"}, "reference")
        url = public_url(reference["url"], "reference.url")
        digest = reference.get("content_sha256")
        if digest is not None:
            digest = nonempty(digest, "reference.content_sha256", 64).lower()
            if not re.fullmatch(r"[a-f0-9]{64}", digest):
                raise ValueError("reference.content_sha256 must be a SHA-256 hash")
        if not digest and (not revision or revision not in urlsplit(url).path.split("/")):
            raise ValueError("each reference requires a content hash or a commit-pinned URL")
        normalized_references.append({
            "url": url,
            "path": relative_path(reference["path"], "reference.path"),
            "locator": nonempty(reference["locator"], "reference.locator", 1000),
            "summary": nonempty(reference["summary"], "reference.summary"),
            "content_sha256": digest,
        })
    result = {
        "record_kind": kind,
        "topics": topics,
        "source": source,
        "discovery": discovery,
        "rationale": nonempty(data["rationale"], "rationale"),
        "references": sorted(normalized_references, key=lambda item: json.dumps(item, sort_keys=True)),
    }
    if kind == "reference-candidate":
        if not references or not IMPROVEMENT_FIELDS <= set(data):
            raise ValueError("reference-candidate requires references and all improvement fields")
        result.update({field: nonempty(data[field], field) for field in sorted(IMPROVEMENT_FIELDS)})
    elif IMPROVEMENT_FIELDS & set(data):
        raise ValueError("repository-lead must omit improvement fields; create a candidate instead")
    if "derived_from" in data:
        result["derived_from"] = identifier(data["derived_from"], "derived_from")
    if SECRET_PATTERN.search(json.dumps(result, ensure_ascii=False)):
        raise ValueError("possible secret detected; sanitize the capture first")
    return result


def fingerprint(data):
    # Discovery route and retrieval time are provenance, not new design evidence.
    identity = {key: value for key, value in data.items() if key != "discovery"}
    return hashlib.sha256(
        json.dumps(identity, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()


def write_record(root, data):
    import fcntl

    directory = root / "web"
    if data.get("derived_from") is not None and not directory.is_dir():
        raise ValueError("derived_from requires an existing repository lead")
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    directory.mkdir(exist_ok=True, mode=0o700)
    lock_fd = os.open(
        root / ".capture.lock", os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600
    )
    with os.fdopen(lock_fd, "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        existing_records = {}
        existing_paths = {}
        for path in sorted(directory.glob("*.json")):
            if path.is_symlink():
                raise ValueError(f"refuse symlinked web record: {path.name}")
            existing = json.loads(path.read_text(encoding="utf-8"))
            if (
                not isinstance(existing, dict) or type(existing.get("schema_version")) is not int
                or existing["schema_version"] != 1
                or not GENERATED_FIELDS <= set(existing)
            ):
                raise ValueError(f"unsupported existing web record: {path.name}")
            identifier(existing["id"], "existing id")
            timestamp(existing["recorded_at"], "existing recorded_at")
            payload = validate({key: value for key, value in existing.items() if key not in GENERATED_FIELDS})
            if existing["fingerprint"] != fingerprint(payload) or existing["id"] in existing_records:
                raise ValueError(f"invalid existing web record: {path.name}")
            expected = "source-observed" if payload["record_kind"] == "reference-candidate" else "discovered"
            if existing["evidence_status"] != expected:
                raise ValueError(f"invalid evidence status: {path.name}")
            existing_records[existing["id"]] = existing
            existing_paths[existing["id"]] = path
        parent = data.get("derived_from")
        if parent is not None and (
            parent not in existing_records
            or existing_records[parent]["record_kind"] != "repository-lead"
            or existing_records[parent]["source"]["repo_url"] != data["source"]["repo_url"]
        ):
            raise ValueError("derived_from must name an existing lead for the same repository")
        digest = fingerprint(data)
        for existing in existing_records.values():
            if existing["fingerprint"] == digest:
                return {
                    "status": "duplicate", "id": existing["id"],
                    "path": str(existing_paths[existing["id"]]),
                }
        now = datetime.now(timezone.utc)
        record_id = str(uuid.uuid4())
        record = {
            "schema_version": 1,
            "id": record_id,
            "recorded_at": now.isoformat(),
            "fingerprint": digest,
            "evidence_status": "source-observed"
            if data["record_kind"] == "reference-candidate" else "discovered",
            **data,
        }
        target = directory / f"{now:%Y%m%dT%H%M%S%fZ}-{record_id}.json"
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=directory, prefix=".web-", delete=False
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
        return {"status": "recorded", "id": record_id, "path": str(target)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("~/Repos/lrac-skills"))
    args = parser.parse_args()
    try:
        root = inbox(args.repo)
        raw = sys.stdin.buffer.read(65537)
        if len(raw) > 65536:
            raise ValueError("input exceeds 64 KiB; summarize instead of copying source files")
        result = write_record(root, validate(json.loads(raw)))
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(f"Web capture skipped: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
