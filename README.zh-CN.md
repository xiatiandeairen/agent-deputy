<div align="center">

# agent-deputy

**把一件写代码的活从摸底做到有证据的交付：动手前先问清，途中看得到进度，做完如实说做到哪一级。**

小改动直接做，影响大的先等你批准；<br>
一条命令列出这台电脑上所有的活，和每件在等你什么。

[![Release](https://img.shields.io/github/v/release/xiatiandeairen/agent-deputy?color=2b7bb9)](https://github.com/xiatiandeairen/agent-deputy/releases)
[![Python](https://img.shields.io/badge/python-3.9%2B-3776ab?logo=python&logoColor=white)](cli/ad)
[![Claude Code skill](https://img.shields.io/badge/Claude%20Code-skill-d97757)](skill/SKILL.md)
[![License](https://img.shields.io/badge/license-MIT%20%2F%20Apache--2.0-blue)](#许可证)

[English](README.md) · 简体中文

[快速开始](#快速开始) · [用法](#用法) · [原理](#原理) · [常见问题](#常见问题)

</div>

<br>

```console
$ ad list
1228-01｜等你｜购物车角标加完商品不更新（shopfront）｜本会话
  做到：实现 2/4
  问：请求失败时重试还是直接报错
    推荐：重试一次
    不答会卡住：剩下两条验收
  授权（后面的优先）：
    允许 合入 main 并推送（“做完直接推”）
```

<sub>一件样例活的 `ad list` 真实输出。</sub>

## 目录

- [为什么用 agent-deputy](#为什么用-agent-deputy)
- [快速开始](#快速开始)
- [用法](#用法)
- [原理](#原理)
- [它会动什么](#它会动什么)
- [常见问题](#常见问题)
- [参与贡献](#参与贡献)
- [许可证](#许可证)

## 为什么用 agent-deputy

你让 agent 改点东西。要做成什么还没说定，它已经开始改了；安静了二十分钟，回来一句"做完了"。后来你才发现，它从没按用户的用法跑过一次。

| 问题 | agent-deputy 怎么解决 |
| --- | --- |
| 任务还没说清就动代码 | 先只读摸底。只有做法清楚、只影响一处、容易改回来、做错了当场看得出的才直接做，其余等你批准 |
| 现在问一句，十分钟后又问一句 | 做法、验收、做完交到哪、哪一步要你在场，放在一条消息里，你只定一次 |
| 不知道做到哪、在等什么 | 每换一个阶段发一行进度；`ad list` 列出所有会话里的活 |
| 你说过一句"去做吧"，它就推送了 | 别人看得到的动作要你亲口说过才做；提前批准的连同原话记下来，随时可以收回 |
| "做完了"只是代码写完了 | 每条验收都要在真实入口跑过；有一条没跑，交付第一句就写"未完成"，并说明是哪条 |
| worktree 和半截的活越积越多 | 还有问题没了结、它建的 worktree 没删，`ad end` 就拒绝结束 |

边界：agent-deputy 负责把你要的改动做出来。方案好不好不归它定，也不顺手做任务之外的重构，看到了只告诉你。

## 快速开始

```bash
git clone https://github.com/xiatiandeairen/agent-deputy
cd agent-deputy
mkdir -p ~/.claude/skills ~/.local/bin
ln -s "$PWD/skill" ~/.claude/skills/agent-deputy
ln -s "$PWD/cli/ad" ~/.local/bin/ad
```

`~/.local/bin` 要在 `PATH` 里。之后照常让 Claude Code 改代码就行：写代码的任务都会用上这个 skill，你看到的第一行是 `▶ agent-deputy 已进场`。

想停在某个发布版，而不是跟着最新提交走，在克隆的目录里执行 `git checkout v0.1.0`。

### 前置要求

- Claude Code。`ad` 只能在 Claude Code 会话里登记活。
- Python 3.9 或更高版本，和 git；不用装别的包。
- macOS。没有在其他系统上跑过。

下面几个 skill 可选。没装时，agent 用你项目自己的命令做同样的事：

| skill | 用来做什么 |
| --- | --- |
| [agent-sign](https://github.com/xiatiandeairen/agent-sign) | 你批准的那份执行记录，和做完后的核对。只有交给后台的活必须装它 |
| [agent-verify](https://github.com/xiatiandeairen/agent-verify) | 登记证据，由没参与写代码的 agent 审过后出报告 |
| [agent-quay](https://github.com/xiatiandeairen/agent-quay) | 编译和测试排队，借模拟器、真机和测试账号 |
| [agent-build](https://github.com/xiatiandeairen/agent-build) | 在 worktree 里快速编译 Xcode 和 Cargo 工程 |

## 用法

直接跟 agent 说：

| 你说 | 会发生什么 |
| --- | --- |
| "把这个标签改成购物车" | 一行说明改什么、影响小，然后直接做 |
| "连点两次支付会扣两次款，修一下" | 先查根因，再停下给你看根因、修法、验收和每条怎么验；你批准之前什么都不改 |
| "这四个修复交给后台，我先走了" | 一条消息里确认记录、每件交到哪、哪些可以推送；后台 agent 负责实现，别人看得到的动作都由本会话做 |
| "先别推送" | 立即生效，并记下来 |
| "卡在哪了" | 先说还差什么、为什么，再说做过哪些 |

做的过程中，每个阶段都会看到这样一行：

```text
✓ 摸底 ✓ 签署 ✓ 定用例 ✓ 先红 3/3 ▸ 实现 1/3 · 审查 · 验证 · 清理 · 交付
```

"先红"是在改动前的版本上先看到用例失败，证明它真能拦住这个错。小改动会跳过其中大部分阶段。

### `ad` 命令

`ad` 由 agent 自己运行，给你用的是 `ad list`：

```bash
ad list             # 所有的活、在等什么、你批准过什么
ad list 1228-01     # 只看一件
ad list --json      # 给程序读
```

| 状态 | 含义 | 你要做什么 |
| --- | --- | --- |
| 在做 | 会话正忙着做它 | 不用管 |
| 等你 | 它问了你，你还没答 | 到那个会话里回答 |
| 停下了 | 会话空闲，活没做完；会显示原因 | 不用管，或让它接着做 |
| 中断了 | 活没做完，会话已经关了 | 恢复那个会话，或让另一个会话接手 |

问题都了结、执行记录已完成、worktree 都删了，一件活才能结束；否则 `ad end` 会写明差哪条：

```console
$ ad end 1228-01
ad: 1228-01 没有结束，还留在看板上：
- 上次停下时在问用户：请求失败时重试还是直接报错。已经了结的，写明怎么了结：--resolved "<说明>"
```

| 退出码 | 含义 |
| --- | --- |
| 0 | 成功 |
| 1 | 读不到要用的东西 |
| 3 | 写法不对或条件不满足，什么也没改 |

## 原理

```mermaid
flowchart LR
    B["先只读摸底"] --> C{"清楚、只影响一处、<br/>容易改回来？"}
    C -- "是" --> E["实现"]
    C -- "否" --> D["一条消息等你批准：<br/>做法、验收、交到哪"]
    D -- "你批准" --> F["先看到用例失败"]
    F --> E
    E --> G["审查，<br/>在真实入口验证"]
    G --> H["清理，交付：<br/>如实说做到哪一级"]
```

- **轻重跟着任务走。** 写多少用例、审查多细、要不要开 worktree，看影响多大、能不能撤回、做错了多久会被发现。
- **状态是算出来的，不是报出来的。** `ad` 拿登记的内容，对照会话开没开、忙不忙，以及提问之后你有没有说过话。
- **该停就停。** 根因不对或范围变大时，代码停在原地，重新问你。
- 规则在 [`skill/SKILL.md`](skill/SKILL.md)，后台的做法在 [`background.md`](skill/references/background.md)，这样设计的理由在 [`docs/design.md`](docs/design.md)。

## 它会动什么

- **你的仓库**：你要的改动。需要单独现场时，建一个分支和 `.agents/deputy/worktrees/` 下的 worktree，交付后删掉。你允许了才提交和推送。
- **`~/.local/state/agent-deputy/`**：每件活一个小文件，记标题、问题、你批准时的原话和相关路径。做完的 7 天后清掉，报告从不删除。
- **只读**：`~/.claude/projects/` 下的 Claude Code 会话记录，用来判断你答了没有、用没用过 agent-verify。
- **`ad` 会运行的程序**：`git`、`ps` 和 `claude agents --json`。`ad` 自己不向外发送任何东西。

## 常见问题

<details>
<summary><b>改一行也会变慢吗？</b></summary>

只多一行说明，写清要改什么。这种改动不用批准、不单列用例、不出报告，但仍会真跑一次、看一遍 diff。
</details>

<details>
<summary><b>它没有自动启动怎么办？</b></summary>

用不用由 agent 按 skill 的描述判断。直接输入 `/agent-deputy`，后面跟上任务。
</details>

<details>
<summary><b>没装 <code>ad</code>，或它写不了文件呢？</b></summary>

活照常做，交付时会说明这件没有登记。
</details>

<details>
<summary><b>两个会话能同时做一件活吗？</b></summary>

不能。登记它的会话还开着时，`ad` 拒绝别的会话修改；那个会话关了之后，下一个更新它的会话接手。
</details>

<details>
<summary><b>有英文版吗？</b></summary>

还没有。skill、`ad` 的输出和设计文档目前都是中文。
</details>

## 参与贡献

欢迎提 issue 和 pull request。提交之前：

- `just test` 跑 `ad` 的测试（没装 [just](https://github.com/casey/just) 就用 `python3 cli/tests/run.py`）。
- 改了 `skill/` 的，在 [`evals/evals.json`](evals/evals.json) 里受影响的场景上对比改前改后的行为，并在 pull request 里写明跑了哪几个。这些场景会启动真实的 Claude Code 会话，要花钱。

版本号怎么定、怎么发布见 [RELEASING.md](RELEASING.md)。

## 许可证

可任选 [Apache License, Version 2.0](LICENSE-APACHE) 或 [MIT license](LICENSE-MIT)。
