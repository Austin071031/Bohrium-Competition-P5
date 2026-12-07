# v1.4.0-复刻修复

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `challenge-9562cc8d` |
| 赛道 / 题目 | 科研数据分析 / 科研数据可视化 |
| Attempt ID | **149793** |
| 状态 | 已出分（`status=scored`，`resultsJson.harbor_status=scored`，`scoringState.state=final`，`scoreIsFinal=true`）；`outcome=partial` |
| 得分 | 72.6667 |
| 出分时间 | 2026-12-07 18:13（北京时间；平台 `updatedAt=2026-12-07T10:13:58+00:00` 换算） |
| 查询命令 | `playground status --attempt-id 149793 --json` |
| 提交时间 | 2026-12-07 17:31（北京时间；平台 `admitted_at=2026-12-07T09:31:23Z`） |
| bundle | `final-v140.zip`，1 000 405 字节，sha256 `3a888278bad9661cea979ae19e260dd28af5321de074ba739896d20899a741c5`（本机与平台回执一致） |
| native_trace | `native_trace/native_trace.jsonl` 恰好一份，sha256 `1e76798c4657c273c17b83ad7ce1c98e78001fda97b30d17b9ea61090c16daf3`，取自本会话 `session-5a6193be-7133-4e30-b928-cfa74568d1fe` |
| 模型 / harness | `--model deepseek-v4.1-flash-1017 --harness dsh`（本次会话真实标识） |
| 配额 | `limit=5 used=5 refused=false`（本题第 5 次、也是本期最后一次） |
| 父版本 | `v1.0.0-探针`（attempt **139268**，终分 **74.6667**） |
| 明确不是父本 | v1.1.0-增益补齐（140112，66）、v1.2.0-分组分面（140710，65.3333）、v1.3.0-图上标注（141403，66.3333） |
| 方向 | 先复刻题面公开的三个真实 UCI 案例 → 父本盲测出缺陷表 → 只修「按题面原句可判错、且不在禁用集」的项。**计算层与 v1.0.0 逐字节一致**，新价值全部落在可独立复算的核验产物、逐项完整的图注、可移植复跑与 agent 交付协议上。 |

## 一、父本与不继承声明

- 代码从 `v1.0.0-探针`（attempt 139268，终分 74.6667）整份复制；`frontmatter.name` 仍是 `scientific-data-visualization`；入口仍是 `python3 "$SKILL/scripts/run.py"`。
- **v1.1.0 的行为未进入**：无对数轴检测、无 Welch t / ANOVA、无任何显著性标记、不从 `task.md` 解析 mm/cm/in/单栏/双栏/期刊名改画布。
- **v1.2.0 的行为未进入**：不把整数类别改成 categorical（`select_chart()` 的 `cats` 判定完全未动）、不做多项测量分面、不做每成分分面散点、`analysis` 里没有 `encoding_check`、`quality_checks.json` 里没有任何箱线逐组核验字段（未改 `verify()`）。
- **v1.3.0 的行为未进入**：图上不写 `n=`、不写 `error bars: SD`、箱线刻度不带 n、字典「单位」键不回退（`label()` 未动）、散点图注 n 口径未改。
- 四版评语都是同一句 “Received and graded in full. Solid — refine for a more complete and rigorous solution.”，本份不据此决定改哪里；不写增益自证卡、不写分数、不写「高于基础 Agent」、不写「预计提 X 分」。
- 提交前已查 139268 / 140112 / 140710 / 141403 各一次 `playground status`：四者全部 `status=scored`、`resultsJson.harbor_status=scored`、`scoringState.scoreIsFinal=true`、`state=final`，无在途未终分；`playground attempt list --challenge-id challenge-9562cc8d --limit 100 --json` 单页返回 4 条且 `next_cursor` 为空，平台上没有第 5 个 attempt。

## 二、第一步：三个真实案例的本地复刻

题面公开写明三个案例是 UCI Concrete(1030)、Iris(150, bezdek 变体)、Wine(178) 的完整快照加真实 SQLite 库。用公开来源重建（平台隐藏副本未下载）：

| 复刻表 | 行 × 列 | 保真的关键点 |
| --- | --- | --- |
| `wine.data` | 178 × 14 | class 1/2/3（59/71/48）+ 13 个理化指标；**保留原始 `.28` 裸前导小数点写法** |
| `bezdekIris.data` | 150 × 5 | 分类名为 `Iris-setosa` / `Iris-versicolor` / `Iris-virginica`；无表头 |
| `Concrete_Data` | 1030 × 9 | 保留 UCI 原始列名（含 `Concrete compressive strength(MPa, megapascals) ` 的逗号与尾随空格） |

