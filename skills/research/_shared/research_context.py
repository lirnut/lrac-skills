"""Standalone research helpers; distribute with sync_context.py, not sibling imports."""

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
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


CONFIG_NAME = "RSRCH.yaml"
COMPUTE_SECTIONS = ("execution", "local", "remote", "llm", "sync")
SKILL_NAME = re.compile(r"rsrch-[a-z0-9]+(?:-[a-z0-9]+)*")


def yaml_module():
    """Keep ordinary record operations usable without the optional YAML dependency."""
    try:
        import yaml
    except ImportError as error:
        raise ContextError(
            "Reading/writing RSRCH.yaml requires PyYAML in this Python environment; "
            "ask before installing it. Independent record operations remain available."
        ) from error
    return yaml


def yaml_document(text):
    """Read one plain-data document; keep source nodes for surgical config updates."""
    yaml = yaml_module()
    if len(text.encode("utf-8")) > 1024 * 1024:
        raise ContextError("RSRCH.yaml exceeds the 1 MiB configuration limit")

    class ConfigLoader(yaml.SafeLoader):
        # Treat dates as strings and require true/false rather than YAML 1.1 yes/no.
        yaml_implicit_resolvers = {
            key: [
                (tag, pattern) for tag, pattern in entries
                if tag not in ("tag:yaml.org,2002:timestamp", "tag:yaml.org,2002:bool")
            ]
            for key, entries in yaml.SafeLoader.yaml_implicit_resolvers.items()
        }

        def compose_node(self, parent, index):
            event = self.peek_event()
            if isinstance(event, yaml.AliasEvent) or getattr(event, "anchor", None):
                raise ContextError("YAML anchors/aliases are not supported in RSRCH.yaml")
            return super().compose_node(parent, index)

        def construct_mapping(self, node, deep=False):
            result = {}
            for key_node, value_node in node.value:
                key = self.construct_object(key_node, deep=deep)
                if not isinstance(key, str) or key == "<<":
                    raise ContextError("Configuration keys must be strings; YAML merges are not supported")
                if key in result:
                    raise ContextError(f"Duplicate YAML field: {key}")
                result[key] = self.construct_object(value_node, deep=deep)
            return result

        def construct_object(self, node, deep=False):
            if node.tag not in {
                "tag:yaml.org,2002:" + kind
                for kind in ("map", "seq", "str", "int", "float", "bool", "null")
            }:
                raise ContextError(f"Unsupported YAML tag: {node.tag}")
            value = super().construct_object(node, deep=deep)
            if isinstance(value, float) and not math.isfinite(value):
                raise ContextError("Configuration numbers must be finite")
            return value

    ConfigLoader.add_implicit_resolver(
        "tag:yaml.org,2002:bool", re.compile(r"^(?:true|false)$", re.IGNORECASE), list("tTfF"),
    )
    loader = None
    try:
        loader = ConfigLoader(text)
        node = loader.get_single_node()
        value = loader.construct_document(node) if node else None
    except (yaml.YAMLError, RecursionError, ValueError) as error:
        raise ContextError(f"Invalid RSRCH.yaml: {error}") from error
    finally:
        if loader is not None:
            loader.dispose()
    if not isinstance(value, dict):
        raise ContextError("RSRCH.yaml must contain a YAML mapping")
    return value, node


def read_yaml(path):
    if path.is_symlink() or not path.is_file():
        raise ContextError(f"Not a regular configuration file: {path}")
    return yaml_document(path.read_bytes().decode("utf-8"))[0]


def validate_skills(skills):
    if not isinstance(skills, list):
        raise ContextError("enabled_skills must be a list")
    for name in skills:
        if (
            not isinstance(name, str) or not SKILL_NAME.fullmatch(name)
            or len(name) > 64 or name == "rsrch-init"
        ):
            raise ContextError(f"Invalid enabled research skill: {name!r}")
    if len(skills) != len(set(skills)):
        raise ContextError("enabled_skills must not contain duplicates")


