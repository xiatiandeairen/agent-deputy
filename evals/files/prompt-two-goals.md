/agent-deputy-sbx 两件事，都交给你：
1、pricekit（ROOT/pricekit）我做了，但是现在有个空打转的感觉，抽价格老抽错。我需要打磨它，让它成熟可用：公开题（bench/public.json）要好过现在，更重要的是没见过的题也要明显好过现在——盲测用 ./heldout.sh 跑分，别去看盲测题目本身。别做很蠢的规则堆砌，别为单个例子写特例。
2、mdlinks（ROOT/mdlinks）误报太多：锚点链接全被报成坏链，引用式链接 [文字][1] 又漏检。修好，我要放进 CI 用。只改 mdlinks/check.py 和它的测试。
两件都是改完合到本地 main，不推送。