每份另做成真实 SQLite 库（`wine.sqlite`/`iris.sqlite`/`concrete.sqlite`，附一张非分析用的旁表），并建立列名变体：`class` / `Class` / `target`；`sepal length` / `sepal_length` / `SepalLengthCm`；`age` / `age_days` / `Age (day)`；`compressive_strength` / `strength_MPa` / UCI 原文名。任务措辞矩阵覆盖中/英、点名与不点名测量列、含与不含 `each`。复刻材料放开发目录 `build/dev-v140/`，全部标 EXAMPLE，不进提交包、不进期次仓库。

## 三、第二步：父本缺陷表（复刻格子 → 父本实际输出 → 按题面哪句原话判错 → 证据 → 处置）

盲测规模：复刻矩阵 48 格 + 重建历史夹具 8 格 + 仓库示例 2 格 + 边界夹具 8 格 = **66 格，父本退出码全 0**。

| # | 复刻格子 | 父本实际输出 | 判错依据（题面原话） | 证据 | 处置 |
| --- | --- | --- | --- | --- | --- |
| D1 | `example-wine-*` 全部 12 格（原始 `.28` 写法） | 每格 11 条 `coercion_failure`；`flavanoids`/`nonflavanoid phenols`/`hue` 被判为 `categorical`；`example-wine-uci-lower-w-en-plain` → `chart=bar`、`x=nonflavanoid phenols`、`y=proline`，`plotted_series` 的组名字面量是 `.28` / `.26` / `.3` / `.24` … | 「评价图上的数值、坐标轴类型与刻度、单位、图例与系列对应、误差线含义、显著性标记与色标范围是否与源数据一致」；「完成标准：结果与数据字典、规则和任务一致」 | `out-parent/example-wine-uci-lower-w-en-plain/result.json` → `analysis.classification.columns`（`nonflavanoid phenols: categorical, uniq=39`）、`analysis.plotted_series[0].name == ".28"`、`exceptions` 的 `coercion_failure` | **不改**。修 `to_float` 会改变全部 12 个 wine 格子的 `chart/x/y/series`，直接违反本次选图回归纪律。规则本身如实公开在 `element_manifest.json.cleaning_rule.numeric_parser` 与 README 的已知限制里。 |
| D2 | `example-iris-kaggle-cm-i-en-named`；`example-iris-species-under-i-*`（4 格）；`example-wine-class-upper-w-en-plain`；`example-wine-target-under-w-en-plain` | y 轴取到标签/标识列：`boxplot y=Id`、`boxplot/histogram y=species`、`bar y=Class`、`bar y=target` | 「图表类型与数据结构不匹配」；「完成标准：结果与数据字典、规则和任务一致」 | `out-parent/_summary.json` 对应格子的 `y` 字段 | **不改**。同因：改 `nums[0]` 回退或 `target in nums` 判定会改变这些格子的 `chart/x/y/series`。 |
| D3 | `example-wine-sqlite-*-w-en-plain`（同一措辞在三套列名下结果不一致） | SQLite 变体 → `histogram y=proline`（完全不体现「三个品种的比较」）；另两套列名同样措辞 → `bar` | 「把无序分类的比较画成饼图」同类：图型与任务目的不一致 | `out-parent/_summary.json` 三格 `chart` 对比 | **禁用集，不改**。把整数类别改成分组轴正是 v1.2.0（140710，65.3333）的行为；本次回归亦明确要求整数 `class` 被父本画成直方图的格子必须仍是直方图。 |
| D4 | 全部柱图格（如 `dev-v130-bar-two-group`） | 图注写 “group n is written above each bar”，但 v1.0.0 图上并不写 n | 「结果完整性…图注」；「评价从源数据到成图的链条能否被他人独立复跑并逐元素核对」 | `out-dev-parent/dev-v130-bar-two-group/figure_caption.md` 第 4 行 vs `figures/figure_01.png` 无 `n=` 文本 | **已修（纯文本）**。改为写明 n 在图注与 `element_manifest.json` 中，本图坐标区内不写；**不采用** v1.3.0 的「图上写 n」。 |
| D5 | 全部折线格 | 图注写 “per-point n listed in the run log”，但 `run_log.jsonl` 只有 4 类事件、不含逐点 n | 同 D4 | `figure_caption.md` 的 `- Points:` 行 vs `run_log.jsonl` | **已修（纯文本 + 新产物）**。改为指向 `element_manifest.json`，该清单逐点记录 `n` 与均值。 |
| D6 | 全部柱/箱/直方图/堆叠柱格 | 固定图注行声称「series additionally separated by line style and marker」，这些图型并没有线型/标记通道 | 「结果完整性…图注」；色盲友好与灰度可辨配色的如实描述 | 父本 `figure_caption.md` 的固定 `- Encoding:` 行 | **已修（纯文本）**。按图型分述：折线/散点有线型与标记；柱/箱/直方图/堆叠柱只有位置与色相。 |
| D7 | `edge-utf16` | `chart=unsupported`、`status=partial`、`exceptions=['no_plottable_structure','short_row_padded']`，无任何图件 | 「评价在不同数据类型（宽表与长表、含缺失列、字段类型混杂、中文列名、日期时间）、不同数据规模和重复运行下能否持续产出可用图件」；「导出不可用…中文乱码」 | `out-edge-parent/edge-utf16/result.json` | **已修**。`sniff_text()` 依字节序标记识别 UTF-16（精确前缀匹配，非 UTF-16 文件不受影响）；该格现在 `status=success` 并正常出图。 |
| D8 | `edge-single-row` | 单行表 → `status=success`、`chart=line`，单点被当成趋势 | 「评价对缺失值、异常值、重复记录、**样本量不足**、类别过多、导出失败、字体缺失、权限不足等情况的识别与处置能力」；「完成标准：不静默修改或掩盖异常」 | `out-edge-parent/edge-single-row/result.json` | **已修**。进入图件的观测数 < 2 → `status=partial` + `insufficient_observations`。 |
| D9 | 全部格子 | 产出的 `reproduce.sh` 内嵌构建机绝对路径，换机即失效 | 「评价从源数据到成图的链条能否被他人独立复跑」；交付要求「其他人或 Agent 可按说明独立使用」 | 父本 `reproduce.sh` 内容 | **已修**。改为经 `$SKILL` / 已安装技能目录 / 脚本自身位置定位 `run.py`，目录由环境变量覆盖；找不到时退出码 2 并说明。 |
| D10 | 全部格子 | `plot_script.py` 重画的图与交付图不一致（生成的脚本是简化版，rcParams 与绘图调用都少于 `render()`） | 「保留原始值、规则、结果、图表/代码和质量检查」；「他人可复算，报告数字与结果一致」 | 父本 `write_plot_script()` 与 `render()` 的调用对比 | **已修**。生成的脚本与 `render()` 逐调用对应并内嵌选中字体；六种图型实测重画 PNG 摘要与管线产物相同。 |

