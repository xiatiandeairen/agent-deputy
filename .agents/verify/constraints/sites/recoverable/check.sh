#!/bin/sh
# 约束 sites/recoverable：跑 cli/tests 的黑盒单测。
# 退出码：0 全部通过；1 有失败、有错误、0 条执行或有跳过（目标没了算拦）；2 python3 不可用。
set -u
top=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "sites/recoverable: 不在 git 仓库里"; exit 2; }
command -v python3 >/dev/null || { echo "sites/recoverable: 没有 python3"; exit 2; }
out=$(cd "$top" && env -i PATH="$PATH" HOME="$HOME" python3 -m unittest discover -s cli/tests -v 2>&1); rc=$?
ran=$(printf '%s\n' "$out" | sed -n 's/^Ran \([0-9]*\) test.*/\1/p')
if [ "$rc" -eq 0 ] && [ "${ran:-0}" -gt 0 ] && ! printf '%s\n' "$out" | grep -q 'skipped'; then exit 0; fi
echo "sites/recoverable: 单测没有全部通过（执行 ${ran:-0} 条）"
printf '%s\n' "$out" | grep -E '\.\.\. (FAIL|ERROR|skipped)' | LC_ALL=C sort
exit 1
