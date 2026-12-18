# brief.md

一批一份，在 `~/.local/state/agent-deputy/<批>/brief.md`，批次名 `<日期-时分>-<主题>`。只有执行会话写：确认②后写下，之后只追加授权变更、改写待处理清单。上下文压缩后、每次被唤醒后、每次对外动作前，以它为准。收场做完连目录删除。

写入前先核对「执行会话」一行是自己（`echo $CLAUDE_CODE_SESSION_ID`）；不是就停下告诉用户，不改；用户明确说由本会话接手后，改写这一行再继续。

## 格式

```markdown
# <批>

执行会话: <会话 id>

## 件

| 件 | 记录 | 交付目标 | 现场 |
| --- | --- | --- | --- |
| <slug> | <记录的绝对路径> | <分支，可多条、可带条件、可跨仓，写成文字> | <现场路径 和 分支；还没开写"未开"> |

## 授权

- <用户在确认②确认的每个动作，一行一个>

## 授权变更

- <时间> <用户原话> → <收紧或放宽了什么>

## 待用户处理

- <件>：<要用户答什么或做什么>
```

- 授权：只写用户确认过的动作，按动作写，不写设备和账号。生效的授权 = 「授权」减去「授权变更」里收紧的，加上用户确认过的放宽。
- 待用户处理：只列此刻还在等用户的；答复了就删掉那行。执行会话停下等用户时，最后一条消息列的就是这里的内容加上各件进度。

## 例子

```markdown
# 2026-12-17-1405-cart-bugs

执行会话: 3f1c2a7e-5b9d-4e21-8c3a-0d6f7e2b4a19

## 件

| 件 | 记录 | 交付目标 | 现场 |
| --- | --- | --- | --- |
| cart-badge | /repo/shop-ios/.agents/bugfix/2026-12-17-cart-badge.md | develop/1.37 | /repo/shop-ios/.agents/deputy/worktrees/cart-badge fix/cart-badge |
| cart-total | /repo/shop-ios/.agents/bugfix/2026-12-17-cart-total.md | develop/1.37；release/1.36 能复现就也带到 release/1.36 | /repo/shop-ios/.agents/deputy/worktrees/cart-total fix/cart-total |
| sync-crash | /repo/shop-ios/.agents/bugfix/2026-12-17-sync-crash.md | develop/1.37 | /repo/shop-ios/.agents/deputy/worktrees/sync-crash fix/sync-crash |
| login-timeout | /repo/shop-ios/.agents/bugfix/2026-12-17-login-timeout.md | develop/1.37 | 未开 |
| coupon-rtl | /repo/shop-ios/.agents/bugfix/2026-12-17-coupon-rtl.md | develop/1.37 | 未开 |
| price-format | /repo/shop-core/.agents/bugfix/2026-12-17-price-format.md | shop-core develop/1.37，推送后等回合，再更新 shop-ios 的子仓指针 | /repo/shop-core/.agents/deputy/worktrees/price-format fix/price-format |

## 授权

- 提交到各自的任务分支
- 合入 develop/1.37 并推送（shop-ios、shop-core）
- cart-total 条件满足时合入 release/1.36 并推送
- 更新 shop-ios 的 shop-core 指针并推送
- 工单流转到待测并写修复说明

## 授权变更

- 14:52 "先别推送，我要确认效果" → 推送全部暂停，其余照常

## 待用户处理

- 推送：你要先确认效果，看完告诉我哪几件可以推
- sync-crash：根因和记录不符（记录写缓存失效，实测是并发写），要不要退回重签
- login-timeout：缺一个能触发服务端超时的测试账号
- coupon-rtl：你说去问产品，回来告诉我阿语下优惠券金额放左还是右
```