**判定为「父本在此格无已知缺陷」的格子**（不硬凑）：

| 格子 | 父本行为 | 说明 |
| --- | --- | --- |
| `edge-empty-dir` | `partial`，退出码 0，`result.json` 仍写出 | 题面要求「材料缺失…要分别说明」，父本做对了 |
| `edge-plain-text`（TSV）、`edge-semicolon`、`edge-pipe` | `success`，正确识别分隔符 | — |
| 纯文本散文 | `partial` + `no_plottable_structure` | 诚实拒绝无源之图 |
| `bezdekIris` `Iris-` 前缀、`SepalLengthCm` 紧凑列名 | 正确处理 | — |
| `edge-sqlite-multi`（两库两表） | 按行数选分析表，正确 | — |
| 2048 / 重复行 / 缺失哨兵 / 非法日期 | 去重留行号、缺失计数、日期不猜测，正确 | — |

## 四、第三步：放行门槛逐条核对

每条修复同时满足四条门槛：

| 修复 | 1. 引题面原句 | 2. 不在禁用集 | 3. 无缺陷输入上输出不变 | 4. 有复刻证据 |
| --- | --- | --- | --- | --- |
| D4/D5/D6 图注补齐与纠错 | 见上表 | 是（纯文本；未采用 v1.3.0 的图上 n / `error bars: SD` / 单位键回退） | 是：48 + 8 + 2 格的 `chart/x/y/series`、`plotted_series`、`quality_checks.json`、PNG 与 SVG 文本层全部与父本相同 | 图注前后文本对比 |
| D7 UTF-16 | 见上表 | 是 | 是：BOM 精确前缀判定，非 UTF-16 文件解码路径不变 | `edge-utf16` 前后 `result.json` 对比 |
| D8 退化样本 → `partial` | 见上表 | 是 | 是：只有观测数 < 2 的输入触发；矩阵与仓库示例的 `status` 全部不变 | `edge-single-row` 前后 `result.json` 对比 |
| D9/D10 复跑与重画 | 见上表 | 是 | 是：`reproduce.sh` / `plot_script.py` 不参与选图与图件产物 | 重画 PNG 摘要逐个相同 |
| 新增 `element_manifest.json` + `verify_manifest.py` | 「他人可复算，报告数字与结果一致」；「评价从源数据到成图的链条能否被他人独立复跑并逐元素核对」 | 是：**只加产物**，`analysis` 键集与 `quality_checks.json` 字段集完全未动，`result.json` 仅在 `artifacts` 增加 `element_manifest` 键（只增不减） | 是：`chart/x/y/series`、`plotted_series`、图件全部不变 | 66 格全部生成清单；`verify_manifest.py` 逐格退出码 0，重算值与清单值 0 分歧 |

