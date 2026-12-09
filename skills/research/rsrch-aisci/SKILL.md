---
name: rsrch-aisci
description: Manage local AI Scientist delegations for a research project, including task creation/adoption, instruction and context updates, dedicated resources in RSRCH.yaml, verified execution status, and one exhaustive main-ID aisci report per Scientist after completed exploration. Use for “交给 aisci”“操纵我的 Scientist”“同步给 Scientist”“配置 Scientist 资源”“收回 Scientist 成果” or explicit rsrch-aisci invocation. Keep remote Scientists out of scope and default activation opt-in.
---

# Local AI Scientist

Act as the user's interface to an existing local Scientist, not as another research engine or scheduler. Let the user advance one part manually while delegating another part autonomously within an approved contract.

## 1. Establish identity and opt-in

- Read project instructions, the primary project's `RSRCH.yaml`, and relevant records. Try loading `rsrch-init` and `rsrch-record`; resolve linked worktrees to their primary project.
- On an explicit operational invocation, enable `rsrch-aisci` through the installed initializer's `--enable rsrch-aisci`. Do not enable it for skill authoring/discussion, mere name mentions, read-only work, or in this skills-development repository.
- Require separately approved migration for a legacy JSON project. Preserve deliberate pauses; ask before reactivating a paused workflow. A request to view existing status does not authorize compute.
- Restore configured context without starting/resuming work. Saving an enabled name is not successful skill loading or a persistent service.
- Select the local Scientist repository explicitly; never choose the first `~/Repos/AI-*` match. Read its instructions and real task adapter before changing files.
- Give each independent Scientist a stable lowercase hyphenated `scientist_id`, not a process, model, repository, or run identity. Preserve it across rounds, restarts and model changes.

## 2. Configure Scientist resources exclusively

Read [local workflow and configuration](references/local-scientist-workflow.md) before configuration, task adoption, execution or recovery.

- Own the `ai_scientist` section of root `RSRCH.yaml`, including all Scientist resource settings. Other skills may preserve and structurally validate it, but must not fill, tune or replace it.
- Keep ordinary top-level `execution/local/remote/llm/sync` separate. Do not inherit their defaults, spend their budgets, or duplicate Scientist limits there. Do not manage ordinary experiments through this skill.
- Edit only confirmed fields, preserving comments, unrelated YAML, quoting and permissions. Validate using the installed initializer's `--check`; this is validation, not delegation of configuration ownership.
- Share `ai_scientist.resources` totals across all project Scientists and their subprocesses. Per-Scientist/task allocations may only narrow them. Missing fields are unconfigured, never unlimited. Unknown/in-flight consumption stays reserved; restarts do not reset budget.
- Separate research-agent billing/model from experimental model calls. Verify backend capabilities and controls before launching; do not claim YAML provides hardware isolation, token metering, dollar enforcement or termination.
- Do not use SSH, remote runners or remote Scientist tasks. Local containers may use approved model APIs; “local” does not grant data egress permission.

## 3. Create, adopt, update or operate a delegation

- Reconcile an existing task and its active runs before creating anything. Persist the binding under `ai_scientist.scientists`; keep task/run evidence in the Scientist directory, not a second configuration or notebook.
- Use the [task template](assets/task-template.md) for goal, manual/autonomous division, allowed candidate paths, fixed evaluation, resource allocation, stopping conditions and deliverables. Reuse relevant project findings as a reviewed context brief; do not mirror `.records/`, credentials, data or the whole project.
- Prepare tasks without compute unless launch was requested and already authorized. Do not allocate a formal record ID during preparation or running; use Scientist/task IDs. Do not create project `exp/exprep` for each Scientist-internal trial.
- Freeze approved source commits and task inputs. Do not auto-commit user changes or run from a falsely clean provenance claim. Isolate candidate edits from the user's working checkout, trusted evaluation and project configuration.
- Allow ordinary hypotheses, implementations and retries within the contract without repeated approval. Ask only for expanding scope, resources, evaluation or permissions. Do not allow nested researcher spawning outside the approved worker allocation.
- Translate settings into the inspected backend's actual arguments; retain effective settings, config hash, source/candidate versions, allocation, run IDs, process/container identities, logs and terminal evidence.
- For active-run updates, verify live instruction support and receipt. Otherwise stage a next-round revision or stop/restart under authorization; overwriting `task.md` is not proof the running Scientist received it.
- On resume, reconcile the same run and remaining allocation before dispatch. Lost responses or missing files mean unknown status, not permission to retry. Prefer completion events; do not install listeners or busy-poll.
- Stop only verified owned work; distinguish requested cancellation from confirmed termination, including paid API calls. Disabling this skill does not stop existing work. Never clean uncertain active artifacts or merge results automatically.

## 4. Publish one exhaustive report after completion

- Treat exploration as complete only after an explicit terminal outcome and reconciliation of processes, requests, costs and evidence. A failed or budget-exhausted exploration may complete; a lost/crashed unresolved run has not. Completion does not mean scientific success.
- At the first completed exploration, allocate `aisci` in the shared `direct/finding/aisci` main-ID namespace using `rsrch-record`. Pass `--scientist-id <stable-id> --exploration-complete`; the flag attests inspected evidence, it does not inspect the backend.
- Use the installed record tool, not a sibling-source import:

```sh
python <record-skill>/scripts/records.py --project <project> create aisci \
  --title "Scientist 完整探索报告" --scientist-id <stable-id> --exploration-complete
python <record-skill>/scripts/records.py --project <project> read --path .records/<report>.md
python <record-skill>/scripts/records.py --project <project> update \
  --path .records/<report>.md --expected-sha256 <read-hash> --exploration-complete < <prepared-report>
```

- Prepare the full narrative before allocating; fill the created template immediately and recover an interrupted publication by updating that same file, never allocating a replacement ID.
- Search active and archived `aisci` identities before publication. Later completed rounds rewrite the same active file, preserving ID, filename, creation time, Scientist identity and stable MyST label. If archived, request explicit restoration rather than creating a duplicate.
- Use the record skill's exhaustive `aisci` template: write a very long, detailed research account, not an executive summary or appended status log. Expand important hypotheses, candidate evolution, implementations, evaluations, failures, resource evidence and reproducibility. Do not pad with invented details.
- Rewrite the integrated whole while retaining scientifically important previous evidence, negative results and explanations for changed conclusions. Keep immutable raw artifacts outside the living report; downstream frozen inputs must not depend on its changing bytes.
- Preserve concurrent edits through hash-checked updates. Record-tool checks do not validate scientific claims, completeness or report length.

Report the actual operation, task/Scientist identity, configuration changes, verified status and evidence paths, report path if eligible, and any missing control or pending human adoption. Never equate preparation, launch, process exit, report publication and scientific success.
