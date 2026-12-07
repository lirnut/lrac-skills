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
    │   ├── rsrch-init/            # 科研项目识别、初始化与技能启用
    │   └── rsrch-record/          # 全科研流程的 MyST 记录
    ├── slides/                    # 分组目录，不包含 SKILL.md
    │   ├── _shared/               # 通用规范、模板和工具的维护源
    │   ├── scripts/               # 资源同步与分发检查
    │   ├── slide-share/           # 单篇或多篇论文分享
    │   ├── slide-survey/          # 主题调研与路线比较
    │   └── slide-tech/            # 技术设计、实现与验证
    └── skill-update/              # 分组目录，不包含 SKILL.md
        ├── skill-update/          # 手动迭代和待审分支管理
        ├── skill-expcap/          # 跨项目经验采集
        └── logs/                 # 本地经验，不进入 Git，首次采集时创建
```

## Skills

### Research

科研技能适用于研究方向、文献调研、理论思考、实现发现和实验验证等整个科研过程，
不以“正在运行实验”作为启用条件。项目被明确认定为科研项目后，尝试使用这些技能：

| Skill | 用途 |
|---|---|
| `rsrch-init` | 识别科研项目，持久化项目身份，并尝试加载已启用的科研技能 |
| `rsrch-record` | 在项目 `.records/` 内维护方向、发现、实验方案与结果报告 |

- “用 rsrch-init 将这个项目初始化为科研项目，并启用科研记录。”
- “这个科研项目接下来先做文献调研，用 rsrch-record 记录发现。”
- “更新研究方向，为下一版实验方案分配子编号，把结果更新到对应报告。”

`rsrch-init` 创建 `.records/.rsrch.json`（默认启用 `rsrch-record`）和
`.records/archived/`，并只追加或更新根目录 `AGENTS.md` 中的受管理区块，保留其他项目指令。
后续 Agent 应读取项目上下文并尝试加载相应技能；是否跨会话自动激活取决于执行器是否发现技能或
读取项目指令，保存标记本身不代表技能已成功加载，不会自动安装缺失技能。
默认只启用 `rsrch-record`，未来科研技能可经用户授权后通过初始化工具的 `--enable` 显式加入。

记录采用 MyST Markdown：

| 类型 | 文件名 | 更新方式 |
|---|---|---|
| `direct` | `主编号-direct-标题.md` | 科研路线，优先修改原文 |
| `finding` | `主编号-finding-标题.md` | 调研、发现与思考 |
| `exp` | `主编号-子编号-exp-标题.md` | 实验方案，实质性迭代优先新增子编号 |
| `exprep` | `主编号-子编号-exprep-标题.md` | 对应方案的结果与分析，更新原报告 |

`direct` 与 `finding` 共用不重复的主编号；每个方向独立递增子编号，`exp` 与其 `exprep`
使用相同的主编号、子编号一一对应。分配编号时计入归档，取历史最大编号加一，不复用空号。
方向废弃后，将该方向及其全部方案、报告整体移入 `.records/archived/`，不删除、不去编号。
记录留在实际科研项目，不写入技能安装副本；没有实质科研进展时不机械生成记录。

可分别安装，但初始化后的记录流程需要 `rsrch-record` 在当前执行器中可用：

```sh
npx skills add lirnut/lrac-skills --skill rsrch-init rsrch-record
```

工具需要 Python 3.9+ 和 Unix 文件锁（Linux/macOS），不要求安装 MyST 发布工具。
以下测试使用隔离项目和独立安装副本，不会将本仓库初始化为科研项目：

```sh
python skills/research/rsrch-init/scripts/test_init_research.py
python skills/research/rsrch-record/scripts/test_records.py
```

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

### skill-update

手动整理本地经验或直接反馈，加载已安装的 `skill-creator` 修改并验证 Skill，
在 `feat/<skill-id>-skill` 上创建本地提交。未合并分支持续复用，不使用 worktree，
不自动推送或合并。

- “用 skill-update 根据最近经验更新 slide-share。”
- “用 skill-update 继续推进 slide-share 的待审核分支。”

`skill-creator` 是修改阶段的依赖，不随本仓库自动安装；缺失时会停止并提示。
`logs/` 被 Git 忽略，不随安装或更新分发。更新仓库代码前请保留 `.gitignore` 中的日志规则。
