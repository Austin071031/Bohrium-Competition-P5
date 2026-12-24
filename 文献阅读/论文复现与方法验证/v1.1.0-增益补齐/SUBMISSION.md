# v1.1.0-增益补齐 — 论文复现与方法验证

- 赛道：文献阅读
- 题目：论文复现与方法验证
- 挑战 ID：`challenge-da62e8d4`
- 题目链接：https://play.bohrium.com/challenge/challenge-da62e8d4
- 方向：在父版本真实运行与事前容差比较上，补齐参数表、缺失清单、日志归因、证据定位和分级结论
- 父版本：method-run-compare，attempt 175867，终分 73
- Attempt ID：`179755`

| 项 | 值 |
| --- | --- |
| Attempt ID | 179755 |
| 挑战 ID | challenge-da62e8d4 |
| 方向 | 父版本运行比较核不动；补可执行参数表、缺失材料、file:line、日志归因、分级结论 |
| 评分点 | 使用增益与创新增益里父版本尚未写入主产物的能力 |
| 父版本 | 175867 / 73 |
| 预提交仓库 commit | 96414d0a402524350fbc1a0f12b4152ff4eed5bb |
| bundle sha256 | 95f71368f32c45a0aa17d52efda149a1a5ac5bfe7ed9c50aec6b97c178b43902 |
| model | grok-4.7 |
| harness | cursor-agent |
| 邮箱 | austin0710@163.com |
| 状态 | 待出分 |
| 得分 | 待出分 |
| 查询命令 | playground status --attempt-id 179755 --json |
| 提交时间（北京时间） | 2026-12-24 10:45:06 |
| 查询时状态 | scoring / queued，scoreIsFinal=false；返回的 score 0 是排队占位，不是成绩 |

## 覆盖表

判断列均为推断，依据是主产物字段和已有终分。兄弟版本 175866=72.3333、175868=71 与父版本分差小于 3，不写成丢分原因，也不整份并进。

| 原句 | 判断 | 依据 |
| --- | --- | --- |
| 质量增益 15：加载 Skill 后复现产物的完成度、正确性与归因质量是否提升 | 归因质量还没落地 | 父版本 `reading_result` 只有 environment/runs/comparisons/limits，没有 attribution |
| 效率增益 5：是否减少环境试错、参数查找、重复运行与人工核对条目数 | 参数查找还没落地 | 父版本不写参数表；研究者仍要自己对论文超参和代码默认值 |
| 增益可验证性 5：是否通过公平对照证明质量或效率改善 | 不进本份 | 平台用同一案例对照；不自写增益对照表 |
| 新增能力 5：把论文叙述映射为可执行参数表 | 还没落地 | 父版本 SKILL.md 写明不做 paper-vs-code 参数复原 |
| 新增能力 5：把训练日志映射为差异归因 | 还没落地 | 父版本 comparisons 无 attribution |
| 新增能力 5：生成带证据链接的复现报告 | 还没落地 | 父版本 sources 用 `materials:N` 或工作目录绝对路径，没有分级报告 |
| 方法改进 5：清单结构 | 还没落地 | 父版本不登记缺失原材料 |
| 方法改进 5：环境快照方式 | 父版本已经落地 | 父版本已写 environment.json |
| 方法改进 5：容差设定 | 父版本已经落地 | 父版本已按事前 tolerance 比较 |
| 方法改进 5：失败分级 | 还没落地 | 父版本只有 success/partial，没有 reproducible 分级 |
| 创新证据 5：是否证明创新点相对已有方案的边界与价值 | 不进本份 | 不自写创新对照 |

## 本份新进行为

### 1. 可执行参数表

1. 输入槽：`/input/case.json`、`paper.md` 或 PDF、候选 `.py`、表格数据。
2. 输出槽：`reading_result.parameter_table`。
3. 失败夹具：合成 `paper.md` 写 `alpha = 0.25`，`method_a.py` 写 `ALPHA = 0.5`。父版本退出码 0，主产物没有 `parameter_table`。
4. 守成夹具：同一合成例。父版本与本份 `method_a.py` 实测 0.81、`method_b.py` 实测 0.55，容差判定仍为 true/false，退出码 0。
5. 使用者少做的一步：不必再手工对论文超参和代码默认值。

### 2. 训练日志映射为差异归因

1. 输入槽：同上，外加实际运行日志。
2. 输出槽：`reading_result.attribution`。
3. 失败夹具：合成例 method_b 超出容差。父版本退出码 0，没有 attribution。
4. 守成夹具：同一合成例，实测值与 within_tolerance 不变，退出码 0。
5. 使用者少做的一步：不必再对着日志和论文容差手写差异原因。

### 3. 带 file:line 的复现报告

