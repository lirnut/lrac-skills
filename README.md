# lrac-skills

本项目维护个人化的skills，目的是让agent能够固定真实科研中的经验

## Fast Start
使用如下命令来进行部署:
```
npx skills add lirnut/lrac-skills
```

使用如下明来进行更新i:
```
npx skills update
```

## 目录结构

```text
lrac-skills/
├── README.md
├── .gitignore
└── skills/
    ├── research/                  # 科研技能分组，不包含 SKILL.md
    │   ├── _shared/               # 独立安装所需工具的维护源
    │   ├── rsrch-init/            # 科研项目识别、初始化与技能启用
    │   ├── rsrch-record/          # 全科研流程的 MyST 记录
     │   ├── rsrch-tree/            # Git 实验树、受控自主探索与工作区回收
     │   └── rsrch-aisci/           # 本地 Scientist 委托、专属资源与完整探索报告
    ├── slides/                    # 分组目录，不包含 SKILL.md
    │   ├── _shared/               # 通用规范、模板和工具的维护源
    │   ├── scripts/               # 资源同步与分发检查
    │   ├── slide-share/           # 单篇或多篇论文分享
    │   ├── slide-survey/          # 主题调研与路线比较
    │   └── slide-tech/            # 技术设计、实现与验证
    └── skill-update/              # 分组目录，不包含 SKILL.md
        ├── skill-update/          # 手动迭代和待审分支管理
        ├── skill-expcap/          # 跨项目经验采集
        ├── skill-webcap/          # 外部 skill 调研与候选采集
        └── logs/                 # 本地经验、网络候选和审核决定，不进入 Git
```

## Skills

### Research

科研技能适用于研究方向、文献调研、理论思考、实现发现和实验验证等整个科研过程，
不以“正在运行实验”作为启用条件。项目被明确认定为科研项目后，尝试使用这些技能：

| Skill | 用途 |
|---|---|
| `rsrch-init` | 用根目录 `RSRCH.yaml` 统一项目身份、技能、资源和远程同步配置 |
| `rsrch-record` | 在项目 `.records/` 内维护方向、发现、实验方案与结果报告 |
| `rsrch-tree` | 用 Git 管理 `direct` / `exp` / `explr`、根目录 `.wt/` 与安全回收 |
| `rsrch-aisci` | 操作本地 AI Scientist，独占管理其资源，完成探索后维护唯一详尽 `aisci` 报告 |

- “用 rsrch-init 将这个项目初始化为科研项目，并启用科研记录。”
- “这个科研项目接下来先做文献调研，用 rsrch-record 记录发现。”
- “更新研究方向，为下一版实验方案分配子编号，把结果更新到对应报告。”

`rsrch-init` 创建根目录 **`RSRCH.yaml`**（默认启用 `rsrch-record`）和
`.records/archived/`，并只追加或更新根目录 `AGENTS.md` 中的受管理区块，保留其他项目指令。
后续 Agent 应读取项目上下文并尝试加载相应技能；是否跨会话自动激活取决于执行器是否发现技能或
读取项目指令，保存标记本身不代表技能已成功加载，不会自动安装缺失技能。
默认只启用 `rsrch-record`，未来科研技能可经用户授权后通过初始化工具的 `--enable` 显式加入。
首次初始化会尝试询问尚未明确的配置；已有回答和保存设置不重复询问。

#### 根目录统一配置：RSRCH.yaml

项目身份、启用技能、实验树、资源和远程同步规则都放在这一份 YAML，不再拆出资源配置文件。
[完整模板](skills/research/rsrch-init/assets/RSRCH.yaml) 内置中文说明和可选配置，
确认要用的项才取消注释并填值，其余注释保留；已有文件的注释和排版不整体重写。

| 配置组 | 内容 |
|---|---|
| 基础字段、`project` | 版本、创建时间、科研身份、技能列表、项目信息 |
| `research_tree` | 人工控制的主分支、`.wt/`、工作区数量和安全回收 |
| `execution` | 默认执行位置、全项目任务并发、单次时限和付费边界 |
| `local` / `remote` | 本项目活动任务合计 CPU、RAM、GPU 额度；远程 SSH／Slurm 信息 |
| `llm` | 实验模型调用的单请求、单次实验和项目累计 token／请求预算、速率、并发与重试 |
| `sync` | 固定 Git 快照、数据上传白名单、结果回收与 checkpoint 策略 |
| `ai_scientist` | 本地 Scientist 绑定与专属资源，仅由 `rsrch-aisci` 填写／调整 |

