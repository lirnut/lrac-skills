# Research record rules

## Contents

- [Storage and identity](#storage-and-identity)
- [Allocation and relationships](#allocation-and-relationships)
- [Recording threshold and routing](#recording-threshold-and-routing)
- [Revision and evidence](#revision-and-evidence)
- [MyST conventions](#myst-conventions)
- [Archival and failure handling](#archival-and-failure-handling)

## Storage and identity

Keep active records directly in the research project's `.records/`; keep archived records in `.records/archived/`. Root `RSRCH.yaml` is the optional `rsrch-init` project's single configuration. Legacy `.records/.rsrch.json` is migration input only, not a second active config. Do not use an installed skill directory as a project's notebook.

Linked Git worktrees share the primary checkout's notebook and root `RSRCH.yaml`. Resolve them through Git metadata, not a fixed number of `../` segments. Do not replace local `.records/` with a symlink. Committed inherited snapshots may remain read-only; uncommitted/untracked/ignored local records or config block routing until explicitly reconciled. Non-Git projects, explicit nested projects, and submodules keep their own boundaries.

Reserve `.records/.tree.json` for optional Git-tree provenance/lifecycle metadata, not an allocation counter. Central writes can leave the primary checkout dirty; its commits and merges remain human-controlled.

| Type | Filename |
|---|---|
| Direction | `<main>-direct-<title>.md` |
| Finding | `<main>-finding-<title>.md` |
| AI Scientist report | `<main>-aisci-<title>.md` |
| Experiment plan | `<main>-<sub>-exp-<title>.md` |
| Experiment report | `<main>-<sub>-exprep-<title>.md` |

Use positive integer IDs. Format newly allocated IDs with at least three digits, for example `001` or `1000`. Preserve older unpadded IDs; compare IDs numerically, so `1` and `001` are the same ID. Allow descriptive Unicode titles and internal hyphens; reject path separators, control characters, and filesystem-reserved punctuation. Preserve filenames when updating content, even if the displayed title changes.

Examples:

```text
RSRCH.yaml
.records/
  001-direct-条件序列研究路线.md
  002-finding-文献中的评价差异.md
  001-001-exp-初始基线方案.md
  001-001-exprep-初始基线报告.md
  001-002-exp-匹配对照方案.md
  archived/
    003-direct-已放弃方向.md
    003-001-exp-可行性验证.md
    003-001-exprep-可行性结果.md
```

## Allocation and relationships

1. Scan active and archived records before allocation. Never use file count, the last active record, or an apparent numbering gap to choose an ID.
2. Allocate a new `direct`, `finding` or `aisci` using the largest historical main ID plus one. Each main ID belongs to exactly one main record across all three types.
3. Allocate a new `exp` using the largest historical sub-ID under its direction plus one. Start at `001` for a direction without experiments. Do not consume a new main ID.
4. Create `exprep` with the IDs of the specific existing `exp`, not the newest experiment by default. Allow a plan without a report; reject a report without a plan.
5. Permit one plan and one report to share the same `(main, sub)` pair. Reject two plans or two reports for that pair even if their titles differ.
6. Require every experiment's main ID to resolve to a `direct`, not a `finding` or `aisci`. Reject new plans or reports under archived directions.
7. Keep a direction, its plans, and its reports consistently active or archived. Retain historical gaps and never fill them.

Use the supplied tool to serialize allocation and creation under an advisory lock on the `.records/` directory. It uses exclusive file creation and refuses ambiguous existing records. Cooperating invocations cannot allocate the same ID. Do not bypass its errors by deleting, renaming, or ignoring existing records.

Use the same directory lock for shared updates. `read --path .records/<filename>` returns content and its SHA-256; `update --path .records/<filename> --expected-sha256 <hash>` reads replacement Markdown from stdin and rejects a stale hash. It preserves IDs, creation time, existing stable labels, and autonomous origin. Do not use direct file replacement to circumvent a concurrent edit.

Do not maintain an independent counter or index that can drift from the files. If an existing record is malformed or conflicting, explain the problem and obtain authorization for a targeted repair.

## Recording threshold and routing

Record scientific progress, not an execution diary. First decide whether the event
changes scientific understanding, validity, reproducibility or material resource
accounting. A port conflict, corrected path/import, routine installation/startup
repair, or passing a plumbing check alone usually warrants no research entry.
Keep necessary operational details in existing logs or engineering documentation,
without creating another document simply to prove the fix was recorded.

If an operational fault affects a run, its results, comparability, unaccounted paid
requests or data integrity, record the relevant impact and resolution in that run's
`exprep` (Scientist internal work: its `aisci`), retaining negative/unknown outcomes.
Do not hide scientific consequences under the “routine fix” exemption.

Choose the destination before allocating an ID:

| Content | Destination |
|---|---|
| Independent literature/source investigation, conceptual distinction or theoretical derivation | `finding`, if not already covered |
| Run results, failures, candidate exploration and follow-up interpretation | Existing `exprep` |
| Error taxonomy, case-by-case output review, mechanism diagnosis of existing runs | Existing `exprep`, even when no new calls occur |
| Recomputed scores, accounting/label audits, corrected conclusions | Existing `exprep`, preserving original values and reasons for correction |
| Multi-version comparison or experimental strategy retrospective | Relevant report with cross-references; update `direct` for route decisions |
| New experimental question, intervention or evaluation protocol | New `exp`; its eventual `exprep` |
| Scientist-internal trials and integrated outcomes | The same Scientist's `aisci` after completion |
| Routine engineering repair without scientific consequences | No research record |

Before a new `finding`, articulate the standalone research question, independent
investigation/derivation, and why an existing report cannot hold it. “I observed
something”, “the user asked why the score is low”, “this is offline” and “several
experiments were compared” do not pass that test by themselves. An experimental
observation can motivate independent conceptual work, but extraction is not
automatic: keep case details/statistics in reports and cite them from the new
reasoning. Mixed documents should separate these roles without repeating the
entire experiment narrative. Do not gate scientific judgment with title keywords,
word counts or a new mandatory metadata field.

For user-requested historical consolidation, inspect the source finding, destination
report and references; verify the actual experiment association, not just its title.
Move substantial analyses into the report with original scope, dates, uncertainty,
negative evidence and source provenance. Do not rewrite the completed run's
pre-execution protocol or imply that a later analysis was preregistered. Reconcile
hash-checked updates before shrinking the finding to a short pointer with the same
filename, ID, creation time and MyST label. Preserve protected origin metadata.
Keep original bytes in an authorized evidence snapshot if needed for traceability,
and do not change an existing immutable/hash-sealed artifact or its expected hash.
Do not spread large content copies across multiple reports; assign a primary home
and cross-reference others. Do not delete/reuse historical IDs or use whole-direction
archival for this housekeeping.

## Revision and evidence

- **Direction:** keep one detailed living description of the problem, motivation, hypotheses, route logic, evidence, alternatives, risks, and stopping criteria. Prefer in-place revision. Use a new direction only for a genuinely separate scientific route, not every wording change.
- **Finding:** capture an independent literature/source investigation, conceptual analysis or theoretical derivation, including sources, reasoning, uncertainty and standalone conclusion. It can link several directions or none; its own main ID is independent. Correct the same finding in place. Do not use findings as extra experiment reports, implementation logs or troubleshooting notes.
- **Plan:** state the question, hypotheses, controls, variables, procedure, resource limits, metrics, and decision criteria before execution where possible. Prefer a new sub-ID for substantive iterations. Link predecessor and successor plans without retroactively changing the protocol that produced old results.
- **Report:** collect the actual configuration, run identifiers, artifacts, results, interpretation, and limits for one plan. Update the same report for additional runs, offline diagnosis, sample reviews, scoring audits and reanalysis. Keep per-run entries, negative results, consequential errors, and explanations for revised conclusions; omit incidental repairs.
- **Scientist report (`aisci`):** allocate only after a complete exploration has ended and terminal evidence is reconciled. A completed failure/budget exhaustion is eligible; preparation, running work and unresolved interruptions are not. Require `--scientist-id <stable-id> --exploration-complete` when creating and `--exploration-complete` when updating. Completion is an evidence-based coordinator attestation, not a tool-verified runtime fact. Do not reserve a main ID early. Prepare the full report first; if interrupted after allocation, finish the same file.
- Give each Scientist exactly one report across active/archive records. Record its stable lowercase hyphenated `scientist_id` in frontmatter; repository, model, run ID and task title do not define that identity. Later completed rounds rewrite the whole same report, preserving identity, stable labels and important earlier evidence. Use the extensive template to explain hypotheses, implementations, evaluation, failures, usage, changed conclusions and reproduction in depth; do not substitute a short summary, pad text or invent absent evidence. Scientist-internal experiments need no project `exp/exprep` records. Only `rsrch-aisci` configures its dedicated resources.

Read before editing; preserve `created_at`, IDs, and stable labels, and update `updated_at` in UTC. Add a short dated change entry for meaningful changes rather than replacing prior evidence silently. “Update in place” refers to the document's identity, not to erasing its scientific history.

Keep proposed, executed, observed, and inferred statements separate. Report the actual evaluation population, units, controls, repetitions, and uncertainty when applicable. Distinguish engineering checks from method-level evidence. Leave unavailable details explicitly pending rather than inventing runs, measurements, citations, or causal conclusions.

Keep large logs and datasets outside the report; link authorized artifacts with their identifiers or hashes when useful. Do not copy credentials, personal data, or proprietary raw material into records.

## MyST conventions

Use the five bundled templates as editable MyST Markdown, not as a requirement to build a site or install a publishing stack.

- Keep YAML frontmatter with `record_id`, `record_type`, `main_id`, `sub_id`, `title`, `created_at`, and `updated_at`. Quote numeric IDs to preserve zero padding.
- New records also carry `tags` and optional `source_branch`, `source_commit`, and `researcher_branch`. Tool-generated values are JSON-compatible YAML; simple legacy inline/block tag lists are recognized. Existing records need not be bulk-migrated.
- Apply `tags: [explr]` only to autonomous exploration, including its ordinary `exp` and `exprep` records and distinct findings. Managed child branches inherit the researcher's origin, and reports inherit their plan's tags. Do not remove the origin after human adoption or mark all agent-written controlled work as autonomous.
- Use `null` for a direction/finding/aisci's `sub_id`; use the experiment's sub-ID for plans and reports.
- Use a stable explicit label independent of the title:

  ```markdown
  (rsrch-direct-001)=
  # Research direction

  (rsrch-exp-001-001)=
  # Experiment plan

  关联方向：{ref}`rsrch-direct-001`
  ```

- Use `rsrch-finding-002` and `rsrch-exprep-001-001` analogously. Canonicalize label numbers to at least three digits even when preserving an old unpadded filename.
- Use `rsrch-aisci-003` for a Scientist report. Link related directions explicitly; its own main ID is independent. Keep immutable raw evidence outside this rewritable report and freeze an export before using its contents as a downstream hashed input.
- Inspect existing manually written records before linking to them; add missing labels only with appropriate edit permission.
- Use ordinary Markdown headings, tables, fenced directives, mathematics, and source links as needed. Do not assume citations resolve without a bibliography or references resolve without a MyST project build.
- Avoid relative filename links between records when a stable MyST label suffices; archival changes file locations.

The structural checker reads `aisci` Scientist identity for uniqueness, but does not
fully validate frontmatter, render MyST, audit evidence, or repair links. Review
those separately; do not claim a successful publication build from a structural check.

## Archival and failure handling

Archive only an explicitly abandoned direction and its full experiment family. A failed result alone does not establish abandonment. Move files without changing their basenames or contents.

An `aisci` report is independent, may link multiple directions, and is never moved
with a direction's family. No new automatic Scientist archival command is added.
For an already archived Scientist report, request explicit restoration before
updating; active/archive identity uniqueness forbids creating a replacement report.

Preflight the entire family before moving anything. Refuse existing destination files, including unrelated ones. The tool uses no-overwrite moves and attempts rollback if a move fails; if rollback cannot finish, report the remaining paths for recovery rather than deleting evidence. A hard process interruption is not an atomic whole-family transaction; inspect and repair mixed placement explicitly before proceeding.

Keep archived files indefinitely. Never delete a direction, plan, report, or old ID because it is no longer useful. Do not restore or renumber archived work automatically; clarify whether the user wants the same direction restored or a scientifically distinct route created.

Treat malformed filenames, duplicate numeric IDs, orphan reports, symlinks, unknown active subdirectories, and mixed archive placement as blocking structural errors for write operations. Do not silently skip a historical Markdown file when assigning IDs.