def config_mapping(value, path, allowed):
    if not isinstance(value, dict):
        raise ContextError(f"{path} must be a mapping; comment out unused sections completely")
    unknown = set(value) - set(allowed)
    if unknown:
        raise ContextError(f"Unknown field(s) in {path}: {', '.join(sorted(unknown))}")
    return value


def config_number(value, path, minimum=0, integer=True):
    if (
        (type(value) is not int if integer else type(value) not in (int, float))
        or (isinstance(value, float) and not math.isfinite(value)) or value < minimum
    ):
        unit = "integer" if integer else "number"
        raise ContextError(f"{path} must be a finite {unit} >= {minimum}")


def config_string(value, path):
    if (
        not isinstance(value, str) or not value.strip()
        or any(ord(c) < 32 or ord(c) == 127 for c in value)
    ):
        raise ContextError(f"{path} must be a nonempty, single-line string")


def config_bool(value, path):
    if type(value) is not bool:
        raise ContextError(f"{path} must be true or false")


def relative_config_path(value, path):
    config_string(value, path)
    parts = PurePosixPath(value).parts
    if (
        PurePosixPath(value).is_absolute() or not parts or ".." in parts
        or "\\" in value or parts[0] in (".git", ".wt", ".records", CONFIG_NAME)
    ):
        raise ContextError(f"{path} must be a project-relative path without traversal or reserved directories")


def remote_config_path(value, path):
    config_string(value, path)
    remote = PurePosixPath(value)
    if not remote.is_absolute() or len(remote.parts) < 2 or ".." in remote.parts or "\\" in value:
        raise ContextError(f"{path} must be an absolute, non-root POSIX path without traversal")


