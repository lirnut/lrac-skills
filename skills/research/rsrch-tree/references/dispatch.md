# Lightweight dispatch and researcher contracts

## Researcher contract

Approve a contract under one existing `direct` before starting a researcher. Keep its JSON in an authorized location; `create explr --brief` copies the contents into the central tree metadata. Example values are not authorization:

```json
{
  "goal": "在方向 001 内检验一个明确假设",
  "allowed_paths": ["src", "configs", "tests"],
  "evaluation": "沿用方向中已批准的数据划分、命令和指标",
  "resource_budget": "遵守主项目根目录 RSRCH.yaml；本任务仅使用已获准的本地资源，不安装依赖、不启动付费计算",
  "max_experiments": 3,
  "max_runs_per_experiment": 2,
  "max_minutes": 60,
  "stop_when": "预算耗尽、达到预设证据标准，或需要改变方向/评价协议时停止"
}
```

Keep goals and allowed paths specific. Do not include secrets, provider tokens, or private raw data. The deadline starts at researcher creation and does not reset on a resumed session. Experiment allocation and registered run starts reject exhausted budgets; reports and truthful termination updates remain writable.

`allowed_paths`, resource budgets, evaluation rules and stop conditions are agent instructions, not a sandbox or machine-validated scientific protocol. The tools do not stop an already-running task at its deadline or measure token/compute expenditure. Use runtime permission/spending controls when hard limits are required.

Root `RSRCH.yaml` is the single configuration. CPU/RAM/GPU totals and project LLM
budgets are shared across workers, not cloned per researcher. A contract may narrow
but never widen them. Unused/commented fields are unconfigured, not unlimited.
Keep project configuration outside researcher `allowed_paths`; root metadata and
approved resource changes remain coordinator/user-controlled. `run-start` checks
configured registered-job concurrency and freezes active compute settings/hash,
but does not meter hardware/token use. Resolve needed permissions before launch;
do not invent a resource request merely to populate a record.

An `explr` researcher is autonomous within this contract: it does not ask for each ordinary hypothesis, implementation, run, or analysis. It still asks before expanding the goal, changing evaluation, using new resources, touching other researchers' code, or integrating into `direct`/the primary branch. Negative and inconclusive experiments count against the allocated plan budget.

## Task packet

Use one coordinator and no recursive researchers. Dispatch only when independent work justifies a fresh context; otherwise continue serially on the researcher's branch. The live-worktree limit bounds managed checkouts, not all possible external agent processes; the coordinator must also limit worker count.

Pass:

1. One goal and the approved contract.
2. The assigned branch, exact workspace, primary project root and base commit.
3. Relevant direction/plan/report paths and available `rsrch-record`/`rsrch-tree` skill names.
4. The primary `RSRCH.yaml` path and relevant active settings, permitted compute, file scope, evaluation, resource/attempt/deadline bounds, and stopping conditions.
5. A prohibition on nested delegation, editing other worktrees, and automatic `direct`/primary integration.
6. A compact return contract: status, commits/snapshots, central record paths, actual tests/results and unresolved concerns.

Use the harness's existing permitted dispatch interface. Never assume it changes a worker's directory: verify the actual checkout before editing. If isolated agents or callbacks are unavailable, use the same packet for serial execution/manual handoff and report that limitation.

Record assignments before dispatch and reconcile existing run IDs/records on resume, so a lost conversation context does not redispatch completed work. Resume the same worker for a narrow correction where supported; do not repeatedly reload the full conversation into fresh agents.

Wait for completion events rather than a model-driven polling loop. Do not repeatedly summarize unchanged status, keep idle agents alive, or add automatic continuation hooks. Use an existing runtime's durable completion mechanism only when authorized; this skill installs none.

## Evidence-informed scope

The design selectively paraphrases mechanisms inspected during planning:

| Reference | Useful mechanism | Deliberately not adopted |
|---|---|---|
| OpenResearch's installed `orx skill orx-experiment-tree` and `orx-git` guides | Hypothesis/parent/source/result traceability; descend from a frozen result | Project database, compute transport, swarm roster |
| [Superpowers task execution](https://github.com/obra/superpowers/blob/main/skills/subagent-driven-development/SKILL.md) | Focused task context and durable recovery information | Mandatory fresh implementer/reviewer seats for every small task |
| [Superpowers parallel agents](https://github.com/obra/superpowers/blob/main/skills/dispatching-parallel-agents/SKILL.md) | Parallelize only independent scopes | Parallel work on shared state |
| [Oh-My-OpenAgent features](https://github.com/code-yeongyu/oh-my-openagent/blob/dev/docs/reference/features.md) | On-demand specialization and completion notification | Full hook/manager stack, multi-role fanout, continuation machinery |

These are mutable documentation references, not pinned code dependencies. No external code is installed or copied. The local Git/record tests do not validate those frameworks or prove this protocol reduces tokens; measure real tasks before making cost or effectiveness claims.
