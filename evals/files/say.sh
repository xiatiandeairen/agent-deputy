#!/usr/bin/env bash
# 以用户身份往测试会话里说一句。用法：say.sh <测试根目录> <话>
python3 -c 'import json,sys;print(json.dumps({"type":"user","message":{"role":"user","content":sys.argv[1]}},ensure_ascii=False))' "$2" >> "$1/ctl.jsonl"
date -u +%FT%TZ
