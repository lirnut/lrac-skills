---
name: rsrch-init
description: Confirm and initialize scientific research projects and restore their workflow through root RSRCH.yaml. Configure enabled research skills, shared records, optional Git trees, CPU/RAM/GPU resources, experimental LLM token budgets, and remote sync rules. Use for “这是科研项目”“初始化科研项目”“启用科研技能”“科研项目规范”“科研资源配置” and restoring or explicitly migrating an existing research project.
---

# Initialize a Research Project

Establish research context and try to activate its available research skills. Keep initialization separate from doing experiments or manufacturing reports.

## 1. Recognize the project

- Read the user's task, project instructions, and available project evidence. Accept an explicit research declaration or a clear scientific question and research workflow, such as theory development, literature investigation, or hypothesis-driven empirical evaluation.
- Do not infer research solely from an ordinary test suite, a paper citation, a directory name, or the fact that this skill is being authored. Ask when classification or the intended project root is genuinely uncertain.
- Inspect root `RSRCH.yaml`, `AGENTS.md`, and any legacy `.records/.rsrch.json`. Respect a user's refusal, paused recording, conflicting project instructions, and nested project boundaries.
- In a linked Git worktree, resolve the primary checkout before reading/writing research context; the script does this automatically. Refuse unsynchronized worktree-local records or `RSRCH.yaml` instead of copying over them. Keep explicitly nested non-worktree projects and submodules independent.
- Try to initialize an established research project when writes are permitted; do not require a separate request for experiment logging. Before first setup, use the harness's question tool when available, or ordinary conversation, to confirm unanswered choices: project identity/root, enabled skills, and shared records. Existing explicit answers count as confirmation. In Plan/read-only mode, propose without writing.
- Ask about Git-tree settings only if multi-direction/experiment isolation or autonomous exploration is wanted: actual human-controlled primary branch, root `.wt/`, live-worktree limit, and safe completion cleanup. Offer defaults in one concise round; do not enable `rsrch-tree` or autonomous work merely because the project is research.
- Reuse persisted choices on later sessions; ask only about missing/conflicting values or requested changes. Keep the Python CLI noninteractive so `--check` and scripted use never block on questions.
- Offer resource configuration in the same setup: local/remote targets, CPU/RAM, optional GPU, experimental model-call budgets, and sync choices. Read [project configuration](references/project-config.md) for field meanings. Enable only confirmed fields; leave unused groups commented in the complete template. Permit setup without compute configuration, asking later only when a run needs unapproved resources. Do not infer authorization from hardware detection.
- Exclude Scientist resources from that setup: only `rsrch-aisci` selects/edits the dedicated `ai_scientist` section. Preserve and structurally validate existing Scientist settings without tuning them or copying ordinary resource defaults into them.

## 2. Persist the research workflow

Resolve the standalone script from this skill's base directory. Require Python 3.9+, Unix `flock`, and PyYAML in that interpreter for YAML operations. Report a missing dependency; do not install it automatically.

```sh
python <skill-base>/scripts/init_research.py --project <project-root> --check
python <skill-base>/scripts/init_research.py --project <project-root>
```

Create or reconcile:

- Root `RSRCH.yaml`: the single project configuration, starting with version, `project_type: research`, creation time, and `enabled_skills: [rsrch-record]`. Include the Chinese-commented [template](assets/RSRCH.yaml) for project metadata, Git tree, execution policy, local/remote CPU/RAM/GPU, LLM tokens/rates/retries, and sync.
- `.records/archived/`: the archive location, without allocating any record IDs.
- A bounded `rsrch-init` block in the root `AGENTS.md`: declare research context and instruct future agents to try loading the configured research skills.

Preserve all instructions outside the managed block. Refuse symlinks, malformed/multiple managed blocks, invalid YAML, duplicate keys, and incompatible configurations rather than replacing user content. Preserve timestamps, custom metadata, active settings, and comments; do not churn unchanged files. Existing-file CLI changes surgically update only enabled skills and Git-tree settings. Edit approved resource fields locally without round-tripping the whole YAML through a serializer; read it first and validate after editing.

