<div align="center">

# agent-deputy

**Takes a coding task from a first look to a delivery with evidence: it asks before it starts, shows where it is, and says how far it really got.**

Small changes are just done. Anything bigger waits for your approval first.<br>
One command lists every task on this machine and what each one needs from you.

[![Release](https://img.shields.io/github/v/release/xiatiandeairen/agent-deputy?color=2b7bb9)](https://github.com/xiatiandeairen/agent-deputy/releases)
[![Python](https://img.shields.io/badge/python-3.9%2B-3776ab?logo=python&logoColor=white)](cli/ad)
[![Claude Code skill](https://img.shields.io/badge/Claude%20Code-skill-d97757)](skill/SKILL.md)
[![License](https://img.shields.io/badge/license-MIT%20%2F%20Apache--2.0-blue)](#license)

English · [简体中文](README.zh-CN.md)

[Quick start](#quick-start) · [Usage](#usage) · [How it works](#how-it-works) · [FAQ](#faq)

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

<sub>Real output of `ad list` for one sample task. The skill and the command speak Chinese. It says: task 1228-01 is waiting for you (等你); it has 2 of 4 acceptance cases implemented; the question is whether to retry or report an error when a request fails, with "retry once" recommended; two cases are blocked until you answer; and you have allowed merging into main and pushing, in your own words.</sub>

## Contents

- [Why agent-deputy](#why-agent-deputy)
- [Quick start](#quick-start)
- [Usage](#usage)
- [How it works](#how-it-works)
- [What it touches](#what-it-touches)
- [FAQ](#faq)
- [Contributing](#contributing)
- [License](#license)

## Why agent-deputy

You ask a coding agent for a change. It starts editing before you agree on what to build, goes quiet for twenty minutes, and comes back with "done". You find out later that it was never run the way a user would run it.

| Problem | What agent-deputy does |
| --- | --- |
| It changes code before the task is clear | Looks first, without writing anything. Only a change that is clear, local, easy to undo and easy to see go wrong starts right away; the rest waits for your approval |
| It asks one question now and another ten minutes later | Puts the approach, the acceptance cases, where the result goes and what it needs you for into one message, so you decide once |
| You cannot tell where it is or what it is waiting for | One progress line for each stage, and `ad list` for every task in every session |
| It pushes because you once said "go ahead" | An action others can see needs your own words. What you allow ahead of time is written down with them, and you can take it back at any point |
| "Done" means the code was written | Each acceptance case has to run at its real entry point. If one did not, the first line of the delivery says "not finished", and which one |
| Worktrees and half-done tasks pile up | `ad end` refuses to close a task while a question is open or a worktree it made is still there |

Boundary: agent-deputy carries out changes you want. It does not decide whether the plan is a good one, and it does not refactor beyond the task: it tells you instead.

## Quick start

```bash
git clone https://github.com/xiatiandeairen/agent-deputy
cd agent-deputy
mkdir -p ~/.claude/skills ~/.local/bin
ln -s "$PWD/skill" ~/.claude/skills/agent-deputy
ln -s "$PWD/cli/ad" ~/.local/bin/ad
```

`~/.local/bin` has to be on your `PATH`. Then ask Claude Code for a code change as usual: the skill is meant for every coding task, and the first line you see is `▶ agent-deputy 已进场` ("agent-deputy is on it").

To stay on a release instead of the latest commit, run `git checkout v0.1.0` in the clone.

### Requirements

- Claude Code. `ad` only registers tasks from inside a Claude Code session.
- Python 3.9 or later and git; no packages to install.
- macOS. It has not been run on other systems.

These skills are optional. Without them the agent does the same work with your project's own commands:

| Skill | Used for |
| --- | --- |
| [agent-sign](https://github.com/xiatiandeairen/agent-sign) | The written record you approve, and the check against it at the end. Required only for tasks handed to the background |
| [agent-verify](https://github.com/xiatiandeairen/agent-verify) | Registering evidence, and a report reviewed by an agent that did not write the code |
| [agent-quay](https://github.com/xiatiandeairen/agent-quay) | Queueing builds and tests; borrowing simulators, devices and test accounts |
| [agent-build](https://github.com/xiatiandeairen/agent-build) | Fast Xcode and Cargo builds in worktrees |

## Usage

Talk to the agent:

| You say | What happens |
| --- | --- |
| "Rename this label to Cart" | One line says what it is about to change and that the impact is small, then it does it |
| "Tapping pay twice charges twice, fix it" | Finds the root cause first, then stops with the cause, the fix, the acceptance cases and how each will be tested. Nothing changes until you approve |
| "Take these four fixes to the background, I'm leaving" | You confirm the records, where each one goes and what may be pushed in one message. Background agents implement; this session does everything others can see |
| "Don't push yet" | Takes effect at once and is written down |
| "Where are you stuck?" | First what is missing and why, then what has been done |

While it works you see a line like this at every stage:

```text
✓ 摸底 ✓ 签署 ✓ 定用例 ✓ 先红 3/3 ▸ 实现 1/3 · 审查 · 验证 · 清理 · 交付
```

The stages are: look (摸底), approval (签署), cases (定用例), see them fail (先红), implement (实现), review (审查), verify (验证), clean up (清理), deliver (交付). Small changes skip most of them.

### The `ad` command

The agent runs `ad` by itself. The one for you is `ad list`:

```bash
ad list             # every task, what it is waiting for, what you have allowed
ad list 1228-01     # one task
ad list --json      # for programs
```

| State | Meaning | What you do |
| --- | --- | --- |
| 在做 (working) | The session is busy with it | Nothing |
| 等你 (waiting for you) | It asked something you have not answered | Answer in that session |
| 停下了 (stopped) | The session is idle and the task is not finished; the reason is shown | Nothing, or ask it to go on |
| 中断了 (interrupted) | The session was closed before the task was finished | Resume it, or let another session take over |

A task is only closed when its questions are settled, its record is done and its worktrees are gone. Otherwise `ad end` says what is missing:

```console
$ ad end 1228-01
ad: 1228-01 没有结束，还留在看板上：
- 上次停下时在问用户：请求失败时重试还是直接报错。已经了结的，写明怎么了结：--resolved "<说明>"
```

| Exit code | Meaning |
| --- | --- |
| 0 | Done |
| 1 | Something it needs could not be read |
| 3 | Wrong usage, or a condition is not met. Nothing was changed |

## How it works

```mermaid
flowchart LR
    B["look first,<br/>write nothing"] --> C{"clear, local,<br/>easy to undo?"}
    C -- "yes" --> E["implement"]
    C -- "no" --> D["one message to approve:<br/>approach, cases, delivery"]
    D -- "you approve" --> F["see the cases fail"]
    F --> E
    E --> G["review and verify<br/>at the real entry point"]
    G --> H["clean up and deliver:<br/>how far it really got"]
```

- **The weight follows the task.** How many cases, how thorough a review and whether to use a worktree depend on how much the change affects, whether it can be undone, and how soon a mistake would be noticed.
- **States are worked out, not reported.** `ad` compares what was registered with whether the session is open, busy, and whether you have spoken since the question.
- **Stopping rules.** If the root cause turns out wrong or the scope grows, the code stays where it is and you are asked again.
- The rules are in [`skill/SKILL.md`](skill/SKILL.md), those for background work in [`background.md`](skill/references/background.md), and the reasons in [`docs/design.md`](docs/design.md) (all in Chinese).

## What it touches

- **Your repository**: the change you asked for. When a task needs its own space, a branch and a worktree under `.agents/deputy/worktrees/`, removed when the task is delivered. Committing and pushing only when you allowed it.
- **`~/.local/state/agent-deputy/`**: one small file per task, with the title, the question, your words of approval and the paths involved. Finished ones are cleared after 7 days; reports are never deleted.
- **Read only**: Claude Code's session transcripts under `~/.claude/projects/`, to tell whether you have answered and whether agent-verify was used.
- **Programs `ad` runs**: `git`, `ps` and `claude agents --json`. `ad` itself sends nothing anywhere.

## FAQ

<details>
<summary><b>Does it slow down a one-line change?</b></summary>

It adds one line saying what will change. Such a change needs no approval, no separate cases and no report, but it is still run once and its diff read.
</details>

<details>
<summary><b>It did not start by itself. What now?</b></summary>

The agent decides from the skill's description. Type `/agent-deputy` followed by the task.
</details>

<details>
<summary><b>What if <code>ad</code> is missing or cannot write?</b></summary>

The work goes on as usual, and the delivery says that the task was not registered.
</details>

<details>
<summary><b>Can two sessions work on the same task?</b></summary>

No. While the session that registered it is open, `ad` refuses changes from another one. Once it is closed, the next session that updates the task takes over.
</details>

<details>
<summary><b>Is there an English version?</b></summary>

Not yet. The skill, the output of `ad` and the design documents are in Chinese.
</details>

## Contributing

Issues and pull requests are welcome. Before you send one:

- `just test` runs the tests of `ad` (`python3 cli/tests/run.py` without [just](https://github.com/casey/just)).
- If you change `skill/`, compare the agent's behaviour before and after on the scenarios it affects in [`evals/evals.json`](evals/evals.json), and say in the pull request which ones you ran. They start real Claude Code sessions and cost money.

How versions are numbered and released is in [RELEASING.md](RELEASING.md).

## License

Licensed under either of [Apache License, Version 2.0](LICENSE-APACHE) or [MIT license](LICENSE-MIT) at your option.
