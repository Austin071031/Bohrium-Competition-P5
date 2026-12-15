# XRD 图稿自查与修复

- 赛道：科研绘图
- 挑战 ID：`xrd-60bd1981`
- 题目链接：https://play.bohrium.com/challenge/xrd-60bd1981
- 作品链接（方向 A）：https://github.com/Austin071031/Bohrium-Competition-P5/tree/main/科研绘图/XRD%20图稿自查与修复/v1.0.0-数据真值审计
- 作品链接（方向 B）：https://github.com/Austin071031/Bohrium-Competition-P5/tree/main/科研绘图/XRD%20图稿自查与修复/v1.0.0-渲染保全修复

## 题目要点（只取自 `GET /api/challenges/xrd-60bd1981` 的 content）

- 输入：约定双面板模板 XRD 图稿包（figure.svg、figure.png、data.json、tools/svg2png.py）；运行时固定 CLI `fix_figure.py <图稿包目录> <输出目录>`。
- 产物：修复后 figure.svg、重导出 figure.png、逐项 issues.json、统一 result.json（case_id + output_contract，诚实 partial）。
- 评分维度：修复依据给定数据；问题找全修对且零误报误改；原本正确的曲线数据与数据位置完好保留；SVG 与重导出 PNG 一致；修复记录与实际改动相符。
- 包根必交 SUBMISSION.md（好任务/好作品/好效果）；只收 UTF-8 文本；≤50 文件、单文件 ≤500KB、总计 ≤2MB；不得含凭证。
- 公开情报：截至 2026-12-15，本题 69 次公开提交全部 0 分（讨论区 #199 怀疑 verifier/输入挂载）；同族 S05 已恢复出分。两方向仍按题面契约做到鲁棒自适应+诚实降级+产物必落盘。

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-数据真值审计 | `v1.0.0-数据真值审计/` | 163496 | scored / final（scoreIsFinal=true，harbor_status=scored） | 0（已出分） | 方向 A·上游数据真实性：data.json 编译期望台账（逐事实 JSON pointer），期望→图稿逐槽绑定裁决，仅 mismatch 做最小文本/属性拼接；鲁棒轴标定；保全哈希对账；selftest 23/23 |
| v1.0.0-渲染保全修复 | `v1.0.0-渲染保全修复/` | 163497 | scored / final（scoreIsFinal=true，harbor_status=scored） | 0（已出分） | 方向 B·下游渲染工程：文档清点+角色核验→字节级订单拼接→保全证明→导出五闸门（解码/宽高比/重跑确定性/曲线轨迹/图例色块）→订单↔差异 1:1 对账；selftest 33/33（含空白 PNG 篡改必拒） |

`v1.0.0-数据真值审计/` 与 `v1.0.0-渲染保全修复/` 的版本目录 `SUBMISSION.md` 表内未写 Attempt ID。按约定，唯一的对应关系是版本目录 `SUBMISSION.md` 表内的 Attempt ID，故 attempts 163496、163497 不写入任何版本目录，单独登记在 `提交登记说明.md` 待人工确认；本题最高终分 0，取自这两条已出分记录。

两个方向相互独立、零共享文件（逐文件 sha256 交集为空）：A 的重心是「每项修改的数据引证与裁决」，B 的重心是「最小侵入的保全证明与导出一致性测量」；脚本模块、references、示例材料（TiO2 双栏 vs LiFePO4 单栏堆叠）、台账结构均不重叠。

## 提交事实（2026-12-15 11:22–11:23 北京时间）

| 项 | 方向 A | 方向 B |
| --- | --- | --- |
| Attempt | 163496 | 163497 |
| bundle sha256 | d39b8d1df6d93c5516aa36132f4ca7fd58f1ecbf360ef41e3463dfc8a722cc36 | c3e3ee770add1f7538efa43981fa6bcb906ae3d074fc262e1beba5e6ba0f9b4e |
| bundle bytes | 691,716 | 694,161 |
| 技能载荷 | 24 文件 / 224,133 B | 25 文件 / 210,535 B |
| trace | 本会话真实 DSH trace，validate 通过，native_trace 恰好一份 | 同左 |
| 额度 | used 1/5 | used 2/5 |
| 查询命令 | `playground status --attempt-id 163496 --json` | `playground status --attempt-id 163497 --json` |

GitHub 附加分：仓库已按要求公开（匿名 API 200、两个版本目录匿名 200），两包根均含 GITHUB_URL.txt 指向各自版本目录。

## 榜单

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 2 |
| evaluation_error 次数 | 0 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 0 |
| 最高终分 | 0 |
| 榜单分 | 0.0 |
| rank | 18 |
| 上一名差距 | 0（rank 17 Kevin，attempts 4，score 0.0） |
| 下一名差距 | 0（rank 19 张成威，attempts 3，score 0.0） |
| 查询时间（北京时间） | 2026-12-15 16:06 |
