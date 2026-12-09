---
name: rsrch-tree
description: Manage lightweight Git research trees with direct idea branches, optional exp branches, bounded autonomous explr researchers, root .wt/ worktrees, centralized records, and safe workspace retirement. Use for “科研分支管理”“实验树”“多方向并行”“自主探索”“explr 分支” and cleaning completed research workspaces. Keep primary-branch adoption human-controlled.
---

# Git Research Tree

Use Git for code isolation and immutable source snapshots, and the project's central notebook for scientific context. Do not install a scheduler, database, plugin, or background listener.

## 1. Establish the project and approval boundary

- Load `rsrch-init` and `rsrch-record` when available. Read project instructions, root `RSRCH.yaml`, relevant directions/plans/reports, and the current tree before creating work. YAML config reads require PyYAML; report missing dependencies, never install them implicitly. Legacy `.records/.rsrch.json` requires separately approved migration via `rsrch-init --migrate-legacy`.
- Resolve a linked checkout to its primary working directory; the bundled scripts do this automatically. Preserve explicit nested-project and submodule boundaries. Do not initialize the skills-development repository as a research project.
- Ask for missing configuration through the harness's question tool, or ordinary conversation. Confirm the actual primary branch, central record writes, `.wt/`, live workspace limit, and cleanup policy. Reuse answers; do not ask again for every experiment.
- Enable this skill explicitly through `rsrch-init`; a saved skill name alone neither starts agents nor authorizes compute. Respect Plan/read-only mode, opt-outs, and harness permissions.
- Read active execution/local/remote/LLM/sync fields from the primary project's one `RSRCH.yaml`. Ordinary tree researchers share those ceilings; their contracts may only narrow them. Scientist resources are separate and exclusively managed by `rsrch-aisci`. Missing/commented fields are unconfigured, not unlimited. Worktree limits do not authorize compute concurrency, remote transfer, installation, or paid fallback.
- Keep the primary branch human-controlled: do not stage, commit, merge, rebase, reset, or push it. Central `.records/` changes may remain pending for human submission. Do not edit primary-checkout code.

```sh
python <tree-skill>/scripts/tree.py --project <checkout-root> list
```

Read [Git lifecycle](references/git-lifecycle.md) before branch creation, run registration, completion, or cleanup.

## 2. Choose the smallest useful isolation

| Branch | Purpose | Scientific control |
|---|---|---|
| `direct/<main>-<slug>` | One established research direction | Human-approved route |
| `exp/<main>/<sub>-<slug>` | An experiment needing a separate code line | Its existing experiment plan |
| `explr/<main>/<researcher-slug>` | A relatively independent autonomous researcher | A bounded, approved contract under an active `direct` |

- Allocate IDs through `rsrch-record`, never from branch counts. Branch prefixes are `direct`, `exp`, and `explr`; `aisci` is an independent main-ID Scientist report, not a tree node or direction. Leave Scientist delegation and its exclusive `ai_scientist.resources` configuration to `rsrch-aisci`; do not inherit or edit that section for ordinary tree work.
- Create another worktree only for useful isolation or parallelism. Run serial experiments as separate commits on the same `direct` or `explr` branch, with distinct plan IDs and run snapshots.
- Keep every managed workspace directly under the primary project's `.wt/`, never under a child worktree's own `.wt/`. The tool uses a local Git exclude rule rather than modifying or committing the primary checkout's `.gitignore`.
- Treat branch names as labels, not proof of ancestry. Record the logical parent and exact base commit. Children may descend from a completed experiment's frozen snapshot.
- Give each branch/worktree one owner. Do not switch or edit another researcher's checkout. Do not copy uncommitted changes into another branch implicitly.

## 3. Run a bounded researcher, not an unbounded swarm

Read [dispatch and researcher contracts](references/dispatch.md) before starting an `explr` researcher or handing work to another agent.

- Create a separate `explr` branch from the selected `direct` commit. Establish goal, allowed code paths, evaluation protocol, resource budget, experiment/run limits, deadline, and stopping conditions before dispatch.
- Let it propose, implement, run, analyze, and iterate ordinary `exp`/`exprep` records within that contract without requesting approval for each step. Require new approval for a changed direction, evaluation contract, resources, or autonomy boundary.
- Use one coordinator and bounded workers; do not allow workers to spawn more researchers. Use the current harness's permitted agent mechanism, not a mandatory platform dependency. If unavailable, execute serially or return a task packet; do not claim dispatch occurred.
- Pass only the contract, workspace, relevant record paths, source commit, and required skills. Return status, commits, record paths, validation, and unresolved concerns—not full chat histories.
- React to completion notifications; do not maintain frequent polling or idle continuation loops. Respect configured models and permissions; do not invent provider/model IDs.

## 4. Record and freeze the actual experiment

- Write all findings, plans and reports through `rsrch-record` to the primary `.records/`. Do not maintain competing notebooks or replace unsynchronized local notes.
- Apply `tags: [explr]` to autonomous exploration records. Inherit the researcher's provenance in reports and child experiment branches; preserve it after human adoption. Do not confuse agent-authored controlled work with autonomous exploration.
- Commit code before registering a run. Register its immutable source snapshot, then launch only the approved command using that commit. Uncommitted/ignored code is not part of the snapshot.
- Use configured `execution.default_target` or `run-start --target local/remote` when target resources are active. Registration snapshots the active compute configuration/hash and checks configured project/target job-count ceilings under the central lock. Registered running tasks reserve slots until reconciled; this does not allocate CPU/GPU/RAM, meter tokens, or enforce wall time.
- Keep local code and records authoritative for remote execution. Deploy approved fixed snapshots into distinct run directories and collect only approved results, never mirror `.records/`, `.wt/`, or credentials. An SSH disconnect is unknown status, not permission to relaunch or release resources.
- Track actual run IDs, code/data/environment versions, artifacts, results and uncertainty in the matching `exprep`. A registered run is not evidence that anything executed or succeeded.
- Stop at the contract boundary. The tools check new experiment allocations and registered starts; they do not terminate external processes, meter tokens, or enforce arbitrary shell/filesystem access.

## 5. Close nodes and reclaim workspaces

- On a meaningful completion, finish actual processes, reconcile registered runs, save the report centrally, then call `complete`. Have the coordinator reclaim workspaces after their workers stop; do not remove an agent's current working directory. With `auto_cleanup`, completion attempts safe retirement; it is a workflow step, not an always-running service.
- Preserve source snapshots and all positive/negative evidence. Hide completed nodes in the default tree view; use `list --all` for history.
- Never force-remove a dirty/locked checkout or one containing ignored artifacts. A blocked cleanup remains visible and can be retried. Do not stash, reset, or delete files to make cleanup pass.
- Retain unmerged branches for review. Prune only after Git proves ancestry into the configured primary branch and a retained snapshot matches. Do not infer squash/rebase adoption.
- Do not merge into `direct` or the primary branch automatically. Distinguish completed experiments from abandoned directions: only the latter use whole-family `.records/archived/` archival.

Report the branch/workspace, central record paths, source snapshot, actual validation, and any blocked cleanup or pending human adoption.