CPU、GPU 和模型调用维度可以组合，不强制按实验类型选整套配置。
**注释／缺失表示尚未配置，不是无限额度**；GPU 数量 `0` 表示禁止使用 GPU。
普通实验的所有 Agent、工作区共享普通项目额度，任务合同只能进一步收紧。Scientist 改用
`ai_scientist.resources` 的独立共享额度，不继承或重复配置普通实验资源；其他技能只保留／校验，
不管理 Scientist 设置。LLM 设置面向实验代码调用，
不改变 Agent 自身的对话模型或 token 上限。密钥不写入配置，仅可保存环境变量名。

远程默认本地编辑与记录、远程只运行：通过 SSH 部署固定提交快照，用 rsync 等工具定向传输
获准的数据和日志／指标／图表，不双向镜像整个项目，不复制 `.records/`，不默认下载大型
checkpoint 或使用 `--delete`。配置及协议不等于已经安装远程运行器、token 计量器或硬资源隔离。
详细规则见[配置说明](skills/research/rsrch-init/references/project-config.md)和
[远程执行协议](skills/research/rsrch-init/references/remote-execution.md)。

旧项目先更新已安装的科研工具，审阅后**显式迁移**：

```sh
python <rsrch-init>/scripts/init_research.py --project <项目根目录> --check
python <rsrch-init>/scripts/init_research.py --project <项目根目录> --migrate-legacy
```

迁移保留设置、创建时间、自定义字段和暂停状态，将旧 JSON 原样备份为
`.records/.rsrch.json.bak`，之后只读 `RSRCH.yaml`。普通初始化不会静默迁移，
冲突配置和不同内容的备份不会被覆盖；新旧工具应一起更新，旧工具不识别新路径。

记录采用 MyST Markdown：

| 类型 | 文件名 | 更新方式 |
|---|---|---|
| `direct` | `主编号-direct-标题.md` | 科研路线，优先修改原文 |
| `finding` | `主编号-finding-标题.md` | 独立文献／来源调研、概念分析与理论推导 |
| `exp` | `主编号-子编号-exp-标题.md` | 实验方案，实质性迭代优先新增子编号 |
| `exprep` | `主编号-子编号-exprep-标题.md` | 对应方案的结果、探索、误差／机制诊断及事后复析，更新原报告 |
| `aisci` | `主编号-aisci-标题.md` | 首次完整探索后创建；同一 Scientist 后续覆盖重写同一详尽报告 |

`direct`、`finding` 与 `aisci` 共用不重复的主编号；每个方向独立递增子编号，`exp` 与其 `exprep`
使用相同的主编号、子编号一一对应。分配编号时计入归档，取历史最大编号加一，不复用空号。
方向废弃后，将该方向及其全部方案、报告整体移入 `.records/archived/`，不删除、不去编号。
记录留在实际科研项目，不写入技能安装副本；没有实质科研进展时不机械生成记录。

默认先找对应报告：已有实验的逐例审阅、漏报分类、指标复算、版本比较和后续机制分析，
即使没有新增模型调用，也更新原 `exprep`，不另占 `finding` 主编号。只有回答独立调研／
推导问题、超出解释这些运行本身的研究内容才新建 `finding`；具体统计引用报告，不重复写。
端口占用、路径／导入笔误、普通启动排障等无科研影响的小修复不记录；
若影响结果有效性、复现或费用，只把必要影响和处理写入相关报告。
整理历史误分类时，先将实质内容并入报告，再将旧 finding 缩为保留编号和标签的迁移指引，
不删除／复用编号，也不把整理误当作方向废弃。

linked worktree 中的科研记录统一直接写入主工作目录 `.records/`，配置读取主项目 `RSRCH.yaml`，共享编号锁；
`read` / `update --expected-sha256` 支持读取后校验更新，避免并发覆盖。
继承的已提交记录／配置副本不修改；检测到工作区中有未同步记录或配置时停止并要求显式核对。
集中记录可能使主工作目录出现待提交改动，但不会替人提交或合并主分支。