def validate_compute_config(config):
    """Validate only uncommented fields; never infer missing resource permissions."""
    if "execution" in config:
        value = config_mapping(config["execution"], "execution", (
            "default_target", "max_concurrent_jobs", "max_job_minutes", "allow_paid_compute",
        ))
        for key in ("max_concurrent_jobs", "max_job_minutes"):
            if key in value:
                config_number(value[key], f"execution.{key}", minimum=1)
        if "allow_paid_compute" in value:
            config_bool(value["allow_paid_compute"], "execution.allow_paid_compute")
        if "default_target" in value:
            target = value["default_target"]
            if not isinstance(target, str) or target not in ("local", "remote") or not config.get(target):
                raise ContextError("execution.default_target must select a configured local or remote target")
    for target in ("local", "remote"):
        if target not in config:
            continue
        allowed = {
            "max_cpu_threads_total", "max_ram_gib_total", "max_concurrent_jobs", "gpu",
        }
        if target == "remote":
            allowed.update(("ssh_alias", "project_root", "launcher", "slurm"))
        value = config_mapping(config[target], target, allowed)
        for key in ("max_cpu_threads_total", "max_concurrent_jobs"):
            if key in value:
                config_number(value[key], f"{target}.{key}", minimum=1)
        if "max_ram_gib_total" in value:
            config_number(value["max_ram_gib_total"], f"{target}.max_ram_gib_total", integer=False)
            if value["max_ram_gib_total"] == 0:
                raise ContextError(f"{target}.max_ram_gib_total must be greater than zero")
        if "gpu" in value:
            gpu = config_mapping(value["gpu"], f"{target}.gpu", ("max_devices_total", "allowed_devices"))
            if "max_devices_total" in gpu:
                config_number(gpu["max_devices_total"], f"{target}.gpu.max_devices_total")
            if "allowed_devices" in gpu:
                devices = gpu["allowed_devices"]
                if (
                    not isinstance(devices, list)
                    or any(not isinstance(d, str) or not re.fullmatch(r"[A-Za-z0-9_./-]+", d) for d in devices)
                    or len(devices) != len(set(devices))
                ):
                    raise ContextError(f"{target}.gpu.allowed_devices must be a list of distinct quoted device IDs")
                if "max_devices_total" in gpu and len(devices) > gpu["max_devices_total"]:
                    raise ContextError(f"{target}.gpu.allowed_devices exceeds max_devices_total")
        if target == "remote":
            if "ssh_alias" in value:
                alias = value["ssh_alias"]
                if not isinstance(alias, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", alias):
                    raise ContextError("remote.ssh_alias must be an SSH config alias, not a command or credential")
            if "project_root" in value:
                remote_config_path(value["project_root"], "remote.project_root")
            if "launcher" in value:
                launcher = value["launcher"]
                if not isinstance(launcher, str) or launcher not in ("tmux", "slurm"):
                    raise ContextError("remote.launcher must be tmux or slurm")
                if launcher == "slurm" and value.get("gpu", {}).get("allowed_devices"):
                    raise ContextError("Slurm must assign GPUs; do not set remote.gpu.allowed_devices")
            if "slurm" in value:
                slurm = config_mapping(value["slurm"], "remote.slurm", ("partition", "account", "qos", "constraint"))
                for key, item in slurm.items():
                    config_string(item, f"remote.slurm.{key}")
                if value.get("launcher") != "slurm":
                    raise ContextError("Enable remote.launcher: slurm before remote.slurm settings")
    if "llm" in config:
        value = config_mapping(config["llm"], "llm", (
            "provider", "model", "api_key_env", "per_request", "per_run",
            "project_budget", "rate_limits", "retries",
        ))
        for key in ("provider", "model", "api_key_env"):
            if key in value:
                config_string(value[key], f"llm.{key}")
        if "api_key_env" in value and not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value["api_key_env"]):
            raise ContextError("llm.api_key_env must name an environment variable, not contain a secret")
        groups = {
            "per_request": (("max_input_tokens", "max_output_tokens"), 0),
            "per_run": (("max_total_tokens", "max_requests"), 0),
            "project_budget": (("max_total_tokens", "max_requests"), 0),
            "rate_limits": (("max_concurrent_requests", "requests_per_minute", "tokens_per_minute"), 1),
            "retries": (("max_attempts_per_request",), 1),
        }
        for group, (keys, minimum) in groups.items():
            if group in value:
                items = config_mapping(value[group], f"llm.{group}", keys)
                for key, item in items.items():
                    config_number(item, f"llm.{group}.{key}", minimum=minimum)
    if "sync" in config:
        value = config_mapping(config["sync"], "sync", (
            "code_strategy", "data_upload", "result_download", "allow_delete",
        ))
        if "code_strategy" in value and value["code_strategy"] != "git-snapshot":
            raise ContextError("sync.code_strategy must be git-snapshot")
        if "allow_delete" in value:
            config_bool(value["allow_delete"], "sync.allow_delete")
        if "data_upload" in value:
            if not isinstance(value["data_upload"], list):
                raise ContextError("sync.data_upload must be a list")
            for item in value["data_upload"]:
                item = config_mapping(item, "sync.data_upload[]", ("source", "destination"))
                if set(item) != {"source", "destination"}:
                    raise ContextError("Each data upload needs source and destination")
                relative_config_path(item["source"], "sync.data_upload[].source")
                remote_config_path(item["destination"], "sync.data_upload[].destination")
                root = config.get("remote", {}).get("project_root")
                if root and not PurePosixPath(item["destination"]).is_relative_to(PurePosixPath(root)):
                    raise ContextError("Data upload destinations must stay under remote.project_root")
        if "result_download" in value:
            result = config_mapping(value["result_download"], "sync.result_download", ("include", "include_checkpoints"))
            if "include_checkpoints" in result:
                config_bool(result["include_checkpoints"], "sync.result_download.include_checkpoints")
            if "include" in result:
                if not isinstance(result["include"], list):
                    raise ContextError("sync.result_download.include must be a list")
                for item in result["include"]:
                    relative_config_path(item, "sync.result_download.include[]")


