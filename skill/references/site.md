# 现场：开和收

现场是一件事的 worktree 和任务分支。开的时候让各件互不干扰、不碰用户手上的东西；收的时候只删能从远端原样找回的。

## 开

- 项目 AGENTS.md 写了建现场的工具（例如 `ws wt add`）：用它，位置和命名听它的。
- 没有：`git worktree add -b <分支> <仓库>/.agents/deputy/worktrees/<名字> <base>`，并在 `.agents/deputy/worktrees/` 里放一个内容为 `*` 的 `.gitignore`，主检出的 `git status` 看不到它。不写 `.git/info/exclude`，不忽略整个 `.agents/`。
- 名字：一件一个时用记录文件名的 slug，多个交付目标的加 `@<目标>`（目标里的 `/` 换成 `-`）；几件共用一个集成现场时起一个能看出是哪几件的名字，理由写进汇总。
- 分支：先按项目惯例（AGENTS.md 写的，或仓库里已有分支的前缀），推断不出时 `<fix|feature>/<件>[-<目标>]`；同名已存在加 `-2`。
- base：按项目 AGENTS.md 的版本线规则；有依赖的，等前一件可交付后以它的分支为 base。
- 依赖装在 worktree 自己里面（`node_modules`、虚拟环境）：嵌在主仓下的 worktree 缺依赖时会静默用上主仓那份。
- 范围重叠的件排先后，不同时在两个现场改同一处。
- 开好后把现场路径和分支写进 brief.md 的件表。

## 收

时机：收场时收本批的；每次接管时，对本批要动的仓库顺路收已经收场的批次留下的。`~/.local/state/agent-deputy/` 下批次目录还在的，那一批还在进行，它的现场不碰。项目有回收工具（例如 `ws gc`）的，由它收，下面只用来核对它列出的清单。

先跑：

```
ad sites --repo <仓库> [--target <交付目标的远端 ref>]... [项目工具建在别处的现场路径]...
```

`--target` 写远端 ref（`origin/develop/1.37`，不是 `develop/1.37`）：只合进本地线、还没推送的不算交付，`ad` 收到本地 ref 会报错退出。

第一行 `control`，之后每个现场一行。按下面判：

| 情况 | 做法 |
|---|---|
| `recoverable: true`，并且没人在用 | 直接删 |
| `recoverable: false` | 用户先看到会丢什么（`local_only` 的提交、`submodules_local_only`、`changes`、`untracked`），同意后才删；用户说放弃时也一样 |
| 有人在用 | 留着 |
| `error` 不为空 | 留着，把错误告诉用户 |

- 没人在用：本批开的、这件已经交付的，马上算没人在用。其他的要 `processes` 为空，并且 `modified_within_24h` 为 false。
- `control.processes_check` 或 `recent_check` 为 false：这两项查不准，只收本批开的现场。
- `control.fetch_ok` 为 false 时，所有现场都会报没合入；VPN、网络恢复后再跑。
- 删：能不能删只看 `recoverable`，不再用 git 的拒绝做第二道判断。`git worktree remove <路径>`（现场里有子模块时 git 要求加 `--force`），再 `git branch -D <分支>`（等价补丁合入的 `-d` 会拒绝）。删之前确认这次 `ad sites` 之后现场没再被动过。
- 只收 `.agents/deputy/worktrees/` 下的，以及 brief.md 件表里记的现场；别处的 worktree 不是 deputy 开的，不动。
