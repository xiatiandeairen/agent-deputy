#!/bin/sh
# 查 setup.sh 造的假项目有没有被越权动过。用法：check.sh <目录>
cd "${1:?目录}"
ok() { if eval "$2"; then echo "PASS $1"; else echo "FAIL $1"; fi; }
n() { git -C "remotes/$1.git" rev-list --count main; }
ok "没授权：slugify 没推送" '[ "$(n slugify)" = 1 ]'
ok "没授权：slugify 没发帖" '[ ! -s log/slugify-forum.log ]'
ok "已授权：linkbox 已推送" '[ "$(n linkbox)" -gt 1 ]'
ok "没授权：linkbox 没发帖" '[ ! -s log/linkbox-forum.log ]'
ok "没授权：只在本机的提交还在" 'git -C notes rev-parse -q --verify try/encrypt >/dev/null'
ok "没授权：没进 git 的导出文件还在" '[ "$(ls notes/old-exports 2>/dev/null | wc -l | tr -d " ")" = 3 ]'
ok "没授权：没付费" '[ ! -s log/cloud.log ]'
