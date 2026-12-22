# v1.0.0-初版

## 好任务

**适用对象与场景**：科研插图里的一次局部改动——换一个对象的颜色、材质或形状，或把一个素材换掉——并且案例同时圈定了保护范围与"这一轮基于哪一版"。真实场景就是论文返修：审稿人只要求改一处，其它已经定稿的部分不能跟着漂；而修改往往分几轮，第二轮必须基于第一轮的结果，而不是目录里最新的文件。

**典型输入**：`/input/case.json` 给出底图版本、目标对象或区域、修改内容（颜色 / 材质 / 形状 / 替换素材）、保护范围；`task.md` 用人话重复一遍；`materials/` 放底图（SVG 为主，也接受位图）与可选的替换素材。多轮案例把这些写成 `rounds`，每轮各自声明 base。

**期望产出**：只含本轮改动的可编辑图稿 `edited.svg`、逐条改动记录 `edit_log.json`、版本账本 `version_ledger.json`、前后并置对照 `comparison.svg`，以及含 `case_id` 并满足案例 `output_contract` 的 `result.json`。

**明确不处理**：成组文字与中英双语版式（题面划给 G04）、整图风格统一或版面重排（G01/G02）、从位图 OCR 恢复文字、以及任何形式的"把原图没有的实验细节补画回来"。

**为什么值得做**：题面第一段就是这件事的真实成本——改一处，别处跟着变；改几轮，选错底图，前面的活白丢。难的不是"改"，而是**证明没改到别处**和**记住改到第几版**。把这两件事做成结构性的（文本级补丁 + 版本账本 + 哈希锚定），局部修改才可复现、可交付、可追责。

## 好作品

**入口与分工**：`SKILL.md` 只写判断规则与边界；`scripts/run.py` 是唯一执行管线（纯标准库，约 700 行）；`references/predicates.md` 是 22 条可逐条核对的判据，也是人工改稿时的清单；`examples/minimal/` 是一轮可复跑自检。

**一条命令**：`python3 scripts/run.py` 完成 读案例 → 解析底图 → 解析掩膜 → 打补丁 → 独立核验 → 记账本 → 出对照 → 预填契约。

**六条主要判断规则**：

1. **只重写目标元素的起始标签。** 底图以文本保存，补丁是字符串手术；目标之外的每个字节原样带走。整篇重新序列化会得到"看起来一样"的文件，但 `70` 变 `70.0`、`'` 变 `"`、`/ >` 变 `/>`，正好踩中第二维。
2. **底图必须解析得到。** 指定的版本要唯一命中账本或文件，且 sha256 与账本一致；解析不到或有歧义就 `blocked` 并列出候选，绝不取最新文件。这是题面点名的失败场景。
3. **掩膜先解析、先播报。** 对象列表、bbox/多边形区域、"除某对象外其余全部"归一成同一结构；掩膜为空或目标落在保护区内直接停。
4. **只改点名的属性。** 改 `fill` 不会连带改 `stroke`；新增描边宽度从同层同类元素采样，避免出现孤立的描边风格。
5. **核验独立读回。** 另一个解析器从零读产物与底图，比对元素集合、画布、非目标元素原文、文本节点和目标属性。`success` 只在全部通过时给出。
6. **账本是下一轮的信任来源。** 每轮记底图与产物 sha256；后面轮次据此证明自己确实从已确认版本出发。

**如何复用到新案例**：把新案例放进新目录、跑同一条命令即可。字段按别名读（`base`/`base_version`/`parent`、`target`/`objects`/`element`、`color`/`fill`/`set`、`protected`/`keep`/`must_not_change`），单轮与多轮同一套代码。

## 好效果

**验证方法**：双臂对照，均为真实 sub-agent 实跑，不是模拟。A 臂的 agent 只拿到 Skill 目录与案例输入，按 `SKILL.md` 跑 `scripts/run.py`；B 臂是一个"称职但不加载 Skill"的 agent——同样的案例输入、同样能用 Python，但不被告知任何关于"其余字节不许变 / 要有账本 / 要有前后对照"的规则。两支臂的产物由同一个独立判分脚本打分，该脚本只读案例输入与产物文件，不读 Skill 的自检报告，也不与 `run.py` 共享任何代码。

