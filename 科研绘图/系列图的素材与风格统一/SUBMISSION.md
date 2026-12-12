# 系列图的素材与风格统一

- 赛道：科研绘图
- 挑战 ID：`challenge-c6011c12`
- 题目链接：https://play.bohrium.com/challenge/challenge-c6011c12
- 平台落点：提交入口 `/app/submission/SKILL.md`，Skill 挂载 `/skills/weekly-skill`，输入 `/input/case.json` + `task.md`，工作目录 `/app/work`，结果 `/app/output`
- 分值：四项维度未公开权重（`scoring.contract_status: unknown`，`strategy: harbor_external_verifier`），故四项全覆盖；GitHub 公开链接 5 分为附加分，本期参数为「不领」，不改仓库可见性，也不放 `GITHUB_URL.txt`

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.1.0 | `v1.1.0-案例规格优先/` | 158087 | 待出分 | — | 单一令牌源驱动全系列；角色定形定色；产出回读核验；案例声明值整体替换默认值（画布/线宽/字号/字体）；`extend` 复用已有令牌 |

## 验证（本会话，真实两臂）

三个真实案例、公开 KEGG 数据，两个真实 sub-agent 并行：一个加载本 Skill（挂载 `/skills/weekly-skill`），一个不加载。产物用独立评测脚本评分，脚本不读本 Skill 的自检报告。

| 案例 | 加载 Skill | 基线 agent |
| --- | --- | --- |
| 三通路统一（136/120/106 节点） | 30/30 | 17/33 |
| 双流程 node-link | 23/23 | 16/22 |
| 已有 SVG 统一 | 20/20 | 17/20 |

差距集中在对象与素材（10/10 vs 3/10）和内容保真（7/7 vs 1/7）：基线标签逐字命中率只有 8.5%~11.5%，声明素材未逐项交代，无 PNG 预览。

## 本版修掉的缺陷（都是「自检全过但违背案例硬规格」）

用案例自己声明的数值复核产物时发现，16 项自检全过但：

- 声明 `canvas 1000x700` → 产出 `1304x913`（稠密自动放画布没看案例是否指定）
- 声明 `node_width/edge_width 1.0` → 产出 `1.2/1.4`（样式解析根本没读 `stroke`）
- 声明 `node: 9` → 产出含案例未允许的 `7.5/11`（默认阶梯被并排合并）
- 声明 `font.family: DejaVu Serif` → 产出 `DejaVu Serif, Times New Roman, serif`（散文线索覆盖显式值）

已改为声明值整体替换默认值、散文线索只补空位，并新增第 16 项自检 `delivery.canvas_matches_case`。教训：一致性检查不等于符合性检查。

<!-- platform-verbatim attempt=158087 -->
提交时间（北京时间）：2026-12-12 21:48
提交时状态：`status: submitted`，`scoringState.state: queued`，`scoringState.scoreIsFinal: false`。未出分；排队接口的 `score: 0.0` 是占位，不是成绩。
包：`--outputs build/outputs_v110`（11 个纯文本文件、113.5 KB），bundle_sha256 `94da0ec7711b2a9fa23c53513ffb6fbcdb9a20b7430bdc5f4c96e0c2095b25ac`，bundle_bytes 1334719。
配额：`contest-rounds-v5-20261203-bohr-dec-5`，limit 5，used 1，refused false。
<!-- /platform-verbatim attempt=158087 -->

