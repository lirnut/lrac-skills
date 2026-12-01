---
name: rsrch-init
description: Recognize and initialize scientific research projects and restore their research workflow in later sessions. Try to use when a project is explicitly declared or confidently identified as research, not only when experiments run; persist project identity and enabled research skills, starting with rsrch-record for directions, investigations, findings, plans, and reports. Use for “这是科研项目”“初始化科研项目”“启用科研技能”“科研项目规范” and restoring an existing research-project marker.
---

# Initialize a Research Project

Establish research context and try to activate its available research skills. Keep initialization separate from doing experiments or manufacturing reports.

## 1. Recognize the project

- Read the user's task, project instructions, and available project evidence. Accept an explicit research declaration or a clear scientific question and research workflow, such as theory development, literature investigation, or hypothesis-driven empirical evaluation.
- Do not infer research solely from an ordinary test suite, a paper citation, a directory name, or the fact that this skill is being authored. Ask when classification or the intended project root is genuinely uncertain.
- Inspect `<project-root>/.records/.rsrch.json` and `AGENTS.md` if present. Respect a user's refusal, paused recording, conflicting project instructions, and nested project boundaries.
- Try to initialize an established research project when writes are permitted; do not require the user to ask again specifically for experiment logging. In Plan/read-only mode, propose the setup without writing.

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

## 3. Try to activate enabled skills

- After initialization, and when restoring a recognized research project, read the enabled names and try loading each available skill through the current harness's normal skill-loading mechanism.
- Start with `rsrch-record`: apply it across research directions, literature review, findings, reasoning, implementation discoveries, experiment design, and result analysis, not only experimental execution.
- Do not confuse saving an enabled name with successfully loading a skill. If a skill is unavailable, report that limitation and retain existing records; ask before installation.
- Keep newly configured future research skills opt-in. Respect higher-priority instructions, explicit recording pauses, mode restrictions, and the scope of the user's task.
- Do not recursively invoke initialization after the context is already established.

## 4. Verify and report

Run `--check` and verify the marker, archive directory, and managed instructions agree. Initialization writes the marker and instructions as separate atomic file updates; if interrupted, rerun to reconcile them before claiming completion.

Report the project root, initialized paths, skills actually loaded, and unavailable skills. Explain that later-session activation depends on the harness discovering the skill or reading `AGENTS.md`; a marker alone cannot install hooks, guarantee automatic loading, or keep a background agent running. Do not modify harness-specific settings without a separate request.