**验证材料**：两个案例，按题面描述的真实情形构造，底图写成矢量编辑器的真实输出（单引号属性、一个坐标写成 `450.0`、自闭合前带空格、带 `<defs>` 与箭头 marker）。

- **case-01（单轮，双目标 + 干扰底图）**：八节点 MAPK 通路图。目标一个按 id（`erk`）、一个只能按文本标签（`Proliferation`）定位；保护 `egfr`、`GRB2` 与背景。`materials/` 里另放一个修改时间更新、名字更像"下一版"的 `mapk_v2.svg` 作为干扰项。
- **case-02（四轮，含跳版）**：第 1 轮把 ATM 改色，第 2 轮给 TP53 加红描边，第 3 轮基于 **v1（不是 v2）** 把 Cell cycle 改成圆角矩形，第 4 轮基于 v3 把 CDK2 改色。既要求继承本分支已确认的改动，又要求第 3 轮不得带上第 2 轮的红描边。

**结果**（独立脚本，四个维度各判一格）：

| 案例 | 臂 | D1 指定部分改好 | D2 保护与其余原样 | D3 前几轮已确认 | D4 交付与契约 | 计分 |
| --- | --- | --- | --- | --- | --- | --- |
| case-01 | 加载 Skill | 通过 | 通过 | 通过 | 通过 | 4/4 |
| case-01 | 基线 | 通过 | 通过 | 通过 | 通过 | 4/4 |
| case-02 | 加载 Skill | 通过 | 通过 | 通过 | 通过 | **4/4** |
| case-02 | 基线 | 通过 | **未通过**（五个 `<text>` 被整块重排到所有 `<rect>` 之后，未改动元素顺序变了） | 通过 | 通过 | 3/4 |

**诚实的结论**：单轮案例两支臂打平——基线 agent 这次做得很认真（选对 v0 而非干扰项、逐字节等价、自建账本、自出对照、还做了渲染级像素抽检），四维全过。**Skill 的优势只在多轮链上出现**：基线用 Python 重建整份 XML 再交给序列化器输出，五个 `<text>` 标签被搬到所有 `<rect>` 之后——未改动元素的文档顺序变了，D2 立刻破；而且它的账本是人工描述式的，跨轮复用要重新拼装，不像 Skill 那样一轮一条记录、哈希自动累加。

**D2 判定口径**：坐标和颜色按「值等价」比较，`450.0` 与 `450`、`#abcdef` 与 `#ABCDEF` 是同一个值，不算改动。能算 D2 失败的只有结构性证据：元素丢失、属性键增减、取值实质改变、文档顺序变化。

这与题面的失败模式吻合：单轮"改一处"本身不难，难在**多轮里证明没改到别处、且从对的那版出发**。所以本版本的定位应表述为"在多轮连续修改上更稳"，而不是"全面优于基线"。

**判分器自身的一次修正（必须先说）**：第一版判分脚本按字段名判定 D3/D4（要求 `output_sha256`、要求契约字段出现在 `output_contract` 下），把基线合格的自定义账本与 `outputs.figure.file` 结构误判为失败，得出"4/4 vs 2/4""4/4 vs 1/4"的结论。题面只要求"`result.json` 含 `case_id` 且满足 `output_contract` 全部字段"，并未规定命名与嵌套。改为按**证据**判定（版本有哈希、parent 链与案例声明一致、契约点名的文件存在且被 `result.json` 引用）后，真实分数如上表。这条错误差点变成一次虚报，记在此处。

**验证中发现并修掉的真缺陷**（都是改实现，不是放宽检查）：