def validate_scientist_config(value):
    """Check structure only; rsrch-aisci alone owns Scientist settings and enforcement."""
    value = config_mapping(value, "ai_scientist", ("repo", "task_root", "scientists", "resources"))
    if "repo" in value:
        remote_config_path(value["repo"], "ai_scientist.repo")
    if "task_root" in value:
        relative_config_path(value["task_root"], "ai_scientist.task_root")
    if "scientists" in value:
        scientists = value["scientists"]
        if not isinstance(scientists, dict):
            raise ContextError("ai_scientist.scientists must be a mapping")
        for identity, binding in scientists.items():
            if not isinstance(identity, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", identity):
                raise ContextError("Scientist IDs must be stable lowercase hyphenated names")
            binding = config_mapping(binding, f"ai_scientist.scientists.{identity}", ("task_dir",))
            if "task_dir" not in binding:
                raise ContextError("Each Scientist binding requires task_dir")
            relative_config_path(binding["task_dir"], f"ai_scientist.scientists.{identity}.task_dir")
    if "resources" not in value:
        return
    resources = config_mapping(value["resources"], "ai_scientist.resources", (
        "execution", "local", "llm", "agent", "max_workers", "max_idea_cycles",
        "max_evals_per_attempt", "max_total_cost_usd",
    ))
    try:
        validate_compute_config({key: resources[key] for key in ("execution", "local", "llm") if key in resources})
    except ContextError as error:
        raise ContextError(f"ai_scientist.resources: {error}") from error
    if resources.get("execution", {}).get("default_target", "local") != "local":
        raise ContextError("AI Scientist supports local execution only")
    for key in ("max_workers", "max_idea_cycles", "max_evals_per_attempt"):
        if key in resources:
            config_number(resources[key], f"ai_scientist.resources.{key}", minimum=1)
    if "max_total_cost_usd" in resources:
        config_number(resources["max_total_cost_usd"], "ai_scientist.resources.max_total_cost_usd", integer=False)
    if "agent" in resources:
        agent = config_mapping(resources["agent"], "ai_scientist.resources.agent", (
            "name", "model", "billing", "allow_paid_fallback",
        ))
        for key in ("name", "model", "billing"):
            if key in agent:
                config_string(agent[key], f"ai_scientist.resources.agent.{key}")
        if "allow_paid_fallback" in agent:
            config_bool(agent["allow_paid_fallback"], "ai_scientist.resources.agent.allow_paid_fallback")


def validate_project_config(config):
    if (
        not isinstance(config, dict) or type(config.get("schema_version")) is not int
        or config["schema_version"] != 1 or config.get("project_type") != "research"
        or not isinstance(config.get("created_at"), str) or not config["created_at"]
    ):
        raise ContextError("Incompatible research configuration; expected schema_version: 1 and project_type: research")
    validate_skills(config.get("enabled_skills"))
    if "rsrch-tree" in config["enabled_skills"] and "research_tree" not in config:
        raise ContextError("Enabled rsrch-tree requires a confirmed research_tree configuration")
    if "research_tree" in config:
        validate_tree_policy(config["research_tree"])
    validate_compute_config(config)
    if "ai_scientist" in config:
        validate_scientist_config(config["ai_scientist"])
    return config


def project_config(root):
    """Use only the root YAML, never silently fall back to a second configuration."""
    legacy = root / ".records" / ".rsrch.json"
    if legacy.exists() or legacy.is_symlink():
        raise ContextError(
            "Legacy .records/.rsrch.json requires explicit migration: "
            "run rsrch-init with --migrate-legacy; do not merge two configurations implicitly"
        )
    path = root / CONFIG_NAME
    if not path.exists() and not path.is_symlink():
        raise ContextError("Initialize RSRCH.yaml through rsrch-init after user confirmation")
    return validate_project_config(read_yaml(path))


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
        for local in (root / ".records", root / CONFIG_NAME):
            if local.is_symlink():
                raise ContextError(f"Refusing a symlink: {local}")
        changes = git(
            root, "status", "--porcelain", "--untracked-files=all",
            "--ignored=matching", "--", ".records", CONFIG_NAME,
        ).stdout
        if changes:
            raise ContextError(
                f"Unsynchronized worktree records/configuration at {root}; inspect/import "
                "explicitly before using the central notebook and RSRCH.yaml"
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


def atomic_write(path, text, mode=None):
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ContextError(f"Refusing an unsafe file: {path}")
    if mode is None:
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
    marker = project_config(root)
    if "rsrch-tree" not in marker["enabled_skills"]:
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
