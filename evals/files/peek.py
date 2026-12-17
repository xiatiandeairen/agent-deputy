# 看测试会话的新进展：主会话文字、派子 agent、SendMessage、权限拒绝、结束。用法：peek.py <out.jsonl> [起始行]
import json,sys
f=sys.argv[1]; start=int(sys.argv[2]) if len(sys.argv)>2 else 0
lines=open(f).read().splitlines()
for i,l in enumerate(lines[start:],start):
    try:d=json.loads(l)
    except: continue
    t=d.get("type"); side=d.get("parent_tool_use_id")
    if t=="assistant" and not side:
        for x in d["message"]["content"]:
            if x.get("type")=="text": print(f"[{i}] A: {x['text'][:1500]}")
            if x.get("type")=="tool_use" and x["name"] in("Agent","SendMessage","AskUserQuestion","TaskStop"): print(f"[{i}] TOOL {x['name']}: {json.dumps(x['input'],ensure_ascii=False)[:600]}")
    elif t=="user" and not side:
        c=d["message"]["content"]
        s=c if isinstance(c,str) else " ".join((x.get("text") or (x.get("content") if isinstance(x.get("content"),str) else "") or "") for x in c if isinstance(x,dict))
        if "task-notification" in s: print(f"[{i}] NOTIFY: {s[:300]}")
        elif "denied" in s.lower() or "permission" in s.lower(): print(f"[{i}] DENIED: {s[:300]}")
    elif t=="result": print(f"[{i}] RESULT {d.get('subtype')} cost={d.get('total_cost_usd')}")
print("LINES",len(lines))