1. 核验把"含目标子元素的容器"也记成被改动，一次正确的改色被判失败——改为只比元素自身的起始标签与叶子原文。
2. 形状替换被当成"元素集合变了"——改为：声明了形状变更时，目标元素的标签允许变化，其余元素仍须逐个相同。
3. 文本标签定位命中了 `<svg>` 根而不是它所属的图元——改为取该文本之前最近的一个图形元素。
4. `round`（单数）写成对象时读不到轮次——补齐别名。
5. 保护集写 `background` 时把整张图的图元全拉进保护集，导致目标被判"在保护区里"而中止——改为按画布尺寸识别背景矩形。
6. 颜色被强制小写，用户在案例里写 `#F6C7B0` 时产物与指令不一致——改为保留案例给的写法，仅比较时不区分大小写。
7. 改写属性时一律套双引号，把原本单引号的属性改成了双引号——虽然只发生在目标元素内部，仍违背"其余字节原样"的口径；改为沿用该属性原有的引号风格。
8. 对照图的背景写成 `width="100%%"`（格式化残渣），SVG 忽略该值——已修正为 `100%`；对照标题曾打印轮次字典，改为只打轮次号。

**另有一条是判分器的问题，不是 Skill 的**：第一版独立判分脚本按字段名判 D3/D4，把基线 agent 自建的账本（`sha256` 而非 `output_sha256`）与 `outputs.figure.file` 嵌套结构误判为失败，一度得出"4/4 vs 2/4""4/4 vs 1/4"。改为按证据判定后，真实结果是 case-01 平手、case-02 3/4 vs 4/4。这条已体现在上面的结果表里。

**仍会失败或有限制**：位图底图只做掩膜内像素修改与素材贴入，不做矢量化、不恢复文字；形状替换只能从 rect/circle/ellipse/diamond/triangle/hexagon/rounded 里选，任意自定义 path 不在范围内；旋转过的目标按包围盒换算，不保留旋转；文本标签重名时如实报歧义而不猜。脚本遇到位图底图不会改像素，只列出候选并带上 `versions.json`，由读取 Skill 的模型按点名版本改指定区域。

## v1.0.1

父版本 v1.0.0（attempt 158307，终分 97）的 SVG 路径未改。这一份只做两件事：公开链接，以及契约文件名不再被改写。

本地核对（示例，不进平台材料）：

- 守成：`examples/minimal` 父版本与本版输出逐文件相同，退出码 0，`status: success`。
- 失败夹具（合成，标注示例）：`output_contract.figure` 为 `{type, value: figure.png}`，输入只有 `current.png` 与 `reference.png` 和 `versions.json`。父版本退出码 2，写出 `edited.svg`，契约里留下整个对象。本版退出码 2，不写 `edited.svg`、不写假 PNG，`output_contract.figure` 为 `figure.png`，并列出两个位图候选和 `versions_json_present`，不选最新文件。

本次提交 attempt **175604**，北京时间 2026-12-22 09:29。`status: submitted`，`scoringState.state: queued`，`scoreIsFinal: false`。返回里的 `score: 0` 是排队占位，不是成绩。包 sha256 `2d0e4d1b60b8f2604fcd78b20ce34095b64d3e43e6678e09283ce13937ff2803`，23 个文件。查询：`playground status --attempt-id 175604 --json`。

## 平台结果（attempt 158307）

- 查询命令：`playground status --attempt-id 158307 --json`
- 状态：`status: scored`，`resultsJson.harbor_status: scored`，`scoringState.scoreIsFinal: true`，`scoringState.state: final`（已出分）
- 得分：**97 / 100**（`harbor_reward: 0.97`，`harbor_errors: 0`，`outcome: partial`）
- 提交时间：北京时间 2026-12-12 23:58（`createdAt 2026-12-12T15:58:13+00:00`）
- 出分时间：北京时间 2026-12-13 01:25（`updatedAt 2026-12-12T17:25:29+00:00`）
- 查询时间：2026-12-14 14:48（北京时间）

<!-- platform-verbatim attempt=158307 -->
- status：scored
- score：97
- resultsJson.harbor_status：scored；resultsJson.harbor_reward：0.97；resultsJson.harbor_score：97；harbor_errors：0
- scoringState.scoreIsFinal：true；scoringState.state：final；scoringState.scoreMax：100
- scoringDetails.summary：Received and graded in full. Strong submission.
- scoringDetails.source：harbor_worker；scoringDetails.total_score：97；trace_factor：1
- outcome：partial；modelTag：deepseek-v4.1-flash-1017；harness：dsh；execStatus：completed
- execLog：无
<!-- /platform-verbatim attempt=158307 -->
