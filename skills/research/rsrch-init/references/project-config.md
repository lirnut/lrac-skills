# Root RSRCH.yaml

## Contents

- [Single configuration and editing](#single-configuration-and-editing)
- [Resource dimensions](#resource-dimensions)
- [Experimental LLM budgets](#experimental-llm-budgets)
- [Local Scientist ownership](#local-scientist-ownership)
- [Validation and enforcement](#validation-and-enforcement)
- [Legacy migration](#legacy-migration)

## Single configuration and editing

Use `<primary-project>/RSRCH.yaml`, including from linked worktrees. Keep scientific
records and runtime tree state in `.records/`; these are evidence/state, not a
second configuration. Do not initialize the skills-development repository itself.

Initialize from `assets/RSRCH.yaml`. Persist confirmed identity/skills and optional
Git-tree settings. Ask which resource groups to enable; preserve the complete
Chinese-commented examples for everything else. Missing/commented fields mean
**unconfigured**, not zero, unlimited, or authorization. A configured field affects
later work; it does not launch anything.

The required fields are `schema_version: 1`, `project_type: research`, a nonempty
`created_at` string, and `enabled_skills`. An empty skill list is an intentional
pause, not permission to restore defaults. Use optional `project` for human-facing
name/description and `extensions` for custom metadata. Preserve legacy custom
root fields; `--check` reports unknown root names as `unrecognized_fields`, not as
working resource controls. Reject unknown fields inside the defined compute groups.

Edit only requested settings, preserving comments, quoting, line endings, unrelated
values, and file permissions. Do not rewrite an existing file with `yaml.dump`.
The initializer preserves text outside its targeted skill/tree changes. Keep device
IDs quoted, use `true`/`false` for booleans, and comment out the parent and children
of an unused group. An active `gpu:` with no children is null and is rejected.

An empty project can start with only the required fields. A CPU experiment can add:

```yaml
execution:
  default_target: local
  max_concurrent_jobs: 1
local:
  max_cpu_threads_total: 4
  max_ram_gib_total: 8
```

Do not require GPU or LLM fields for this case. Likewise, an API-only experiment
can enable only `llm`; a local model experiment may combine `local.gpu` and `llm`.
These are composable dimensions, not mutually exclusive experiment types.

## Resource dimensions

| Group/field | Meaning |
|---|---|
| `execution.default_target` | `local` or `remote`; that target must have active settings |
| `execution.max_concurrent_jobs` | All registered ordinary project jobs combined, across agents, worktrees and targets; Scientist resources are separate |
| `execution.max_job_minutes` | Per-run wall time, not a project-total CPU/GPU-hour allowance |
| `execution.allow_paid_compute` | Permission boundary for paid compute, not cloud provisioning or automatic paid fallback |
| `{local,remote}.max_cpu_threads_total` | Aggregate schedulable logical CPUs for this project's active experiment tasks |
| `{local,remote}.max_ram_gib_total` | Aggregate system RAM in GiB, not GPU VRAM; may be fractional |
| `{local,remote}.max_concurrent_jobs` | Target-specific aggregate job ceiling |
| `{local,remote}.gpu.max_devices_total` | Aggregate GPU count; `0` explicitly forbids GPU use |
| `{local,remote}.gpu.allowed_devices` | Distinct quoted IDs/UUIDs of the approved device allocation, no more than the count if set |
| `remote.ssh_alias` | Existing SSH config alias, not a shell command, password, or key |
| `remote.project_root` | Approved absolute non-root POSIX directory for this project's remote runs |
| `remote.launcher` | `tmux` for a normal server or `slurm` for an existing cluster |
| `remote.slurm` | Approved partition/account and optional QoS/constraint; only for `launcher: slurm` |

Slurm assigns GPU identities; omit `remote.gpu.allowed_devices`. Never equate
`research_tree.max_worktrees` with compute concurrency. Available hardware is not
automatically approved hardware, and an idle GPU is not an exclusive reservation.

Direction/researcher/run budgets may only narrow project ceilings. All researchers
share those ceilings; do not grant each researcher the full project allocation.
Lowering limits while jobs run blocks new over-limit work, not termination evidence,
reports, or result collection. Do not kill existing jobs implicitly.

These ordinary ceilings do not configure Scientist work; use its separate section below.

## Experimental LLM budgets

`llm` describes model calls made by the **experiment**, not the agent's own chat
model, subscription, context window, or harness settings.

- `provider`, `model`: intended service/model; confirm actual availability. Never
  silently change model or fall back to paid credentials.
- `api_key_env`: environment variable **name** only. Do not put API keys in YAML,
  records, snapshots, Git, or remote payloads.
- `per_request.max_input_tokens` / `max_output_tokens`: per-call bounds; map to the
  provider's actual parameter semantics rather than assuming one universal flag.
- `per_run.max_total_tokens` / `max_requests`: one experiment run's cumulative
  calls, including actual retry consumption.
- `project_budget.max_total_tokens` / `max_requests`: cumulative across the project;
  a new branch, run, or agent session does not reset them.
- `rate_limits`: concurrent requests, requests/minute and tokens/minute; these are
  throughput controls, not cumulative budgets.
- `retries.max_attempts_per_request`: includes the first attempt. Failed calls may
  consume tokens or money and cannot be treated as free.

Zero token/request budgets prohibit that consumption. Positive concurrency/rate
values are required; unset values remain pending. Use provider-reported usage when
available and label preflight estimates. Record cached and reasoning-token semantics
without double-counting provider subtotals. Do not assert precise usage when it is
unavailable, and do not claim a hard project budget without a persistent shared meter.
Preflight the maximum planned request/output/retry envelope, not only the last
reported usage.

## Validation and enforcement

The bundled reader requires Python 3.9+ and PyYAML. It accepts one plain-data YAML
mapping up to 1 MiB, rejects duplicate/non-string keys, anchors, aliases, merges,
custom tags, non-finite numbers, malformed types, invalid ranges, unsafe configured
paths, and unknown nested compute fields. It does not evaluate environment
substitutions or execute anything from configuration. Missing PyYAML is an explicit
error, never permission to ignore budgets; independent record operations remain
standard-library-only.

Validate with:

```sh
python <init-skill>/scripts/init_research.py --project <root> --check
```

This is offline and read-only. `resources_configured` reports active local/remote/LLM
settings, not runtime verification or approval of unspecified dimensions. `initialized`
describes valid project setup, not completeness of every possible resource group.

`rsrch-tree run-start` snapshots active compute settings plus the configuration byte
hash, accepts `--target local/remote`, and checks configured job-count ceilings under
the central record lock. Registered `running` entries reserve job slots, including
jobs whose external status is uncertain. It does **not** allocate CPU/GPU/RAM, run
SSH commands, meter tokens, or kill tasks at the configured deadline.

Use the existing runtime, Slurm, containers/cgroups, or an instrumented model client
for actual enforcement. Thread environment variables and `CUDA_VISIBLE_DEVICES`
are not hard isolation. Project-local bookkeeping cannot prevent other projects
or unrelated users from using the same hardware.

## Local Scientist ownership

Recognize optional root `ai_scientist` as a dedicated, local-only configuration.
Only `rsrch-aisci` asks for or edits its binding/resources; other skills preserve
and structurally validate it without managing those settings. Keep it commented
by default. Ordinary `execution/local/remote/llm/sync` settings are not inherited
or duplicated. Do not use `extensions` as a parallel source of Scientist settings.

The binding fields are absolute local `repo`, repository-relative `task_root`, and
`scientists: {<stable-id>: {task_dir: <repository-relative-path>}}`. The Scientist
skill checks real path containment/ownership and whether the backend is usable;
the shared validator checks only structure and safe lexical paths.

`resources` accepts `execution`, `local`, `llm` with the corresponding ordinary
field schemas but Scientist-only scope; execution may select only local. It also
accepts positive integer `max_workers`, `max_idea_cycles`, `max_evals_per_attempt`,
nonnegative numeric `max_total_cost_usd`, and `agent` with nonempty `name`, `model`,
`billing` strings and boolean `allow_paid_fallback`. Unknown nested fields,
including remote/sync settings, are errors. Partial configuration is allowed for
preparation; missing permissions must be resolved before launch.

All project Scientists share these totals; task allocations only narrow them.
Dollar and experimental LLM project budgets are cumulative across instances,
rounds and restarts; unknown/in-flight costs remain reserved. Agent billing and
experimental calls are distinct; the dollar ceiling covers paid usage of both.
Zero dollars forbids new paid consumption, not a claim that subscription usage is
unlimited. Cycle/evaluation ceilings retain consumption on a resumed exploration.

The initializer does not launch, meter, configure or enforce Scientist resources,
and `resources_configured`/ordinary `configured_sections` retain their ordinary
scope. `--check` recognizes and validates `ai_scientist` without claiming readiness.
Use the Scientist skill's bundled local workflow for backend mapping, enforcement
and complete report publication; this extension adds no runner or scheduler.

## Legacy migration

Never create a new legacy `.records/.rsrch.json`. For an existing project:

1. Read the JSON and explain the move and backup; obtain explicit approval.
2. Update installed research tools together; older versions require the old path.
3. Run `init_research.py --project <root> --migrate-legacy` separately from setting
   changes or `--check`.
4. Preserve semantic values, creation time, paused skills and custom fields in root
   YAML. Preserve original JSON bytes/mode at `.records/.rsrch.json.bak`.
5. Verify with `--check`; only the YAML is active afterward.

Normal initialization refuses a legacy marker instead of migrating silently.
Checking a legacy-only project reports `migration_required` without modifying it.
If interrupted with matching YAML/JSON (and optionally a matching backup), rerun
the explicit migration. Divergent configurations or a different backup are errors;
do not overwrite, merge, or delete them to make setup pass.