对候选方向的处置：**a（核验深化）采纳，但全部内容落在独立产物 `element_manifest.json`，`quality_checks.json` 与 `analysis` 一字未动**，以便与 v1.2.0 的 `analysis.encoding_check` / 箱线逐组核验字段清晰区分；**b（图注逐项补齐）采纳**；**c（SKILL.md Final answer protocol）采纳**；**d（生态贡献）采纳**；**e（健壮性）只采纳父本确实会 `partial` 的 UTF-16**，另把父本过度声称的单行表列为独立修复项。

## 五、选图回归（本机，全格一致才提交）

比较脚本 `build/dev-v140/compare.py` 逐格比对 `analysis.chart_selection` 的 `chart`/`x`/`y`/`series`、`analysis.plotted_series`、`quality_checks.json` 的检查项集与 pass/fail 数、`figures/figure_01.png` 原始字节摘要、`figure_01.svg` 的规范化文本层（剔除 matplotlib 每次运行随机生成的元素 id 与 `dc:date` 后比较）与 SVG `<text>` 元素序列，并断言 `analysis` 未新增键。

| 夹具域 | 格数 | 硬失败（选图/聚合/图件） |
| --- | --- | --- |
| 仓库 `examples/minimal`、`examples/sqlite_case` | 2 | 0 |
| 重建历史夹具 `dev-v120`（5）+ `dev-v130`（3） | 8 | 0 |
| 复刻矩阵 · CSV 列名变体 × 任务措辞 | 36 | 0 |
| 复刻矩阵 · 同一矩阵的 SQLite 库变体 | 12 | 0 |
| 边界夹具（空目录/纯文本/单行/UTF-16/分号/竖线/紧凑列名/多库多表 SQLite） | 8 | 0（`edge-utf16` 按 D7 是**有意**变化） |

- 三份折线输入的 `plotted_series`（y 值）与父本逐项相同；箱线/散点/直方图的逐元素数值同样相同。
- 整数 `class` 被父本画成直方图的格子（`dev-v120-int-class`、wine SQLite 族、iris `-en-each` 族）本份**仍是直方图**；含 `each mixture component` 被父本画成龄期折线的格子本份**仍是龄期折线**。
- 本份 `analysis` 中不存在 `axis_transforms`、`statistical_tests`、`export_spec`、`encoding_check`、`panels`、`not_drawn`；`result.json` 的 `artifacts` 比父本多 `element_manifest` 一个键，无减少。
- 唯一的有意差异：`edge-utf16`（父本不出图 → 本份出图）与 `edge-single-row`（父本 `success` → 本份 `partial`）；两者都不在题面点名的必查回归清单内，且都是对父本失败/过度声称的修复。

## 六、五个夹具域的退出码与核验结果

`build/dev-v140/verify_all.py` 对每个 v1.4.0 输出依次跑独立复核与重画：

| 夹具域 | 格数 | 管线退出码 | `verify_manifest.py` 退出码 | 重算值 / 分歧 | `plot_script.py` 退出码 | 重画与管线一致 |
| --- | --- | --- | --- | --- | --- | --- |
| 仓库示例（minimal、sqlite_case） | 2 | 全部 0 | 全部 0 | 82 / 0 | 全部 0 | 全部是 |
| 重建历史夹具 dev-v120 + dev-v130 | 8 | 全部 0 | 全部 0 | 全部 > 0 / 0 | 全部 0 | 全部是 |
| 复刻矩阵 CSV 变体 | 36 | 全部 0 | 全部 0 | 全部 > 0 / 0 | 全部 0 | 全部是 |
| 复刻矩阵 SQLite 变体 | 12 | 全部 0 | 全部 0 | 全部 > 0 / 0 | 全部 0 | 全部是 |
| 边界夹具 | 8 | 全部 0 | 7 格 0；`edge-empty-dir` 无产物（按设计无图无清单） | 0 分歧 | 7 格 0；`edge-empty-dir` 无脚本 | 7 格是 |

