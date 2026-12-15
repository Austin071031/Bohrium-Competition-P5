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
| v1.0.0-数据真值审计 | `v1.0.0-数据真值审计/` | 待提交 | 待提交 | — | 方向 A·上游数据真实性：data.json 编译期望台账（逐事实 JSON pointer），期望→图稿逐槽绑定裁决，仅 mismatch 做最小文本/属性拼接；鲁棒轴标定；保全哈希对账；selftest 23/23 |
| v1.0.0-渲染保全修复 | `v1.0.0-渲染保全修复/` | 待提交 | 待提交 | — | 方向 B·下游渲染工程：文档清点+角色核验→字节级订单拼接→保全证明→导出五闸门（解码/宽高比/重跑确定性/曲线轨迹/图例色块）→订单↔差异 1:1 对账；selftest 33/33（含空白 PNG 篡改必拒） |

两个方向相互独立、零共享文件（逐文件 sha256 交集为空）：A 的重心是「每项修改的数据引证与裁决」，B 的重心是「最小侵入的保全证明与导出一致性测量」；脚本模块、references、示例材料（TiO2 双栏 vs LiFePO4 单栏堆叠）、台账结构均不重叠。
