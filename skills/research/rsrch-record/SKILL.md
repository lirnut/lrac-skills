---
name: rsrch-record
description: Maintain substantive MyST research records in the primary project's shared .records/. Keep independent literature investigations and theoretical reasoning in findings, and experiment outcomes, diagnostics and reanalysis in their existing reports; skip routine engineering fixes. Support directions, plans, completed Scientist aisci reports and shared worktrees. Use for “科研记录”“研究方向”“调研发现”“实验方案”“实验报告”“aisci 报告” and substantive research updates or archival.
---

# Research Records

Maintain the project's scientific reasoning and evidence, not a transcript of tool calls or a generic progress log.

## 1. Establish research context

- Try to use this skill throughout a recognized research project, including literature review, theoretical reasoning, negative results, and experiments. Using the skill means assessing whether/where to record, not creating a record for each task.
- Accept an explicit user declaration, established research objectives, or root `RSRCH.yaml` as context. Recognize legacy `.records/.rsrch.json` only as migration context; do not silently rewrite it. Do not classify ordinary software tests or a repository containing the word “research” as sufficient evidence.
- Resolve the actual research project root. Keep its `.records/` there, never inside the installed skill or the central skills-development repository merely because a script lives there.
- In a linked Git worktree, use the primary checkout's central `.records/` and root `RSRCH.yaml`; the bundled tool resolves it automatically. Keep inherited committed notebook/config snapshots untouched. Stop on unsynchronized local records/config rather than bulk-copying or overwriting either copy.
- Read existing project instructions, the research marker if present, and relevant records, including archives. If persistent research setup is wanted or missing in an established research project, try to load `rsrch-init` through the harness's skill mechanism. Do not require it for an explicitly requested record.
- Respect user opt-outs, Plan/read-only mode, and write permissions. In read-only mode, inspect records and propose changes without running write commands.
- Once loaded, assess meaningful research developments during the current task without repeated reminders. Record substantive directions, discoveries, plans, and results; do not create a record for every edit or invent a discovery to fill a template.
- Apply a scientific recording threshold first. Skip port conflicts, path/import typos, ordinary dependency/startup trouble and other routine fixes when they do not affect scientific validity, interpretation, reproducibility or resource accounting. If they do affect an experiment, record only the relevant impact and resolution in its report; do not create an engineering `finding` or a new experiment just to log troubleshooting.

Read [record rules](references/record-rules.md) before allocating IDs, updating records, or archiving.

## 2. Select the record and update policy

| Type | Purpose | Default action |
|---|---|---|
| `direct` | Detailed scientific direction and the logic of the research route | Update the existing direction in place |
| `finding` | Independent literature/source investigation, conceptual analysis or theoretical derivation | Create only for a standalone research question/conclusion; cite reports rather than duplicating their analyses |
| `exp` | A testable experiment proposal belonging to a direction | Allocate the next sub-ID for a substantive plan iteration |
| `exprep` | Results, exploration, error/mechanism diagnosis, review, reanalysis and corrected interpretation for one experiment proposal | Default to updating the existing report, including later offline analysis |
| `aisci` | Exhaustive integrated report for one local Scientist | Allocate after first completed exploration; rewrite the same file after later completed rounds |

- Keep `direct`, `finding`, and `aisci` in one unique main-ID namespace. An `aisci` has no sub-ID and cannot own experiments.
- Give each direction its own increasing experiment sub-ID sequence. Share a `(main-ID, sub-ID)` between exactly one `exp` and at most one `exprep`.
- Require a direction for an experiment and an experiment for its report. Select the relevant direction with the user when unclear; do not attach work arbitrarily or fabricate a direction.
- Treat spelling or clarification edits differently from a changed experimental question, protocol, or evaluation. Link a new plan iteration to its predecessor; do not silently rewrite the plan underlying completed results.
- Do not create an empty report merely because a plan exists. When results arrive, use the plan's IDs even if newer plans have since been created.
- Before creating a `finding`, state its independent research question and why the content is not a section of an existing `exprep/aisci`. Default to the existing report for experiment-derived observations, debugging, sample classification, scoring/usage audits, version comparisons and follow-up interpretation. No new model call does not make offline reanalysis an independent finding.
- Permit an experiment-inspired finding only when it develops a genuinely independent investigation/derivation beyond explaining those runs. Keep run statistics and case-by-case evidence in reports; retain the standalone reasoning and cite them. For multi-experiment retrospectives, update a relevant report or direction with links first; multiple runs alone do not justify a finding. Create a new plan only for a substantively changed experimental question/protocol, not to accommodate another analysis section.
- For Scientist work, try `rsrch-aisci`; only that skill configures Scientist resources in `RSRCH.yaml`. Do not create project `exp/exprep` for its internal trials. Allocate `aisci` only after reconciled complete exploration, including completed negative results, never for preparation or an unresolved run. Use a stable `scientist_id` across restarts/models/rounds; the tool rejects duplicate active/archived identities.

