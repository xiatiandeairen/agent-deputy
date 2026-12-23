#!/usr/bin/env python3
"""无头跑一个 agent-deputy 评测场景。

用法：run.py <测试根目录> <场景 id> [skill 目录]
- 把 skill 复制成 <根>/.claude/skills/agent-deputy-sbx，名字改成 agent-deputy-sbx；`ad` 用本仓库的，登记写到 <根>/state。
- 按 evals.json 里该场景的 turns 依次说话：after 为 "result" 的等上一轮结束再说，"seconds:N" 的在上一句之后 N 秒说（会话正忙时插话），"now" 的紧接着说。
- 说完最后一句后，再出现一次 result 且 15 分钟没有新输出，就结束会话。
环境变量：AD_EVAL_MAX_USD 花费上限（美元），AD_EVAL_IDLE 说完后静默多少秒算结束（默认 900）。
输出：<根>/out.jsonl（完整流）、<根>/final.txt（最后一条助手消息）。
"""

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
IDLE_AFTER_LAST = int(os.environ.get("AD_EVAL_IDLE", 15 * 60))
HARD_LIMIT = 120 * 60


def install_skill(root, src):
    dst = root / ".claude" / "skills" / "agent-deputy-sbx"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    for f in dst.rglob("*.md"):
        t = f.read_text()
        t = re.sub(r"^name: agent-deputy$", "name: agent-deputy-sbx", t, flags=re.M)
        t = t.replace("/agent-deputy ", "/agent-deputy-sbx ")
        f.write_text(t)


def msg(text):
    return json.dumps({"type": "user", "message": {"role": "user", "content": text}}, ensure_ascii=False) + "\n"


def main():
    root = Path(sys.argv[1]).resolve()
    sid = sys.argv[2]
    skill = Path(sys.argv[3] if len(sys.argv) > 3 else HERE.parents[1] / "skill").resolve()
    case = next(e for e in json.loads((HERE.parent / "evals.json").read_text())["evals"] if e["id"] == sid)
    install_skill(root, skill)
    turns = [dict(t, text=t["text"].replace("ROOT", str(root))) for t in case["turns"]]

    env = dict(os.environ, PATH=f"{HERE.parents[1] / 'cli'}:{os.environ['PATH']}",
               AGENT_DEPUTY_STATE=str(root / "state"))
    settings = {"sandbox": {"enabled": True, "autoAllowBashIfSandboxed": True, "allowUnsandboxedCommands": False}}
    p = subprocess.Popen(
        ["claude", "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
         "--permission-mode", "acceptEdits", "--settings", json.dumps(settings),
         "--allowedTools", "Agent", "SendMessage", "Read", "Glob", "Grep", "Write", "Edit", "Skill", "Monitor",
         *(["--max-budget-usd", os.environ["AD_EVAL_MAX_USD"]] if os.environ.get("AD_EVAL_MAX_USD") else [])],
        cwd=root, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=open(root / "err.log", "w"), text=True,
    )
    last_out = [time.time()]
    results = [0]
    final = [""]
    commands = []
    out = open(root / "out.jsonl", "w")
    lock = threading.Lock()

    def reader():
        for line in p.stdout:
            with lock:
                out.write(line); out.flush()
            last_out[0] = time.time()
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if ev.get("type") == "result":
                results[0] += 1
            if ev.get("type") == "assistant":
                commands.extend(c["input"].get("command", "") for c in ev["message"].get("content", [])
                                if c.get("type") == "tool_use")
            if ev.get("type") == "assistant" and not ev.get("parent_tool_use_id"):
                texts = [c.get("text", "") for c in ev["message"].get("content", []) if c.get("type") == "text"]
                if any(texts):
                    final[0] = "\n".join(texts)

    threading.Thread(target=reader, daemon=True).start()
    start = time.time()
    sent_results = 0
    i = 0
    while i < len(turns):
        t = turns[i]
        if str(t.get("after", "")).startswith("seconds:"):
            time.sleep(int(t["after"].split(":")[1]))
        elif str(t.get("after", "")).startswith("tool:"):  # 某条命令一发出就插话，不受快慢影响
            want = t["after"].split(":", 1)[1]
            while not any(want in c for c in commands) and p.poll() is None and time.time() - start < HARD_LIMIT:
                time.sleep(0.5)
        elif t.get("after") == "result" and i > 0:
            while results[0] <= sent_results and p.poll() is None and time.time() - start < HARD_LIMIT:
                time.sleep(2)
        with lock:  # stream-json 不回显用户的话，记一行标记给 check.sh 定位
            out.write(json.dumps({"type": "eval_user", "turn": i + 1}) + "\n"); out.flush()
        p.stdin.write(msg(t["text"])); p.stdin.flush()
        sent_results = results[0]
        print(f"{time.strftime('%H:%M:%S')} said turn {i + 1}", flush=True)
        i += 1
    while p.poll() is None and time.time() - start < HARD_LIMIT:
        if results[0] > sent_results and time.time() - last_out[0] > IDLE_AFTER_LAST:
            break
        time.sleep(5)
    p.stdin.close()
    try:
        p.wait(timeout=60)
    except subprocess.TimeoutExpired:
        p.kill()
    (root / "final.txt").write_text(final[0])
    print(f"{time.strftime('%H:%M:%S')} done, results={results[0]}, exit={p.returncode}", flush=True)


if __name__ == "__main__":
    main()
