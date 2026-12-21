# 曲线图片的数据恢复与可编辑重绘

- 赛道：科研绘图
- 挑战 ID：`challenge-c429b75d`
- 题目链接：https://play.bohrium.com/challenge/challenge-c429b75d
- 作品链接（方向 A，v1.0.0）：https://github.com/Austin071031/Bohrium-Competition-P5/tree/main/科研绘图/曲线图片的数据恢复与可编辑重绘/v1.0.0-数据计量恢复
- 作品链接（方向 B，v1.0.0）：https://github.com/Austin071031/Bohrium-Competition-P5/tree/main/科研绘图/曲线图片的数据恢复与可编辑重绘/v1.0.0-渲染契约重绘
- 作品链接（方向 A，v1.1.0）：https://github.com/Austin071031/Bohrium-Competition-P5/tree/main/科研绘图/曲线图片的数据恢复与可编辑重绘/v1.1.0-数据计量恢复
- 作品链接（方向 B，v1.1.0）：https://github.com/Austin071031/Bohrium-Competition-P5/tree/main/科研绘图/曲线图片的数据恢复与可编辑重绘/v1.1.0-渲染契约重绘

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
| v1.1.0-数据计量恢复 | `v1.1.0-数据计量恢复/` | 168477 | scored（已出分，scoreIsFinal=true） | 0 | 方向 A·修复真实图根因：中性 ink 长游程边框、颜色 alpha+白→色残差、黑灰紧核心、legend swatch+文字、无 range/开放边框/log/fraction/内向刻度/竖棒/JPG；case_id+顶层契约；固定入口 digitize.py；本地 22/22、selftest 114/114 |
| v1.1.0-渲染契约重绘 | `v1.1.0-渲染契约重绘/` | 168479 | scored（已出分，scoreIsFinal=true） | 0 | 方向 B·在同样稳健测量上新增 render_contract.json + 独立 E/S/R SVG 审计（editability/style/几何→数据往返）；失败降级 partial；固定入口 digitize.py（转发 recover.py）；本地 22/22 audit pass、selftest 163/163 |

**B 初版说明**：168478 是 v1.1.0 B 的初次提交（包根只有 `recover.py`，缺题面固定的 `digitize.py` 入口）。发现后已用同版修复包重交为 **168479**（新增 `digitize.py` 固定入口并同步文档/自检）。**最终 168478 与 168479 均 scored 0（已出分，scoreIsFinal=true）**，固定入口修复未改变分数。账号该题额度已用 5/5。

两个方向相互独立、零共享文件（v1.1.0 逐文件 sha256 交集为空）：A 的重心是「每个恢复值的计量证据与不确定度」，B 的重心是「可编辑性与渲染契约的客观审计」；脚本模块、references、合成示例均不重叠。

## v1.1.0 修复要点（针对 v1.0.0 的 0 分根因）

- 轴掩膜不再吞黑色/灰色数据线：框/刻度只用中性深色 ink；数据用颜色 alpha + 白→色残差；黑/灰系列用紧核心 + 深色边缘抑制。
- 图内 legend swatch 不再被当数据：小横条/矩形 + 文字证据识别 legend（含单字母标签），按 swatch 面积优先，移除后再跟踪。
- 开放边框/无 range/log/fraction/内向刻度/次刻度/宽 limits/隐藏边缘刻度/分组·对数·负基线竖棒/JPG/marker/虚线 均可处理。
- 输出契约：优先读 case.json 的 case_id/output_contract；result.json **每个契约字段在顶层**保留声明值（相对路径），同时保留嵌套 output_contract。
- SKILL.md 第一条命令直接可跑：`SKILL=/skills/weekly-skill; [ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"; python3 "$SKILL/digitize.py"`。
- 打包卫生：无 results/、无 logs/、无占位 src/reproduce.py、无二进制/缓存；native_trace 恰好一份；真实 src/reproduce.py wrapper 已实际运行验证。
- B 额外：render_contract.json + audit.json（E 编辑性 / S 风格 / R 几何→数据往返），audit 失败自动降级 partial。

## 本地证据（全部为标注为合成的自备样例，不是官方隐藏题分数）

- 22 个 Matplotlib 风格合成回归：A 22/22 通过，最坏 series NRMSE 0.00559（约 0.56% 轴跨度）；SVG 审计 22/22 通过。
- 7 个 Pillow 合成示例：A selftest 114/114 通过，最坏 NRMSE 0.0114。
- B：22/22 通过，audit verdict pass 22/22、0 issue；最坏 roundtrip nrmse 5.84e-6；Pillow audit selftest 163/163 通过，最坏 NRMSE 0.0114。
- 详见各版本 `references/VALIDATION.md` / `SUBMISSION.md`。未把本地测试当作官方隐藏题分数。