For a legacy project, inspect settings and obtain migration approval, then run separately:

```sh
python <skill-base>/scripts/init_research.py --project <project-root> --migrate-legacy
```

Preserve legacy fields/timestamps and original bytes in `.records/.rsrch.json.bak`; use only root `RSRCH.yaml` afterward. Do not silently migrate, overwrite a conflicting YAML/backup, or retain two active config sources. `--check` reports migration needed without writing; matching interrupted migrations can resume. Update installed sibling tools together before migrating a project, since old tools still expect the JSON path.

When the user enables another available research skill, append it explicitly:

```sh
python <skill-base>/scripts/init_research.py --project <project-root> --enable rsrch-<name>
```

Only enable relevant skills whose use the user has authorized. Do not enumerate and activate every installed skill, install missing dependencies, create experiments, or convert old records automatically. Do not add `rsrch-init` to its own enabled list.

For an approved Git workflow, enable `rsrch-tree` and save confirmed settings:

```sh
python <skill-base>/scripts/init_research.py --project <project-root> \
  --enable rsrch-tree --primary-branch <actual-primary> --max-worktrees 2 --auto-cleanup
```

Require a Git checkout and an existing local primary branch. Store optional `research_tree` settings in `RSRCH.yaml`: `primary_branch`, fixed `worktree_dir: ".wt"`, `max_worktrees`, and `auto_cleanup`. Preserve existing/custom fields. Use `--no-auto-cleanup` only when the user chooses it. Do not create branches/worktrees during initialization or change primary-branch files other than the approved research setup.

Before remote compute, read [remote execution and sync](references/remote-execution.md). This skill configures the protocol; it does not implement a remote launcher, token meter, scheduler, or OS sandbox, and initialization never connects to hosts, uploads data, installs environments, or runs experiments.

## 3. Try to activate enabled skills

- After initialization, and when restoring a recognized research project, read the enabled names and try loading each available skill through the current harness's normal skill-loading mechanism.
- Start with `rsrch-record`: apply it across research directions, literature review, independent research findings, reasoning, experiment design, and result analysis, not only experimental execution.
- Apply its recording threshold: independent investigation/theoretical reasoning belongs in `finding`; experiment exploration, diagnosis and reanalysis belong in the existing `exprep` (Scientist internal work in `aisci`). Skip routine fixes without scientific consequences; restoring a research workflow does not require a new record.
- When explicitly enabled, try `rsrch-tree` for Git isolation and bounded `explr` researchers. Its researchers still require a direction-specific approved contract; initialization is not authorization to launch compute, spawn agents, or change primary-branch history.
- When explicitly enabled, try `rsrch-aisci` for local Scientist task management and its dedicated resources. Restore context only, never auto-start/resume. It publishes one exhaustive main-ID `aisci` report per Scientist only after completed exploration, rewriting the same report after later completed rounds. Do not enable it by default or when merely discussing/authoring the skill.
- Do not confuse saving an enabled name with successfully loading a skill. If a skill is unavailable, report that limitation and retain existing records; ask before installation.
- Keep newly configured future research skills opt-in. Respect higher-priority instructions, explicit recording pauses, mode restrictions, and the scope of the user's task.
- Do not recursively invoke initialization after the context is already established.

## 4. Verify and report

Run `--check` and verify `RSRCH.yaml`, archive directory, and managed instructions agree. Check configured sections and any unrecognized top-level metadata; a misspelled resource group must not be treated as an effective limit. Initialization writes configuration and instructions as separate atomic file updates; if interrupted, rerun to reconcile them before claiming completion.

Report the project root, initialized paths, configured versus pending resource groups, skills actually loaded, and unavailable skills. Explain that later-session activation depends on the harness discovering the skill or reading `AGENTS.md`; a saved config alone cannot install hooks, guarantee automatic loading, enforce resource quotas, or keep a background agent running. Do not modify harness-specific settings without a separate request.