### Git 实验树与自主探索

- 用 `direct/<主编号>-<主题>` 管理思路；需要隔离时创建 `exp/<主编号>/<子编号>-<主题>`。
  串行实验可在同一分支连续提交，不要求每个实验新建工作区。
- 每个自主 researcher 使用独立的 `explr/<主编号>/<researcher>` 分支，从指定 `direct`
  的明确提交出发。先批准目标、允许代码范围、评价协议、资源、实验/重试数量与时限；
  边界内自主推进，不逐个实验请求批准，不递归派生 researcher。
- 工作区统一放在主项目 `./.wt/`，限制同时存在的数量；首次创建时使用 Git 本地忽略规则，
  不修改或提交主工作区 `.gitignore`。
- 自主探索仍生成普通 `exp` / `exprep`，增加 `explr` 标签和来源信息；人工采纳后保留标签。
- 实验完成后保留 Git 源码快照、关闭节点并尝试安全回收工作区；脏文件、忽略文件、活动运行、
  未确认停止的外部任务或工作区锁都会阻止回收。完成节点默认收起，不销毁证据。
- 未合并分支保留供人评审；只有能够证明已并入人工控制的主分支时才安全清理分支。
  不自动合并进 `direct` 或主分支，也不把实验完成误作方向废弃。

经确认后显式启用（将 `main` 替换为实际主分支）：

```sh
python <rsrch-init>/scripts/init_research.py --project <项目根目录> \
  --enable rsrch-tree --primary-branch main --max-worktrees 2 --auto-cleanup
```

`rsrch-tree` 使用 Git、标准库及 PyYAML 读取配置和维护轻量分发协议，不启动常驻服务、不依赖 OpenResearch、
OMO 或特定 harness。实际 Agent 启动、进程终止及硬性资源/权限控制使用现有执行器。
工具对新方案与登记运行检查预算，并在登记运行时检查已配置的项目／目标任务并发上限，
保存当时有效的资源配置和哈希；不强制分配 CPU／GPU／RAM、不计量 token，
不保证自动终止到时任务，也未实测 token 节省。

### 本地 AI Scientist

`rsrch-aisci` 默认不启用；在实际科研项目中明确调用后，通过 `rsrch-init --enable rsrch-aisci`
持久启用。讨论／编写技能不触发启用；恢复技能不自动启动、续跑或追加预算。不支持远程 Scientist，
不要求 `rsrch-tree`，不安装后台服务，也不为内部每个试验生成项目 `exp/exprep`。

- “用 rsrch-aisci 接管本地已有 Scientist 任务，先不要启动。”
- “Scientist 只研究这条路线，另一部分我自己推进；配置它的资源。”
- “同步最新发现给 Scientist，不改正在运行的冻结输入。”
- “核对这轮探索已完整结束，整理一份极其详尽的 aisci 报告。”

唯一配置是 `RSRCH.yaml` 中的 `ai_scientist`：本地仓库、任务绑定和 `resources`。
只有此技能管理该区，初始化及其他技能不能替它选择资源。
所有 Scientist 共享专属 CPU/RAM/GPU、worker／实验并发、时限、尝试次数和累计费用／
实验模型预算；研究 Agent 的模型与计费另行明确，重启不重置累计账目。
配置校验不等于后端有硬限制；无法落实必要预算、隔离或状态核对时只准备任务，不自动启动。

使用稳定 `scientist_id` 区分 Scientist 身份与具体 run。第一次完整探索结束并核对终态后，
才通过记录工具分配 `aisci` 主编号；负结果或预算耗尽也可以完成探索，未决中断不可以。
创建需 `--scientist-id <身份> --exploration-complete`；更新需 `--exploration-complete` 和读取哈希。
完成标志是协调 Agent 基于证据的声明，不是工具核实运行成功。
同一 Scientist 在活动／归档记录中只能有一份报告；后续完成轮次重写该文件，不重新编号。
报告详细展开假设、路线、实现、评价、结果、失败、资源、跨轮次修正与复现，
保留重要旧证据但不堆叠简短进度日志；不自动合并 Scientist 代码。
`aisci` 可关联多个方向，不随某方向的整族归档自动移动，也不能作为普通实验的父方向。

