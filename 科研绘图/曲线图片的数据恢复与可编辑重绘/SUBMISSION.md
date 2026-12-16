# 曲线图片的数据恢复与可编辑重绘

- 赛道：科研绘图
- 挑战 ID：`challenge-c429b75d`
- 题目链接：https://play.bohrium.com/challenge/challenge-c429b75d
- 作品链接（方向 A）：https://github.com/Austin071031/Bohrium-Competition-P5/tree/main/科研绘图/曲线图片的数据恢复与可编辑重绘/v1.0.0-数据计量恢复
- 作品链接（方向 B）：https://github.com/Austin071031/Bohrium-Competition-P5/tree/main/科研绘图/曲线图片的数据恢复与可编辑重绘/v1.0.0-渲染契约重绘

## 题目要点（取自题面 task.md / challenge.json content）

- 输入：PNG/JPG 二维折线/竖棒曲线图 + meta.json（刻度、轴类型、轴名称、系列名/颜色/图表类型）；运行时固定 CLI `digitize.py <图片> <meta.json> <输出目录>`。横轴线性，纵轴线性/对数/按坐标框高度比例。
- 产物：data.csv（表头固定 series,x,y）、可编辑 figure.svg（文字可编辑、数据为真实矢量，严禁嵌入原位图冒充矢量）、统一 result.json（case_id + output_contract，诚实 partial）。
- 评分维度：系列分清+像素→值标定正确；data.csv 合理反映原图数值与形状；重绘坐标/刻度/轴名/颜色/图例与原图和 meta 对应；SVG 文字与数据对象真正可编辑。
- 包根必交 SUBMISSION.md（好任务/好作品/好效果）；只收 UTF-8 文本；≤50 文件、单文件 ≤500KB、总计 ≤2MB；不得含凭证。
- 公开情报：官方数据集仅随包提供 public-manifest，无官方测试图；本地验证全部使用标注为合成的自备样例，不编造基准分数。

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-数据计量恢复 | `v1.0.0-数据计量恢复/` | 163894 | scored（已出分，scoreIsFinal=true） | 0 | 方向 A·上游数据真实性：框边缘=轴极限主标定+刻度验证（线性/对数/比例轴）、颜色分离系列、亚像素提取、逐点不确定度、重投影保真度核验；selftest 74/74 |
| v1.0.0-渲染契约重绘 | `v1.0.0-渲染契约重绘/` | 163895 | scored（已出分，scoreIsFinal=true） | 0 | 方向 B·下游渲染工程：meta→渲染契约→结构化可编辑 SVG→编辑性/风格/数据↔矢量往返审计闸门（篡改必拒）；selftest 101/101 |

两个方向相互独立、零共享文件（逐文件 sha256 交集为空）：A 的重心是「每个恢复值的计量证据与不确定度」，B 的重心是「可编辑性与渲染契约的客观审计」；脚本模块、references、合成示例（不同几何/数据/配色）均不重叠。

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
| rank | 27 |
| 上一名差距 | 0（第 26 名 Kevin，score 0.0，attempts 3） |
| 下一名差距 | 0（第 28 名 henry，score 0.0，attempts 2） |
| 查询时间（北京时间） | 2026-12-16 15:29 |

## 提交事实（2026-12-15 北京时间）

| 项 | 方向 A | 方向 B |
| --- | --- | --- |
| Attempt | 163894 | 163895 |
| bundle sha256 | 66f213cbe6913c8b8651c96c6b2026e29eef3d42ec8d0227deaf5258809626c9 | e4c4b280b6b9d9c81b698ee969f965007c55d2c6c66853b92c82aa9147dac23e |
| bundle bytes | 482,866 | 481,947 |
| 技能载荷 | 20 文件 / 83,366 B | 20 文件 / 69,916 B |
| trace | 本会话真实 DSH trace，validate 通过，native_trace 恰好一份 | 同左 |
| 查询命令 | `playground status --attempt-id 163894 --json` | `playground status --attempt-id 163895 --json` |

GitHub 附加分：仓库已公开（两个版本目录匿名 API/页面 200），两包根均含 GITHUB_URL.txt 指向各自版本目录。官方数据集仅随包提供 public-manifest，无官方测试图；本地证据全部来自标注为合成的自备样例。
