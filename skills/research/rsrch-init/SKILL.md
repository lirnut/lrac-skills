---
name: rsrch-init
description: Confirm and initialize scientific research projects and restore their research workflow in later sessions. Try to use when a project is explicitly declared or confidently identified as research, not only when experiments run; persist enabled research skills, shared worktree records, and optional Git research-tree settings. Use for “这是科研项目”“初始化科研项目”“启用科研技能”“科研项目规范” and restoring an existing research-project marker.
---

# Initialize a Research Project

Establish research context and try to activate its available research skills. Keep initialization separate from doing experiments or manufacturing reports.

## 1. Recognize the project

- Read the user's task, project instructions, and available project evidence. Accept an explicit research declaration or a clear scientific question and research workflow, such as theory development, literature investigation, or hypothesis-driven empirical evaluation.
- Do not infer research solely from an ordinary test suite, a paper citation, a directory name, or the fact that this skill is being authored. Ask when classification or the intended project root is genuinely uncertain.
- Inspect `<project-root>/.records/.rsrch.json` and `AGENTS.md` if present. Respect a user's refusal, paused recording, conflicting project instructions, and nested project boundaries.
- In a linked Git worktree, resolve the primary checkout before reading/writing research context; the script does this automatically. Refuse unsynchronized worktree-local records instead of copying over them. Keep explicitly nested non-worktree projects and submodules independent.
- Try to initialize an established research project when writes are permitted; do not require a separate request for experiment logging. Before first setup, use the harness's question tool when available, or ordinary conversation, to confirm unanswered choices: project identity/root, enabled skills, and shared records. Existing explicit answers count as confirmation. In Plan/read-only mode, propose without writing.
- Ask about Git-tree settings only if multi-direction/experiment isolation or autonomous exploration is wanted: actual human-controlled primary branch, root `.wt/`, live-worktree limit, and safe completion cleanup. Offer defaults in one concise round; do not enable `rsrch-tree` or autonomous work merely because the project is research.
- Reuse persisted choices on later sessions; ask only about missing/conflicting values or requested changes. Keep the Python CLI noninteractive so `--check` and scripted use never block on questions.

## 2. Persist the research workflow

Resolve the standalone script from this skill's base directory. Require Python 3.9+ and Unix `flock` support.

```sh
python <skill-base>/scripts/init_research.py --project <project-root> --check
python <skill-base>/scripts/init_research.py --project <project-root>
```

Create or reconcile:

- `.records/.rsrch.json`: a versioned `project_type: research` marker and an `enabled_skills` list, initially `["rsrch-record"]`.
- `.records/archived/`: the archive location, without allocating any record IDs.
- A bounded `rsrch-init` block in the root `AGENTS.md`: declare research context and instruct future agents to try loading the configured research skills.

Preserve all instructions outside the managed block. Refuse symlinks, malformed/multiple managed blocks, or incompatible markers rather than replacing user content. Re-running initialization must preserve timestamps, configured skills, and unrelated marker fields; do not churn unchanged files.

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

Require a Git checkout and an existing local primary branch. Store optional `research_tree` settings in the marker: `primary_branch`, fixed `worktree_dir: ".wt"`, `max_worktrees`, and `auto_cleanup`. Preserve existing/custom marker fields. Use `--no-auto-cleanup` only when the user chooses it. Do not create branches/worktrees during initialization or change primary-branch files other than the approved research setup.

## 3. Try to activate enabled skills

- After initialization, and when restoring a recognized research project, read the enabled names and try loading each available skill through the current harness's normal skill-loading mechanism.
- Start with `rsrch-record`: apply it across research directions, literature review, findings, reasoning, implementation discoveries, experiment design, and result analysis, not only experimental execution.
- When explicitly enabled, try `rsrch-tree` for Git isolation and bounded `explr` researchers. Its researchers still require a direction-specific approved contract; initialization is not authorization to launch compute, spawn agents, or change primary-branch history.
- Do not confuse saving an enabled name with successfully loading a skill. If a skill is unavailable, report that limitation and retain existing records; ask before installation.
- Keep newly configured future research skills opt-in. Respect higher-priority instructions, explicit recording pauses, mode restrictions, and the scope of the user's task.
- Do not recursively invoke initialization after the context is already established.

## 4. Verify and report

Run `--check` and verify the marker, archive directory, and managed instructions agree. Initialization writes the marker and instructions as separate atomic file updates; if interrupted, rerun to reconcile them before claiming completion.

Report the project root, initialized paths, skills actually loaded, and unavailable skills. Explain that later-session activation depends on the harness discovering the skill or reading `AGENTS.md`; a marker alone cannot install hooks, guarantee automatic loading, or keep a background agent running. Do not modify harness-specific settings without a separate request.