1. 输入槽：论文文本或 PDF。
2. 输出槽：`sources[].locator` 与 `reading_result.conclusion`。
3. 失败夹具：合成 `paper.md` 第 6 行声明。父版本 locator 为 `materials:N` 或工作目录绝对路径。
4. 守成夹具：同一合成例，两条实测指标不变，退出码 0。
5. 使用者少做的一步：不必再把拼接行号还原成具体文件。

### 4. 缺失材料清单

1. 输入槽：论文里声明未随包提供的仓库或数据。
2. 输出槽：`reading_result.missing_materials`。
3. 失败夹具：合成 `paper.md` 写 original repository is not bundled、dataset requires application。父版本退出码 0，没有 missing_materials。
4. 守成夹具：同一合成例，运行与比较字段不变，退出码 0。
5. 使用者少做的一步：不必再单独登记论文声明但包内没有的材料。

### 5. 失败分级

1. 输入槽：运行、比较、缺失材料和参数冲突。
2. 输出槽：`reading_result.conclusion.grade`。
3. 失败夹具：合成例 method_b 超出容差且存在缺失材料。父版本只有 `status.state=partial`，没有 grade。
4. 守成夹具：同一合成例，status 仍为 partial，实测值不变，退出码 0。
5. 使用者少做的一步：不必再根据比较表自行判定可复现、部分复现或不可复现。

未进入本份：175868 的失败即停核验闸门。该兄弟版本没有超过父版本，且会改写 within_tolerance。

## 本地检查

合成自检：`python3.12 scripts/selfcheck.py` 退出码 0。method_a 实测 0.81 落在 0.82±0.02 内；method_b 实测 0.55 超出 0.70±0.02。这是本地合成自检，不是平台分数。

| 夹具 | 父版本退出码 | 本份退出码 | 父版本字段 | 本份字段 |
| --- | --- | --- | --- | --- |
| 守成：合成 method_a/method_b | 0 | 0 | measured 0.81 / 0.55；within_tolerance true / false | 相同 |
| 失败：参数冲突 alpha | 0 | 0 | 无 parameter_table | alpha 论文 0.25 与代码 0.5 并列，conflict true |
| 失败：method_b 超容差 | 0 | 0 | 无 attribution | implementation_or_protocol_difference，log=`runs/method_b.log` |
| 失败：paper.md 声明行 | 0 | 0 | sources locator 为工作目录 log 路径 | `paper.md:6` |
| 失败：缺失原仓库/数据 | 0 | 0 | 无 missing_materials | 2 条 missing |
| 失败：分级结论 | 0 | 0 | conclusion 空 | `partially_reproducible` |
| 失败：helper.py 抢占候选 | 0 | 0 | runs=`helper.py`,`method_a.py` | runs=`method_a.py`,`method_b.py` |

真实材料（只留本机，不进包、不进仓库）：

- 论文：R. A. Fisher, 1936, *The Use of Multiple Measurements in Taxonomic Problems*，公开 PDF `https://njoselson.github.io/pdfs/Fisher-1936-Ann._Eugen..pdf`
- 数据：UCI Iris `https://archive.ics.uci.edu/ml/machine-learning-databases/iris/iris.data`
- 本地两份候选方法分别计算 setosa / versicolor 的平均 sepal length

父版本退出码 0，实测 5.006 与 5.936，与论文 Table II 的 Setosa / Versicolor 萼片长度均值一致；论文未给出 tolerance 行，comparisons 的 within_tolerance 为 null；无 parameter_table / attribution / conclusion。

本份退出码 0，实测仍为 5.006 与 5.936；attribution 两条 `insufficient_evidence`，log 为 `runs/method_a.log` 与 `runs/method_b.log`；conclusion.grade=`not_reproducible`，因为没有抽出事前容差。parameter_table 与 missing_materials 在这份 PDF 上为空列表，字段相对父版本从缺失变为存在。

这次运行不是平台分数。

## 好任务

只转述论文表格、不真正运行候选方法时，无法判断实测指标是否落在事前容差内。参数冲突和缺失原材料如果被默默跳过，接近的数字也会被误写成复现成功。

## 好作品

`method-run-compare` 运行包内脚本，保存命令与环境，再比较实测值和论文容差，并写出参数表、缺失清单、归因和分级结论。运行：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

输入是 `/input/case.json` 与案例材料。输出是 `/app/output/result.json`。

## 好效果

合成示例里 method_a 实测 0.81，落在 0.82±0.02 内；method_b 实测 0.55，超出 0.70±0.02。本份同时登记 alpha 冲突和缺失原仓库，并把 method_b 的超差归到实现或协议差异。这是本地合成自检，不是平台分数。
