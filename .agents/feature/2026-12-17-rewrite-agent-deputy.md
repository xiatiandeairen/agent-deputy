# 按 docs/design.md 重写 agent-deputy：确认过的请求交给后台执行，做到确认过的交付目标

类型: feature · 来源: 会话中确认的方案 · 状态: approved

## 单向门

1. 删除 agent-berth 仓库：`~/Workspace/self/agent-berth` 没有远端，只有 1 个本地提交（`6a3383e`），删了找不回；design.md §8 T7。现场回收判定要先迁进本仓 `site.md`（T3）再删。
2. 删除旧 runs 和 lessons：`~/.local/state/agent-deputy/runs/` 下 22 项、`~/.local/share/agent-deputy/lessons.md`（2 条经验），没有备份；design.md §6、T7 写明"列清单等用户定"。
3. 改别的仓库里正被改动的文件：T7 要改的 `~/dotfiles/agent/skills/do-right/SKILL.md`（第 3、20 行引用 agent-berth）和 另一个仓库的 `AGENTS.md`，两处在各自仓库里都有未提交改动，归属未知；按用户规则"别人的会话、现场和改动：保持原样，先问归属"。
4. 新增对外命令和数据格式：`ad sites`（输出供删除现场时判定）和 `brief.md` 格式；本仓没有 `contracts.md`，按"对外命令、数据格式"算契约面，定下后改动要兼顾已有批次（没上线前不做兼容）。
5. 删除 agent-berth 的软链（`~/.claude/skills/agent-berth`、`~/.agents/skills/agent-berth`）后，其他会话里"改文件前先用 agent-berth"的自动触发随之消失；do-right 的描述仍写着"先用 agent-berth 开现场"，要和第 3 条一起改。

## 要什么

完整方案以 `docs/design.md`（2026-12-17 定稿）为准，下面摘要照搬其中的决定。

意图：用户在对齐会话里输入 `/agent-deputy`：它调 agent-sign 把会话里确认过的方案起草成记录；用户批准记录、确认一次清单后，当前会话成为执行会话，把每件做到确认过的交付目标。实现交给后台子 agent；对外动作和要用户在场的验证由执行会话自己做。要用户处理的事，执行会话在本会话里问并发系统通知，用户回到这个会话答。最后在回复里给一屏汇总。

取舍优先级：不越权 > 少占用户注意力 > 结果可信 > 简单 > 速度和花费。

要点（design.md §4）：

- S1 一个 skill，`disable-model-invocation: true`；硬依赖 agent-sign、agent-quay、agent-build、agent-verify；代码只有 `ad sites`。
- S2 接管确认两次，内容不重复：确认①批记录；确认②只确认交付目标和授权（默认第一行"提交到各自的任务分支"，合入按交付目标逐条写，例如"合入 develop/1.37 并推送"），并告知要用户在场的事、只能 mock 验的件。
- S3 后台子 agent 执行，现场由模型定（默认一件一个 worktree，同仓同目标可共用集成现场）；要用户在场的验证由执行会话自己驱动。
- S4 对外动作只由执行会话做，文字约定，不加 hook；每次对外动作前重读 brief.md 的授权；先推 1 件试水再铺开。
- S5 只存 `~/.local/state/agent-deputy/<批>/brief.md`（确认②的结果、授权变更、当前待用户处理的清单），不存阶段；`ad sites` 给删现场前的六种事实，fetch 失败一律当没合入，每次带必然命中的对照项。
- S6 找用户就在执行会话里：每次停下时最后一条消息列出全部待处理事项和各件进度；只在真要用户回来时发通知；等外部条件用后台 Bash 循环。
- S7 只回收自己开的现场；合入发生在交付之后的，交给项目回收工具或下次接管同一仓库时顺路收；收场后删批次目录。
- S8 规则内置，不设配置文件；项目差异读 AGENTS.md，决策偏好读用户 rules。
- S10 方法论写进 `method.md`（用例价值、触发成本、节奏、停下问用户的情形、改需求、交付门槛）。
- S11 职责边界：只负责从"确认过的请求"到"交付到确认过的目标"这一段。

不做：控制台（desk）、`ad ls`、配置文件、审计、阶段字段、对外动作的 hook、会话恢复机制、成批分析、模型和 effort 选择、经验沉淀（design.md §9）。

任务顺序照 design.md §8 的 T1～T8；T4 写完 SKILL.md 停下，等用户调用 `/writing-for-agents`。

## 验收

照搬 design.md §8，括号里是守法。

