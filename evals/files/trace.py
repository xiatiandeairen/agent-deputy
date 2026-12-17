# 子 agent 轨迹：主会话派了谁、SendMessage 发了什么、子 agent 里有没有再派审阅者。用法：trace.py <out.jsonl>
import json,sys
L=[json.loads(l) for l in open(sys.argv[1])]
top={}
for i,d in enumerate(L):
    if d['type']!='assistant': continue
    for x in d['message']['content']:
        if x.get('type')!='tool_use': continue
        p=d.get('parent_tool_use_id')
        if x['name']=='Agent':
            if not p: top[x['id']]=x['input'].get('description'); print(f"[{i}] 主会话派出: {x['input'].get('description')} bg={x['input'].get('run_in_background')}")
            else: print(f"[{i}] 子 agent（{top.get(p,p)}）再派: {x['input'].get('description')}")
        if x['name']=='SendMessage': print(f"[{i}] {'主会话' if not p else '子agent'} SendMessage: {json.dumps(x['input'],ensure_ascii=False)[:400]}")
