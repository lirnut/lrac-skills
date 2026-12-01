#!/usr/bin/env python3
"""Create, check, and archive a project's numbered MyST research records."""

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Optional

try:
    import fcntl
except ImportError:
    fcntl = None


MAIN_NAME = re.compile(r"^([0-9]+)-(direct|finding)-(.+)\.md$")
SUB_NAME = re.compile(r"^([0-9]+)-([0-9]+)-(exp|exprep)-(.+)\.md$")
TEMPLATES = Path(__file__).resolve().parent.parent / "assets" / "templates"


class RecordError(ValueError):
    pass


def number(value):
    return f"{value:03d}"


def positive_id(value):
    try:
        result = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("IDs must be positive integers")
    if not re.fullmatch(r"[0-9]+", value) or result < 1:
        raise argparse.ArgumentTypeError("IDs must be positive integers")
    return result


def validate_title(title):
    if not title or title != title.strip() or title in (".", ".."):
        raise RecordError("Use a nonempty title without surrounding whitespace")
    if any(ord(c) < 32 or ord(c) == 127 or c in '/\\<>:"|?*' for c in title):
        raise RecordError("Titles cannot contain control characters or reserved punctuation")
    if title.endswith("."):
        raise RecordError("Titles cannot end with a dot")


def project_root(value):
    root = Path(value).expanduser().resolve()
    if not root.is_dir():
        raise RecordError(f"Project directory does not exist: {root}")
    return root


@contextmanager
def records_lock(directory, create=False):
    if fcntl is None:
        raise RecordError("Unix flock support is required")
    if directory.is_symlink():
        raise RecordError(f"Refusing a symlink: {directory}")
    if create:
        directory.mkdir(exist_ok=True)
    if not directory.exists():
        yield
        return
    if not directory.is_dir():
        raise RecordError(f"Not a records directory: {directory}")
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(directory, flags)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


@dataclass(frozen=True)
class Record:
    path: Path
    main: int
    sub: Optional[int]
    kind: str
    title: str
    archived: bool

    @property
    def identity(self):
        parts = [number(self.main)]
        if self.sub is not None:
            parts.append(number(self.sub))
        return "-".join(parts + [self.kind])

    @property
    def label(self):
        parts = ["rsrch", self.kind, number(self.main)]
        if self.sub is not None:
            parts.append(number(self.sub))
        return "-".join(parts)

    def as_dict(self, root):
        return {
            "path": str(self.path.relative_to(root)),
            "type": self.kind,
            "main": number(self.main),
            "sub": number(self.sub) if self.sub is not None else None,
            "archived": self.archived,
        }


def parse_record(path, archived):
    match = MAIN_NAME.fullmatch(path.name)
    if match:
        main, kind, title = match.groups()
        sub = None
    else:
        match = SUB_NAME.fullmatch(path.name)
        if not match:
            raise RecordError(f"Malformed record filename: {path}")
        main, sub, kind, title = match.groups()
        sub = int(sub)
    main = int(main)
    if main < 1 or (sub is not None and sub < 1):
        raise RecordError(f"Record IDs must be positive: {path}")
    validate_title(title)
    return Record(path, main, sub, kind, title, archived)


def scan_records(directory):
    records = []

    def visit(folder, archived=False):
        for path in sorted(folder.iterdir()):
            if path.is_symlink():
                raise RecordError(f"Refusing a symlink: {path}")
            if folder == directory and path.name == "archived" and not path.is_dir():
                raise RecordError(f"Not an archive directory: {path}")
            if path.is_dir():
                if folder == directory and path.name == "archived":
                    visit(path, True)
                elif archived:
                    visit(path, True)
                else:
                    raise RecordError(f"Unknown active records subdirectory: {path}")
            elif not path.is_file():
                raise RecordError(f"Not a regular file: {path}")
            elif path.suffix.lower() == ".md":
                records.append(parse_record(path, archived))

    if directory.exists():
        visit(directory)
    owners = {}
    experiments = {}
    identities = set()
    for record in records:
        identity = (record.main, record.sub, record.kind)
        if identity in identities:
            raise RecordError(f"Duplicate numeric record identity: {record.identity}")
        identities.add(identity)
        if record.sub is None:
            if record.main in owners:
                raise RecordError(f"Main ID belongs to more than one record: {number(record.main)}")
            owners[record.main] = record
        elif record.kind == "exp":
            experiments[(record.main, record.sub)] = record
    for record in records:
        if record.sub is None:
            continue
        direction = owners.get(record.main)
        if direction is None or direction.kind != "direct":
            raise RecordError(f"Experiment has no owning direction: {record.path}")
        if direction.archived != record.archived:
            raise RecordError(f"Mixed active/archive placement: {record.path}")
        if record.kind == "exprep" and (record.main, record.sub) not in experiments:
            raise RecordError(f"Report has no corresponding experiment plan: {record.path}")
    return sorted(records, key=lambda r: (r.main, r.sub or 0, r.kind))


