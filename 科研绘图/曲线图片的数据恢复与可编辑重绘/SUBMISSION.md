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
| v1.0.0-数据计量恢复 | `v1.0.0-数据计量恢复/` | 待提交 | 待提交 | 待出分 | 方向 A·上游数据真实性：框边缘=轴极限主标定+刻度验证（线性/对数/比例轴）、颜色分离系列、亚像素提取、逐点不确定度、重投影保真度核验；selftest 74/74 |
| v1.0.0-渲染契约重绘 | `v1.0.0-渲染契约重绘/` | 待提交 | 待提交 | 待出分 | 方向 B·下游渲染工程：meta→渲染契约→结构化可编辑 SVG→编辑性/风格/数据↔矢量往返审计闸门（篡改必拒）；selftest 101/101 |

两个方向相互独立、零共享文件（逐文件 sha256 交集为空）：A 的重心是「每个恢复值的计量证据与不确定度」，B 的重心是「可编辑性与渲染契约的客观审计」；脚本模块、references、合成示例（不同几何/数据/配色）均不重叠。
