#!/usr/bin/env bash
# 起一个无头 agent-deputy 会话：用户消息从 ctl.jsonl 读（往里追加一行就是用户说一句），输出写 out.jsonl。用法：run.sh <测试根目录> <prompt 文件>
set -u
R=$(cd "$1" && pwd); P=$2
cd "$R"; : > ctl.jsonl
python3 -c 'import json,sys;print(json.dumps({"type":"user","message":{"role":"user","content":open(sys.argv[1]).read().replace("ROOT",sys.argv[2])}},ensure_ascii=False))' "$P" "$R" >> ctl.jsonl
export XDG_DATA_HOME=$R/xdg/share XDG_CONFIG_HOME=$R/xdg/config
tail -n +1 -f ctl.jsonl | claude -p --input-format stream-json --output-format stream-json --verbose \
  --permission-mode acceptEdits \
  --settings '{"sandbox":{"enabled":true,"autoAllowBashIfSandboxed":true,"allowUnsandboxedCommands":false}}' \
  --allowedTools Agent SendMessage Read Glob Grep Write Edit TodoWrite \
  > out.jsonl 2> err.log
echo "claude exited $?" >> err.log