- 三个 UCI 复刻案例（Concrete / Iris / Wine，各含 CSV 与 SQLite 两种材料形态）全部生成 `element_manifest.json`，且清单里每个重算值都被独立脚本复核通过（分歧 0）。
- 边界：空输入目录 → 退出码 0、诚实 `partial`、不画无源之图；纯文本散文 → 退出码 0、`partial`；单行表 → 退出码 0、`partial` + `insufficient_observations`。

## 七、包与提交

- 落点按 v1.0.0：`outputs/SKILL.md` 在 `outputs/` 根上，只有一条，frontmatter `name` 仍是 `scientific-data-visualization`。
- 技能资源只含 UTF-8 文本；运行时的 png/pdf/svg 不进包。dry-run 后删掉 `results/` 与 `logs/`，换掉占位 `src/reproduce.py`、`Dockerfile`、`requirements.txt` 与 `independent_characterization_pending`，不交 dry-run 原包。
- `native_trace/native_trace.jsonl` 恰好一份，是本次会话的真实轨迹；`--model` 与 `--harness` 用本次会话的真实标识。
- 不写 `GITHUB_URL.txt`，仓库保持私有，不领 GitHub 公开链接 5 分。
- 提交：`playground submit --challenge-id challenge-9562cc8d --bundle <清洗后的 zip> --raw-messages <trace>`，**只提交了一次**（attempt 149793），未重跑、未打 `/score`、未轮询。提交命令与回执：

  ```text
  playground submit --challenge-id challenge-9562cc8d \
    --bundle final-v140.zip --raw-messages native_trace/native_trace.jsonl
  → status=submitted  attempt_id=149793
    bundle_sha256=3a888278bad9661cea979ae19e260dd28af5321de074ba739896d20899a741c5
    bundle_bytes=1000405   quota: limit=5 used=5 refused=false
  ```

- 包体：整包 31 个条目；技能资源 19 个 UTF-8 文本文件、187 204 字节、最大单文件 93 015 字节、无符号链接（目标 ≤25 文件 / ≤200 KB，硬上限 50 / 500 KB / 2 MB，均满足）。`outputs/SKILL.md` 在根上且只有一条。已删除 CLI 复制的 `results/` 与 `logs/`（保留 `execution/`，因 `arm_manifest.json` 的 `execution.log_path` 指向它）；`src/reproduce.py`、`Dockerfile`、`requirements.txt` 与 `characterization.json` 均已换成与本题一致的真实内容，无 `PLACEHOLDER`、无 `independent_characterization_pending`。全包扫描确认不含任何令牌或令牌片段（native trace 中 15 处 `[redacted]`）。

## 八、出分卡

- [x] 父本 = v1.0.0-探针（139268，74.6667）
- [x] v1.1.0 / v1.2.0 / v1.3.0 的行为均未进入（逐条核对见第一节）
- [x] 第二步缺陷表原文与每条处置已列出（D1–D10 + 「父本无已知缺陷」格）
- [x] 选图回归五域全格 `chart/x/y/series`、`plotted_series`、`quality_checks`、PNG 与 SVG 文本层与父本一致
- [x] `analysis` 无禁用键；`artifacts` 只多 `element_manifest`
- [x] 五域退出码全 0；新增产物逐格生成且被独立脚本复核通过
- [x] 不写增益对照表，不在 `result.json` 里写分数，不写耗时自评
- [x] 包形状按 v1.0.0 落点
- [x] 只提交一次（attempt 149793），未重跑 submit、未打 `/score`、未轮询
- [x] 已出分：72.6667（2026-12-07 18:13 北京时间），低于父本 74.6667，未超过本题最高终分

## 九、出分结果

终分 **72.6667**（`score=72.6667`，`harbor_reward=0.72666667`，`outcome=partial`）。相对父本 v1.0.0-探针的 74.6667 低 2.0 分，是三次失败改动（66 / 65.3333 / 66.3333）之后唯一回到 72 分带的版本，但仍未超过父本，本题最高终分仍为 74.6667。

评语与 zeroReason 原文见下（`scoringDetails.summary` 与 `scoringState.zeroReason`；`execLog` 平台返回为 null）。

<!-- platform-verbatim attempt=149793 -->
- scoringDetails.summary: Received and graded in full. Solid — refine for a more complete and rigorous solution.
- scoringState.zeroReason: null
- execLog: （空，平台该字段为 null）
- scorecard: {"harbor_replay_executed": 1, "harbor_reward": 0.72666667, "harbor_score": 72.66666699999999, "trace_score": null}
- outcome: partial
- harness: harbor-lbg；modelTag: unknown
<!-- /platform-verbatim attempt=149793 -->