## 榜单

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 5（旧版 2 + v1.1.0 3） |
| evaluation_error 次数 | 0 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 0 |
| 最高终分 | 0 |
| 榜单分 | 0.0 |
| rank | 46 |
| 上一名差距 | 0（第 45 名 Kevin，score 0.0，attempts 3） |
| 下一名差距 | 0（第 47 名 henry，score 0.0，attempts 2） |
| 查询时间（北京时间） | 2026-12-21 09:01 |

当前单题榜前三：1 施云翔 100.0；2 比尔摩斯 83.3；3 张家鑫 66.7。本账号三次 v1.1.0 attempt（168477、168478、168479）均 scored 0、scoreIsFinal=true，未进入前三；该题提交额度已用 5/5，无法再提交。

## 提交事实（2026-12-15 北京时间）

| 项 | 方向 A | 方向 B |
| --- | --- | --- |
| Attempt | 163894 | 163895 |
| bundle sha256 | 66f213cbe6913c8b8651c96c6b2026e29eef3d42ec8d0227deaf5258809626c9 | e4c4b280b6b9d9c81b698ee969f965007c55d2c6c66853b92c82aa9147dac23e |
| bundle bytes | 482,866 | 481,947 |
| 技能载荷 | 20 文件 / 83,366 B | 20 文件 / 69,916 B |
| trace | 本会话真实 DSH trace，validate 通过，native_trace 恰好一份 | 同左 |
| 查询命令 | `playground status --attempt-id 163894 --json` | `playground status --attempt-id 163895 --json` |

## 提交事实（2026-12-18 北京时间）

| 项 | A v1.1.0（168477） | B 初版（168478） | B 修复版（168479） |
| --- | --- | --- | --- |
| 入口 | `digitize.py` | `recover.py`（缺固定入口） | `digitize.py` → `recover.py` |
| bundle sha256 | 2a7979b55c08f52949d971b776ed264a4644f865bb6b455ecbe088fa2c73e87d | 573b19d8a2b8cbd2c2da8ddb42c2a4bdd1824fa258d39557780f9a3e5e20e790 | 9a24b6d8213588cf8273592cd221c3f57f078ca81aea965906aa1f9f63be9cb0 |
| bundle bytes | 1,424,037 | 1,435,415 | 1,486,155 |
| 技能载荷 | 22 文件 / 160,430 B | 24 文件 / 177,771 B | 25 文件 / 178,662 B |
| trace | 当前会话 d1cae898 真实 DSH trace，validate 通过，756 usable events | 同左，768 usable events | 同左，809 usable events |
| 状态 | scored 0（已出分，scoreIsFinal=true） | scored 0（已出分，scoreIsFinal=true） | scored 0（已出分，scoreIsFinal=true） |
| 查询命令 | `playground status --attempt-id 168477 --json` | `playground status --attempt-id 168478 --json` | `playground status --attempt-id 168479 --json` |

## 最终结果（2026-12-21 09:01 北京时间查询）

- 168477（A v1.1.0）、168478（B 初版）、168479（B 修复版）全部 **scored 0**，`scoreIsFinal=true`，`outcome=failed`，`harbor_reward=0`；三轮均未进入前三。
- 平台 `scoringDetails.summary` 三次一致："Received and graded in full. The grader did not find a complete, genuinely-derived solution — have your agent work the problem through and verify its result before resubmitting." 没有更细的失败样例/日志；`resultsJson` 只有 `harbor_status=scored`、`score_percent=0` 等汇总。
- 本账号该题提交额度 **5/5 已用尽**（旧版 2 + 新版 3）；无法继续用提交验证新假设。当前 rank **46**，score **0.0**；前三仍为 100.0 / 83.3 / 66.7。
- 已做的修复是真实的：v1.1.0 在本地 22 个 Matplotlib 风格合成回归、7 个 Pillow 合成示例、A 114/114 与 B 163/163 自检均通过，并修复了上一轮查到的黑/灰轴掩膜、legend swatch、开放边框、契约层级等根因；但**隐藏评测没有因此提分**。在没有失败样例、详细评分或新额度的情况下，只能如实记录为未达成目标，不能把本地证据当作提分成功。

GitHub 附加分：仓库已公开，v1.1.0 两个版本目录匿名页面/API 200；两包根均含 GITHUB_URL.txt 指向各自版本目录。官方数据集仅随包提供 public-manifest，无官方测试图；本地证据全部来自标注为合成的自备样例。