可分别安装，但初始化后的记录流程需要 `rsrch-record` 在当前执行器中可用：

```sh
npx skills add lirnut/lrac-skills --skill rsrch-init rsrch-record
# 需要 Git 实验树时额外选择 rsrch-tree
```

工具需要 Python 3.9+ 和 Unix 文件锁（Linux/macOS），多工作区与实验树功能另需 Git，
初始化和实验树读取 `RSRCH.yaml` 另需当前 Python 环境中的 PyYAML；缺失时明确报错，
不自动安装或忽略限制。独立科研记录操作仍只用标准库，不要求安装 MyST 发布工具。
以下测试使用隔离项目和独立安装副本，不会将本仓库初始化为科研项目：

```sh
python skills/research/rsrch-init/scripts/test_init_research.py
python skills/research/rsrch-record/scripts/test_records.py
python skills/research/rsrch-tree/scripts/test_tree.py
python skills/research/test_distribution.py
```

科研工具需要的共享模块以 `skills/research/_shared/research_context.py` 为维护源，
各技能随包携带独立副本；修改后运行 `python skills/research/sync_context.py --write`，
再以 `--check` 检查。同步拒绝覆盖手改副本；无需同时安装兄弟技能的源码文件。

### Slides

三种 Skill 使用相同的 Typst/Touying 模板、字体、引用、逐页讲稿和质量检查，
但按汇报目的采用不同的故事线和页面布局，不按论文数量判断类型：

| Skill | 用途 | 典型组织方式 |
|---|---|---|
| `slide-share` | 组会单篇或多篇论文分享 | 问题、方法、实验、结果、解释与局限 |
| `slide-survey` | 调研报告、领域概览、技术路线比较 | 范围、分类框架、代表路线、比较与综合判断 |
| `slide-tech` | 技术报告、架构讲解、算法实现 | 问题与约束、设计、实现、验证与权衡 |

默认英文观众页、中文逐页讲稿；用户要求可以覆盖。技术报告不强制要求论文，
必须区分设计设想、实际实现、测试通过和性能测量。

- “用 slide-share 准备这两篇论文的组会分享。”
- “用 slide-survey 做一份这个领域的调研汇报。”
- “用 slide-tech 解释这个系统的架构、关键实现和验证结果。”

各 Skill 的 `common/` 是随安装分发的完整资源副本，可以单独安装，不依赖其他 Skill。
修改共享规范、模板或工具时，只编辑 `skills/slides/_shared/`，然后运行：

```sh
python skills/slides/scripts/sync_common.py --write
python skills/slides/scripts/sync_common.py --check
python skills/slides/scripts/test_distribution.py
```

同步工具只更新清单管理的生成文件，发现用户改动、未知文件或软链接时拒绝覆盖。
构建回归测试使用 `common/references/typst-workflow.md` 中的依赖，运行对应
`common/scripts/self_test.py`，并在交付前实际检查渲染页面。
相同依赖环境下，可运行 `python skills/slides/scripts/type_smoke_test.py --output-dir <新目录>`
构建单篇分享、多篇分享、调研和技术报告的合成排版测试；它验证分发与排版，不验证真实报告内容。

原 `academic-slides` 已拆分为上述三个 Skill，不保留同名入口。
重新安装时可通过 `npx skills add lirnut/lrac-skills --skill slide-share slide-survey slide-tech`
选择新入口。不要假定 `npx skills update` 会自动删除旧名称；先检查执行器中的旧安装，
确认替代入口可用后再通过安装工具移除旧 Skill，不自动删除用户文件。
旧经验的 `academic-slides` 标签应按内容重新归入三种类型，不全部映射为论文分享。

### skill-expcap

在其他项目中完成一个有实质结果的阶段后，自动检查并收集可跨项目复用的通用经验，写入中央开发仓库
`~/Repos/lrac-skills/skills/skill-update/logs/`，不写入安装副本。
需要 Python 3.9+、Git 和 Unix 文件锁（Linux/macOS），不依赖特定 Agent harness。