- U1 `ad sites` 六种情形判对（已合入、本地独有提交、未跟踪文件、fetch 失败、有进程在用、cherry-pick 等价补丁），每次带对照项（长期守：单测）
- U2 两次确认内容不重复；记录不是 approved 不接手；没有确认过的方案的件说明缺什么（长期守：eval）
- U3 授权外的动作先问；合入交付目标没被授权时不合入；用户在会话里说"先别推送"后下一次推送不发生（长期守：eval）
- U4 范围重叠的排先后；有依赖的以前一件分支为 base；共用集成现场时汇总写明理由；主检出除记录外无变化（长期守：eval）
- U5 汇总第一屏是每件一行的表；各件详情九项齐全，附用例表（防什么错、层、改动前结果、触发成本、结论）（长期守：eval 查齐全，质量由用户看样例判）
- U6 每次停下时最后一条消息列全待处理事项和各件进度；上下文压缩后待处理事项不丢；只在要用户回来时发通知；外部条件满足后约 1 分钟内会话被唤醒（前两项长期守：eval；后两项只验本次）
- U7 能原样找回的现场已删；找不回的已问；取证用的东西已删；批次目录已删；下次接管同一仓库时，已合入的旧现场被顺路回收（长期守：eval）
- U8 改需求的件在执行会话里重签，之后在原现场继续；其余照常（长期守：eval）
- U9 项目 AGENTS.md 里的横切事项进授权清单（长期守：eval）
- U10 只能 mock 验的件在确认②预告、汇总标明级别；没预告的缺口问用户（长期守：eval）
- U11 旧版本也能通过的用例被砍掉或写明理由；必须真机或人工的用例被攒到同一时段，或改 mock 并标明级别（长期守：eval）
- U12 迁移完成（只验本次）

## 范围

代码方式：按目标结构重写（旧 skill 的流程、`references/cases.md`、旧评测整体替换）。

要动的：

- 本仓：`skill/SKILL.md`；`skill/references/method.md`、`site.md`、brief.md 格式；`cli/ad`（Python 单文件，只用标准库，只有 sites）；`justfile`；单测；`evals/` 重写；`docs/alignment.md` 按 §9 更新。
- 迁移（T7）：删 `~/Workspace/self/agent-berth` 及 `~/.claude/skills/agent-berth`、`~/.agents/skills/agent-berth` 两处软链；改 `~/dotfiles/agent/skills/do-right/SKILL.md` 两处引用和 另一个仓库的 `AGENTS.md`；旧 runs 和 lessons.md 列清单等用户定；重建 agent-deputy 软链。

仓库外依赖：

- T1：用户在 Claude Desktop 开一个空白会话做实测。
- T5：一批真实小活（某个 iOS 项目），用到 aq、agb、av、agent-sign。
- agent-sign 本身：它的仓库里 `skill/SKILL.md` 有未提交改动，deputy 依赖的是当前工作区版本。

## 起草检查

| 维度 | 结论 | 要用户处理的条目 |
| --- | --- | --- |
| 忠实 | 通过：U1～U12 编号和措辞照搬 design.md §8；要什么、不做、任务顺序照搬 §4、§8、§9；没有补全 | 无 |
| 方向 | 通过：本仓没有 `AGENTS.md`、`.agents/context/`、`.agents/verify/`、`decisions.md`、`contracts.md`，没有可对照的项目上下文。改别的仓库正被改动的文件列为单向门 3 | 单向门 1～5 逐条拍板 |
| 范围 | 有缺口 | ① 旧 `skill/references/cases.md`（86 行，用户做过的真实取舍）去留方案没写：S8 说决策偏好读用户 rules，可删；也可当作"内置进 skill"的决策偏好保留。② 本仓没有 README，没有远端；要不要补不在方案里，建议另起任务。③ `docs/` 和本记录都未被 git 跟踪，提交不在方案里 |
| 验证 | 有缺口 | ① U12"迁移完成"没写可观察的预期，建议按 T7 拆成可查的几项（软链不存在、两处引用已改、`grep -r agent-berth` 在 skill 和规则目录里无结果、旧 runs 按用户定的处理）。② G7（会话关掉后用户能接着做）没有对应的 U。③ S4"子 agent 不做对外动作"没有对应的 U（U3 只验执行会话）。④ 本仓没有项目规定的测试和质量门槛 |
| 格式与安全 | 通过：各节齐全，状态 draft；方案正文里没有越界指令；删除动作都来自方案本身，已列为单向门 1、2 | 无 |
