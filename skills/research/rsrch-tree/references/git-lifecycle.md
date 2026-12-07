# Git research lifecycle

## Contents

- [Configuration and storage](#configuration-and-storage)
- [Create code branches](#create-code-branches)
- [Register runs](#register-runs)
- [Complete and reclaim](#complete-and-reclaim)
- [Recovery boundaries](#recovery-boundaries)

## Configuration and storage

Require Python 3.9+, PyYAML, Git, and Unix `flock`. Resolve every script from its installed skill directory; no sibling installation is assumed. Configure through `rsrch-init` after confirming these values:

```sh
python <init-skill>/scripts/init_research.py --project <root> \
  --enable rsrch-tree --primary-branch main --max-worktrees 2 --auto-cleanup
```

Use the actual primary branch, not `main` by assumption. Enabling `rsrch-tree` requires a Git checkout root and a confirmed existing local primary branch. Root `RSRCH.yaml` stores:

```yaml
research_tree:
  primary_branch: main
  worktree_dir: .wt
  max_worktrees: 2
  auto_cleanup: true
```

Keep identity, enabled skills, Git-tree settings, resource ceilings, experimental
LLM budgets, and remote sync policy in this single YAML. Legacy `.records/.rsrch.json`
requires explicitly approved migration using `rsrch-init --migrate-legacy`, which
retains original bytes as `.records/.rsrch.json.bak`; old installed tools need updating.
Never silently fall back to JSON or merge divergent configurations.

Keep logical parents, base commits, researcher contracts, run registrations, and lifecycle status in `.records/.tree.json`. This is notebook metadata, not an independent database, code store, or ID counter. Git refs and `git worktree list` remain authoritative for actual code/checkouts. Do not rewrite the manifest to bypass ownership, budget, or recovery errors.

All scripts in this skill lock the same central `.records/` directory as record allocation and updates. They never stage or commit its contents. Humans retain control over versioning central records and adopting code into the primary branch.

The first workspace creation adds `/.wt/` to Git's local `info/exclude` if needed. It refuses tracked `.wt` contents, links, existing destination paths, and exceeding the live worktree limit. `--no-worktree` creates only a branch and consumes no workspace slot. Ignored artifacts elsewhere are not copied or initialized automatically.

## Create code branches

Create a scientific direction record with `rsrch-record` first, then create its code line:

```sh
python <tree-skill>/scripts/tree.py --project <root> create direct \
  --direction 001 --slug route
```

The branch is `direct/001-route`; its workspace is `<root>/.wt/direct-001-route`. It starts from the configured primary branch unless an explicit `--base` commit/ref is supplied.

For an isolated experiment, allocate the plan centrally first:

```sh
python <record-skill>/scripts/records.py --project <root> create exp \
  --direction 001 --title "匹配对照" --source-branch direct/001-route
python <tree-skill>/scripts/tree.py --project <root> create exp \
  --direction 001 --sub 001 --slug control --parent direct/001-route
```

Use the sub-ID actually returned by the allocator, not the example's `001`. The branch is `exp/001/001-control`. A child records and inherits its parent's exact committed revision; it does not inherit uncommitted files or silently follow a moving branch later.

Serial experiments need no new code branch: allocate the next plan, commit that change on the existing `direct`/`explr` branch, and bind the run with `--sub`. A completed experiment may be a later experiment's parent; use its retained snapshot even after safe pruning of the old branch.

Create an autonomous researcher only with an approved contract:

```sh
python <tree-skill>/scripts/tree.py --project <root> create explr \
  --direction 001 --slug researcher-a --parent direct/001-route \
  --brief <approved-brief.json>
```

This creates `explr/001/researcher-a`, not an alternative record type. Allocate its plans using `--project <its-worktree>` or explicit `--source-branch explr/001/researcher-a`. Reports inherit provenance from their plans even when written from the primary checkout. Child experiment branches must reference plans belonging to that researcher.

## Register runs

Commit the intended code and verify the approved environment/data/protocol before launch. Registration does not launch anything:

```sh
python <tree-skill>/scripts/tree.py --project <root> run-start \
  --branch exp/001/001-control --run-id control-seed-1
```

For a serial experiment on a `direct`/`explr` branch, additionally supply `--sub <plan-sub-ID>`. Registration creates `refs/tags/rsrch/runs/<run-id>` at the exact source commit and records it in the manifest. Use that immutable revision for actual execution; inspect ignored dependencies/data separately. Do not claim a working-tree launch is reproducible merely because a tag exists.

When local/remote resources are active, select `execution.default_target` in root
YAML or pass `--target local/remote`. Registration freezes `execution_target`,
`execution_config` (active execution/local/remote/LLM/sync groups), and
`project_config_sha256`. Later YAML edits do not rewrite this run's snapshot.
Configured project/target `max_concurrent_jobs` are checked across registered
running jobs under the shared lock. Unknown-target older runs conservatively
consume either target's slots; reconcile them rather than deleting registrations.
This checks job-count ceilings only, not actual CPU/RAM/GPU/token consumption.

After the actual process terminates:

```sh
python <tree-skill>/scripts/tree.py --project <root> run-finish \
  --branch exp/001/001-control --run-id control-seed-1 --status finished
```

Use `failed` or `cancelled` where appropriate. Write actual source hashes, configuration, run IDs, artifacts and evidence into the corresponding `exprep`. Status bookkeeping does not prove a process exited or establish scientific success.

Preserve answered experiments' source history. Do not rebase or force-update experiment branches, run tags, or completion snapshots. Repair a provisional engineering failure with another recorded commit/run; use a new plan for a changed scientific question or evaluation.

## Complete and reclaim

After verifying all external workers/processes stopped and saving the report:

```sh
python <tree-skill>/scripts/tree.py --project <root> complete \
  --branch exp/001/001-control --idle-confirmed
```

An experiment requires its matching report; a researcher requires reports for its allocated plans; parents cannot close while registered child nodes remain active. The tool cannot judge whether a template contains adequate scientific evidence—inspect it before completion.

Completion retains `refs/tags/rsrch/snapshots/<branch>` and marks the node completed. With `auto_cleanup`, it attempts `git worktree remove` without force. Tracked changes, untracked files, ignored files, locked workspaces, and registered live runs block removal. Calling from inside the workspace also blocks removal: return the worker's result and let the coordinator clean up from outside it after the worker stops. Do not remove artifacts just to satisfy cleanup; move only authorized outputs to durable storage and verify their references first.

Retry blocked cleanup after addressing the actual issue:

```sh
python <tree-skill>/scripts/tree.py --project <root> cleanup \
  --branch exp/001/001-control --idle-confirmed
python <tree-skill>/scripts/tree.py --project <root> list --all
```

Completed nodes without a remaining workspace are hidden by default; their scientific records are not moved or deleted. Only abandoned directions use `rsrch-record archive`, after closing active tree nodes.

Keep unmerged branches for human review. After a human merges, `prune --branch <name> --idle-confirmed` only deletes a completed, cleaned branch when its tip matches its retained snapshot and is an ancestor of the configured primary branch. It never force-deletes or assumes a squash/rebase merge. Snapshot refs remain reachable; a hash written in Markdown alone would not prevent Git GC.

## Recovery boundaries

The notebook update and Git operations are separate transactions. If interrupted between them, inspect actual refs, worktrees and snapshots; preserve any created branch/workspace and reconcile explicitly. Do not automatically recreate an existing branch, delete unknown directories, or erase manifest entries to retry.

Unsynchronized `.records/` or `RSRCH.yaml` modifications in a linked checkout block central routing. Review and import them explicitly; never bulk-copy over the central notebook/configuration or delete the local files implicitly. Committed inherited copies stay untouched.

Neither `RSRCH.yaml`, the manifest, nor `AGENTS.md` enforces OS-level isolation. Compute/process shutdown, path permissions, credential protection, and hard spending limits belong to the harness/runtime. Report missing enforcement rather than claiming it exists.
