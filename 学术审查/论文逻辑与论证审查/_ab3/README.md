# _ab3 — 非循环 A/B

不随技能包提交。产物全部由子代理跑出；`gold.json` 按稿件行号独立定义，不引用
扫描正则，也不引用技能输出。

- `case/` 同一输入（72 行 2 型糖尿病队列稿件，含 8 处真实缺陷与 4 处陷阱）
- `runs/base/` 基础 Agent（无 Skill）
- `runs/skill/` v2 技能臂
- `runs/final_v3/` v3 技能臂（手工加严门槛前）
- `runs/v3_live/` v3 技能臂（最终包）
- `gold.json` 8 条缺陷 + 4 处陷阱，均带行号
- `ab_results.json` 四臂评分

复跑评分：`python3 ab3_run.py score runs/<arm>/result.json`

匹配只看 finding 主锚点是否落在缺陷行；规则族用于区分同一行上的不同缺陷
（如摘要行同时是数值冲突与强度夸大）。