## 3. Create or revise MyST records

Use the bundled tool for ID allocation and creation; it scans active and archived records together. Require Python 3.9+ and Unix `flock` support. Resolve scripts relative to this skill's installation.

```sh
python <skill-base>/scripts/records.py --project <project-root> check
python <skill-base>/scripts/records.py --project <project-root> create direct --title "研究方向"
python <skill-base>/scripts/records.py --project <project-root> create finding --title "调研发现"
python <skill-base>/scripts/records.py --project <project-root> create exp --direction 001 --title "基线实验方案"
python <skill-base>/scripts/records.py --project <project-root> create exprep --direction 001 --sub 001 --title "基线实验报告"
# Only after a complete Scientist exploration, with the full report prepared:
python <skill-base>/scripts/records.py --project <project-root> create aisci \
  --title "完整探索报告" --scientist-id method-search --exploration-complete
```

- Fill the generated [direction](assets/templates/direct.md), [finding](assets/templates/finding.md), [plan](assets/templates/exp.md), [report](assets/templates/exprep.md), or [Scientist report](assets/templates/aisci.md) template using inspected evidence and the user's language.
- Keep the filename, IDs, stable MyST label, and associations consistent. Preserve existing IDs and filenames; do not rename old records just to add zero padding.
- Read a file before updating it. For shared active records, use `read --path <central-relative-path>` to obtain content and `sha256`, then `update --path <same-path> --expected-sha256 <hash>` with replacement Markdown on stdin. The tool locks, rejects stale writes, preserves identity/provenance and updates `updated_at`; reread and reconcile conflicts, never retry by bypassing the hash. Preserve useful reasoning, failed attempts and dated changes.
- For `aisci` creation/update, require `--exploration-complete` as an explicit coordinator attestation, not backend verification. Prepare the exhaustive narrative before allocating and fill the template immediately; recover interrupted publication in that same file. Rewrite the whole integrated report rather than appending a short progress log. Preserve `scientist_id`, filename, ID, creation time, labels, important historical evidence and reasons for changed conclusions. Do not publish active-round claims as completed.
- Distinguish hypotheses, proposed procedures, actual execution, measured results, and interpretation. Mark unknown or unavailable information explicitly. Cite sources, code revisions, data versions, run IDs, and artifact paths where relevant; do not copy secrets or large raw outputs.
- For compute/model-call experiments, record the effective root `RSRCH.yaml` settings/hash, narrower run budget, target/host/job ID, CPU/RAM/GPU request, and available token usage. Missing resource fields are pending, not unlimited; distinguish configured ceilings, requested resources, estimates, and actual usage. API retries consume budgets. Keep remote evidence collection separate from the central notebook; do not mirror `.records/` to a compute node.
- Use MyST labels and references for record relationships. Inspect/add a stable label when linking to a pre-existing manually written record; do not assume it already has one.
- Do not run experiments, install software, or create a publication build merely to populate a record without authorization.
- Use `--source-branch` when recording on behalf of another checkout; otherwise creation detects the branch of `--project`. Use `--source-commit` for an inspected full code hash. Autonomous researcher records use `--tag explr` or automatic `explr`/managed-child inference. Reports inherit their plan's provenance even when written from the primary checkout; preserve the label after adoption.
- Keep `explr` as a tag, not a record type or a claim of success. Under `rsrch-tree`, allocation checks a researcher's direction, deadline and experiment budget; reports remain writable after the researcher stops. Central record writes do not authorize staging, committing or merging the primary branch.

## 4. Archive and verify

- Archive a direction only when its abandonment is established by the user or the agreed research decision, not merely because one experiment failed.
- Close active `rsrch-tree` nodes before whole-direction archival. Completing an experiment or reclaiming its worktree is not abandonment and does not move its records into the archive.
- Move the direction and all of its plans and reports together into `.records/archived/`. Never delete records, strip IDs, renumber, reuse historical IDs, or overwrite archive collisions.
- An independently numbered `aisci` is not part of a direction's archival family, even when linked. Preserve its identity across archives; request explicit restoration before updating an archived report, never allocate another report for the same Scientist.
- Consolidate historical experiment-like findings only on request: read both sides, move substantive evidence into the appropriate report without rewriting old protocols/results, preserve immutable sources, then reduce the old finding to a short migration pointer retaining its filename, ID and stable label. Do not delete/reuse IDs, move unrelated records with a direction, or mistake consolidation for abandonment.

```sh
python <skill-base>/scripts/records.py --project <project-root> archive --direction 001
python <skill-base>/scripts/records.py --project <project-root> check
```

The checker validates filenames, ID uniqueness, associations, and archive placement; it does not validate scientific claims or render MyST. Inspect the content and links separately. Report the paths created, updated, or archived and any missing evidence or validation. Do not claim persistence across sessions unless project instructions are actually read by the next harness.