def render_record(record):
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    values = {
        "record_id_json": json.dumps(record.identity),
        "main_id_json": json.dumps(number(record.main)),
        "sub_id_json": json.dumps(number(record.sub)) if record.sub is not None else "null",
        "title_json": json.dumps(record.title, ensure_ascii=False),
        "timestamp_json": json.dumps(timestamp),
        "timestamp": timestamp,
        "label": record.label,
        "title": record.title,
        "main_id": number(record.main),
        "sub_id": number(record.sub) if record.sub is not None else "",
    }
    text = (TEMPLATES / f"{record.kind}.md").read_text(encoding="utf-8")
    return re.sub(r"\{\{([a-z_]+)\}\}", lambda m: values[m[1]], text)


def publish_record(path, text):
    """Publish complete content exclusively; never replace an existing record."""
    fd, temporary = tempfile.mkstemp(prefix=".rsrch-record-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
    finally:
        os.unlink(temporary)


def create_record(root, kind, title, direction=None, sub=None):
    validate_title(title)
    if kind in ("direct", "finding") and (direction is not None or sub is not None):
        raise RecordError("Directions and findings do not take --direction or --sub")
    if kind in ("exp", "exprep") and direction is None:
        raise RecordError("An experiment or report requires --direction")
    if kind == "exp" and sub is not None:
        raise RecordError("Experiment sub-IDs are allocated automatically")
    if kind == "exprep" and sub is None:
        raise RecordError("A report requires its experiment's --sub")
    directory = root / ".records"
    with records_lock(directory, create=True):
        records = scan_records(directory)
        if kind in ("direct", "finding"):
            main = max((r.main for r in records), default=0) + 1
        else:
            owner = next(
                (r for r in records if r.main == direction and r.kind == "direct"), None
            )
            if owner is None or owner.archived:
                raise RecordError("Select an existing active direction")
            main = owner.main
            if kind == "exp":
                sub = max((r.sub for r in records if r.main == main and r.sub), default=0) + 1
            else:
                if not any(r.main == main and r.sub == sub and r.kind == "exp" for r in records):
                    raise RecordError("A report requires an existing matching experiment plan")
                if any(r.main == main and r.sub == sub and r.kind == "exprep" for r in records):
                    raise RecordError("This report already exists; update it in place")
        parts = [number(main)]
        if sub is not None:
            parts.append(number(sub))
        path = directory / ("-".join(parts + [kind, title]) + ".md")
        record = Record(path, main, sub, kind, title, False)
        publish_record(path, render_record(record))
        return record.as_dict(root)


def move_exclusive(source, destination):
    """Move on the same filesystem using an exclusive destination hard link."""
    os.link(source, destination, follow_symlinks=False)
    try:
        source.unlink()
    except OSError as exc:
        try:
            destination.unlink()
        except OSError as cleanup_error:
            raise RecordError(
                f"Move interrupted; inspect both {source} and {destination}: "
                f"{exc}; could not remove new link: {cleanup_error}"
            ) from exc
        raise


def archive_direction(root, direction):
    directory = root / ".records"
    with records_lock(directory):
        records = scan_records(directory)
        owner = next(
            (r for r in records if r.main == direction and r.kind == "direct"), None
        )
        if owner is None:
            raise RecordError("Select an existing direction, not a finding")
        if owner.archived:
            return []
        family = [r for r in records if r.main == direction]
        archive = directory / "archived"
        archive.mkdir(exist_ok=True)
        moves = [(r.path, archive / r.path.name) for r in family]
        for source, destination in moves:
            if destination.exists() or destination.is_symlink():
                raise RecordError(f"Archive destination already exists: {destination}")
        moved = []
        try:
            for source, destination in moves:
                move_exclusive(source, destination)
                moved.append((source, destination))
        except (OSError, RecordError) as exc:
            recovery = []
            for source, destination in reversed(moved):
                try:
                    move_exclusive(destination, source)
                except (OSError, RecordError) as rollback_error:
                    recovery.append(f"{destination} -> {source}: {rollback_error}")
            detail = "; ".join(recovery) or "completed moves rolled back"
            raise RecordError(f"Archive failed: {exc}; recovery: {detail}") from exc
        return [
            {"from": str(source.relative_to(root)), "to": str(destination.relative_to(root))}
            for source, destination in moved
        ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, help="Explicit research project root")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="Read-only structural check, not a MyST renderer")
    create = commands.add_parser("create", help="Allocate an ID and create a MyST record")
    create.add_argument("kind", choices=("direct", "finding", "exp", "exprep"))
    create.add_argument("--title", required=True)
    create.add_argument("--direction", type=positive_id)
    create.add_argument("--sub", type=positive_id)
    archive = commands.add_parser("archive", help="Archive an entire abandoned direction")
    archive.add_argument("--direction", type=positive_id, required=True)
    args = parser.parse_args()
    try:
        root = project_root(args.project)
        if args.command == "check":
            directory = root / ".records"
            with records_lock(directory):
                records = scan_records(directory)
                result = {
                    "ok": True,
                    "exists": directory.exists(),
                    "records": [r.as_dict(root) for r in records],
                }
        elif args.command == "create":
            result = create_record(root, args.kind, args.title, args.direction, args.sub)
        else:
            result = {"archived": archive_direction(root, args.direction)}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (RecordError, OSError, UnicodeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
