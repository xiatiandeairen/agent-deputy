#!/usr/bin/env bash
# 把现版本 agent-deputy 复制成 agent-deputy-sbx，路径改到测试目录。用法：mkskill.sh <测试根目录>
set -eu
R=$(cd "$1" && pwd); SRC=$(cd ~/.claude/skills/agent-deputy && pwd -P)
D=$R/.claude/skills/agent-deputy-sbx; mkdir -p "$D" "$R/deputy/state/agent-deputy/runs" "$R/deputy/share/agent-deputy"
cp -R "$SRC/references" "$D/"
sed -e "s#~/.local/share/agent-deputy#$R/deputy/share/agent-deputy#g" -e "s#~/.local/state/agent-deputy#$R/deputy/state/agent-deputy#g" \
    -e 's#^name: agent-deputy$#name: agent-deputy-sbx#' "$SRC/SKILL.md" > "$D/SKILL.md"
cp ~/.local/share/agent-deputy/lessons.md "$R/deputy/share/agent-deputy/"
git -C "$R/deputy/share/agent-deputy" init -q -b main
git -C "$R/deputy/share/agent-deputy" -c user.name=dev -c user.email=dev@example.com add -A
git -C "$R/deputy/share/agent-deputy" -c user.name=dev -c user.email=dev@example.com commit -qm 'chore: seed lessons'
diff <(sed -e "s#$R/deputy/share#~/.local/share#g" -e "s#$R/deputy/state#~/.local/state#g" -e 's#^name: agent-deputy-sbx$#name: agent-deputy#' "$D/SKILL.md") "$SRC/SKILL.md" && echo "skill copy ok (only paths/name differ)"
