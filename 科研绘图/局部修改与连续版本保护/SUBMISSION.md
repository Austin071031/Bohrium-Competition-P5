# 局部修改与连续版本保护

- 赛道：科研绘图
- 挑战 ID：`challenge-0000dcf9`
- 题目链接：https://play.bohrium.com/challenge/challenge-0000dcf9

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-初版 | `v1.0.0-初版/` | 158307 | 已出分（scored / final） | 97 | 文本级最小补丁只改目标图元，哈希锚定版本账本保证多轮继承 |
| v1.0.1-公开链接 | `v1.0.1-公开链接/` | 175604 | 已提交（排队中） | 待出分 | 公开链接；契约 `{value}` 文件名不再改写成 edited.svg |

## 提交记录

### v1.0.0-初版（attempt 158307）

- 提交时间：北京时间 2026-12-12 23:58
- 包：`outputs/SKILL.md`（单落点），9 文件 / 64,447 字节；bundle 31 条目 / 235,171 字节，sha256 `69d99b55c56e0ab4a17f51a25560666ff1a1913413ed8e62caaf83c4d7c72c2e`
- 包内无 png/pdf/二进制；`outputs/` 与 `results/` 各一份，`native_trace/trace_conv.jsonl` 恰好一份
- 账号：`austin0710@163.com`（a0516）
- 状态：`submitted` / `queued`，`scoreIsFinal: false`（返回里的 `score: 0` 是排队占位）
- **已出分（2026-12-14 回填）**：`status: scored`，`scoreIsFinal: true`，`state: final`，得分 **97 / 100**（`harbor_reward: 0.97`，`harbor_errors: 0`，`outcome: partial`）。出分时间北京时间 2026-12-13 01:25。
- 提交后自检又修了三处显示/引号问题（commit `9f38fec`）：属性沿用原有引号风格、对照图背景 `100%%` → `100%`、对照标题只打轮次号。这些属于产物观感与口径，不影响已提交包在本案例四维上的判定，**未重新提交**。
- **包内 `SUBMISSION.md` 的对照表已过时**：那份表写于判分器修正之前（记的是基线 2/4、1/4），与下文的真实结果不符。包已提交、字节不动（attempt 158307 的 sha256 保持 `69d99b5…`），**以本文件下方的表为准**。不为此重开一次提交。

**做了什么**：一条命令 `python3 scripts/run.py` 完成 读案例 → 解析底图 → 解析掩膜 → 文本级补丁 → 独立核验 → 追加账本 → 预填契约 → 出前后对照。

- 补丁只作用在目标元素的起始标签，其余字节原样搬运；不做 XML 重序列化，`450.0`、单引号、` />` 一律保持原样。
- 底图必须唯一解析（账本版本或同名文件），并核对 sha256；解析不到或有歧义即 `blocked` 并列出候选，不取"最新文件"。
- 掩膜三源归一：对象 id / `data-label` / 文本标签 / bbox 区域 / "除 X 外其余全部"；`background` 按画布尺寸识别。
- 四类改动：颜色、材质（pattern/gradient 引用）、形状（rect/circle/ellipse/diamond/triangle/hexagon/rounded）、素材替换（SVG 内联或位图 base64）。
- 核验独立读回 8 项：画布、元素数、元素集合、仅目标改动、目标确有改动、保护区未动、文本未变、目标属性落地。
- 契约预填：`output_contract` 字段填满，无实测值留 `null` 并记原因。

**验证**：四个真实 sub-agent 实跑，两案例两臂。独立判分脚本（只读案例输入与产物，不与 `run.py` 共享代码）。

| 案例 | 加载 Skill | 基线 agent |
| --- | --- | --- |
| case-01（单轮，双目标 + 干扰底图） | 4/4 | 4/4（平手） |
| case-02（四轮，含跳版 v1→v3） | **4/4** | 3/4 |

单轮案例打平——基线这次也选对了 v0、逐字节等价、自建账本与对照。Skill 的优势只出现在多轮链：基线用 Python 重建再由序列化器输出，五个 `<text>` 标签被整块搬到所有 `<rect>` 之后，未改动元素的文档顺序变了，D2 破。

**D2 判定口径**：坐标与颜色按「值等价」比较，`450.0` 与 `450`、`#abcdef` 与 `#ABCDEF` 视为同一值——这类差异对读者和渲染器无意义，不该算改动。真正算 D2 失败的证据是结构性的：未改动元素丢失/属性键增减/取值实质改变/文档顺序变化。

**自检中修掉的真缺陷**：含目标子元素的容器被误记为改动（改比叶子原文）；形状替换被误判为元素集合变化（声明形状时允许目标换标签）；文本标签定位命中 `<svg>` 根（改取最近图形元素）；`round` 单数对象读不到轮次（补别名）；保护集写 `background` 误把全图拉进保护集（按画布尺寸识别）；颜色被强制小写（保留原写法，仅比较忽略大小写）。

## 提交总表

| Attempt | 版本 | 状态 | 得分 |
| --- | --- | --- | --- |
| 158307 | v1.0.0-初版 | 已出分（scored / final） | 97 |
| 175604 | v1.0.1-公开链接 | 已提交（排队中） | 待出分 |

本题平台侧只有这一个 attempt（`playground attempt list --challenge-id challenge-0000dcf9 --limit 100 --json` 返回 1 条，`next_cursor: null`），且已写在该版本目录的 `SUBMISSION.md` 表内，无待人工确认的提交，因此本次未新建 `提交登记说明.md`。

## 榜单

- 已出分次数（含 0 分）：1
- evaluation_error 次数：0
- 预检失败次数：0
- 缺包次数：0
- 被取代次数：0
- 待出分次数：0
- 最高终分：97（v1.0.0-初版，attempt 158307）
- 榜单分：97.0
- rank：14（共 30 行）
- 上一名差距：3.0（rank 13，VanZ-Y，attempts 1，score 100.0）
- 下一名差距：3.0（rank 15，成居宝，attempts 1，score 94.0）
- 查询时间：2026-12-14 14:48（北京时间）

接口：`GET https://play.bohrium.com/api/leaderboard?challenge_id=challenge-0000dcf9`（单题榜，30 行）。账号 `a0516`（A0516）在该榜 rank 14，score 97.0，与本题最高终分 97 一致。榜单接口未返回 `github_reason: not_found`；本期参数为「不领 GitHub 附加分」，仓库保持私有，未领这 5 分，也不据此重交。

<!-- platform-verbatim attempt=158307 -->
- status：scored
- score：97
- resultsJson.harbor_status：scored；resultsJson.harbor_reward：0.97；resultsJson.harbor_score：97；harbor_errors：0
- scoringState.scoreIsFinal：true；scoringState.state：final；scoringState.scoreMax：100
- scoringDetails.summary：Received and graded in full. Strong submission.
- outcome：partial；modelTag：deepseek-v4.1-flash-1017；harness：dsh；execStatus：completed
- execLog：无
<!-- /platform-verbatim attempt=158307 -->

## 备注

- 本题提交包只收文本类文件；运行产物可含二进制，但不入包。
- 参数「领取GitHub附加分：否」→ 不放 `GITHUB_URL.txt`。
- 公开数据集 `case-G03R02-input` 因缺 Bohrium SSO 会话拉不下来，字段结构按"全别名读 + 未知字段不崩 + fail-closed"设计。