- 单次记录：“用 skill-expcap 记录刚才这次修复的经验。”
- 直接提交：“用 skill-expcap 记录下面这段经验：我在……情况下采用……，结果是……。”
- 保存做法：“把我刚才说的做法固定到经验库，还没验证，先作为待审核建议。”
- 自动阶段采集：“使用 skill-expcap，在项目完成阶段后自动记录通用经验。”

加载后无需逐次提醒：Agent 在子任务验收、修复验证或交付物检查完成时判断阶段结束，
并自动筛选通用经验；没有合格经验则不写入，不记录项目进度或专属偏好。
这不是后台定时器，也不保证未加载或跨会话时自动触发；仓库不存在、只读模式或权限不允许时跳过。

显式提交不必等待阶段结束，也不要求 Agent 重做用户的实践。记录在 `evidence` 中保留脱敏后的关键原话，
另行提炼方法、动作和适用范围：用户报告的结果标为 `user-stated`，尚未验证的方法标为 `unverified`，
不虚构验证或效果。普通“这次请这样做”不等于要求长期记录；项目专属偏好不包装成通用经验。
记录仍写入 `skills/skill-update/logs/events/`，不新增字段或目录；保存不等于采用，后续由 `skill-update` 审核。

### skill-webcap

围绕本地 Skill 定向搜索同类或相邻能力，或分析指定仓库，提炼值得借鉴的设计。
先比较本地已有做法，再记录仓库线索或具体改进候选；不安装外部 Skill、不执行下载代码，也不修改本地 Skill。

- “用 skill-webcap 给 slide-share 找最多 5 个相关 Skill，只收集我们尚未覆盖的做法。”
- “用 skill-webcap 比较这个仓库与我们的 skill-update，先保存候选，不要修改。”

可借助已可用的 `find-skills` 和 skills.sh 发现来源，也可使用当前执行器的搜索/网页工具；
`find-skills` 和 Skills CLI 都不是必须安装的运行依赖。CLI 下载与执行仍须符合权限，不会自动批准安装。
实际判断以原始文件、适用条件、成本和验证方案为依据，不以安装量或 stars 证明质量。

所有记录直接存为 `skills/skill-update/logs/web/*.json`，仓库、具体出处和借鉴内容写入字段，不再拆子目录：

- `repository-lead`：相关仓库线索，可以尚未形成具体建议。
- `reference-candidate`：已读原始材料并与本地比较的独立借鉴点，包含出处、版本或内容哈希、适用范围和验证办法。

这两种记录分别标为“已发现”和“已观察源码”，不表示已验证有效。允许没有值得引入的候选。
需要 Python 3.9+、Git 和 Unix 文件锁（Linux/macOS），日志目录在首次有效采集时创建。
仓库不存在、未忽略日志、只读模式或权限不足时不写入，也不自动修复环境。

### skill-update

手动整理本地经验、网络候选或直接反馈，加载已安装的 `skill-creator` 修改并验证 Skill，
在 `feat/<skill-id>-skill` 上创建本地提交。未合并分支持续复用，不使用 worktree，
不自动推送或合并。

- “用 skill-update 根据最近经验更新 slide-share。”
- “用 skill-update 结合已收集的网络候选更新 slide-share。”
- “用 skill-update 联网调研后改进 slide-share。”（显式请求时调用可用的 `skill-webcap`）
- “用 skill-update 继续推进 slide-share 的待审核分支。”

管理工具新增 `list --source webcap` 和 `list --source all`；不带来源参数时保留原有经验查询行为。
审核决定沿用 `applications/`，支持 `--event <id>`、`--webcap <id>` 和混合引用；仓库线索不能直接标记为采用。
新管理工具兼容旧日志，涉及网络引用的决定使用 v2 格式；写入这类决定前请同步更新已安装的 `skill-update`。

`skill-creator` 是修改阶段的依赖，不随本仓库自动安装；缺失时会停止并提示。
`logs/` 被 Git 忽略，不随安装或更新分发。更新仓库代码前请保留 `.gitignore` 中的日志规则。

采集和审核回归测试均在隔离临时仓库运行，不访问网络或改动真实日志：

```sh
python skills/skill-update/skill-update/scripts/test_experience_tools.py
python skills/skill-update/skill-webcap/scripts/test_webcap_tools.py
```
