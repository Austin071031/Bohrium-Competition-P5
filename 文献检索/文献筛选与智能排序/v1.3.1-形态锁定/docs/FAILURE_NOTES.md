# 失败记录（FAILURE_NOTES.md）

四条真实失败记录：现象、原因、改法。它们不是自夸清单，是本次迭代实际踩到
并修掉的问题。

## 失败一：v1.0.0-探针"标题权重高于摘要"复现了题面点名的失效模式

- **现象**：父版本评分公式为
  `Score = 3×标题词面命中 + 摘要命中 + 2×关键词命中 − 排除命中`，README
  明写"标题权重大于摘要"。官方题面把"标题里出现关键词就被排到前面，实际研究
  对象、人群或研究设计并不匹配"列为要修的失效模式；父版本把同一条规则写进
  方法里。attempt 137548 得 60 分，结果正确性停在中档。
- **原因**：用"标题词面重叠"当相关性信号，没有把"标题说了什么"和"摘要
  实际做了什么"分开；综述与原始研究无区分；每条判定没有判据编号与引文可复算。
- **改法**：本版改为三值判据网格（match/mismatch/unknown）+ 结构化画像 +
  硬闸门分层。标题命中在摘要没有佐证时记 `unknown + title_only`，绝不构成
  match；`title_trap` 记录不能进核心证据层。F1 夹具把这条失效翻正为断言。

## 失败二：把 unknown 当 mismatch 导致过度排除

- **现象**：早期草稿里，"摘要没提到成人/人群"被当作"人群不符"直接排除，
  一批缺摘要、年份的合法记录被误杀；召回与待定比例失真。
- **原因**：匹配器只给了两值（命中/未命中），"没有证据"和"有相反证据"被
  混为一谈；排除路径对范围不符（但未列入 exclusion）的记录也放行。
- **改法**：三值匹配把 `unknown` 与 `mismatch` 分开；硬排除只认 E 类判据
  （或被标 hard 的人群/对象判据且有摘要反证引文）；范围不符但未写进
  exclusion 的，降层不排除，保住召回。F4（缺摘要）夹具断言 title-only 记录
  进 E_pending 且不进 core。

## 失败三：本次打包/夹具实际踩到的坑

- **现象**：selftest 在临时目录跑夹具时全部报
  `FileNotFoundError: ...Temp\\...\\result.json`，8 个夹具无一通过；另发现
  短语匹配把 "randomized trials" 匹配不上 "randomized controlled trial"，
  单复数把 scope 里的 outcome 判据（"kidney outcomes"）变成所有记录的
  required-unknown，整批滑进待定。
- **原因**：(a) 测试把输出的 work/out 建在系统 `%TEMP%`，被本机沙箱拒绝写入，
  而死代码吞掉了真实错误；(b) 判据匹配是逐字串，没有词间插入词的容错；
  (c) scope 的 outcome/time/context 被当作 required 短语判据，过度苛求。
- **改法**：(a) selftest 把临时目录放到 Skill 目录内的 `.selftest`，用完即删，
  并把 subprocess 的 stderr 透出；(b) `_phrase_pattern` 允许两个词以内的插入
  词（"randomized trials"→"randomized controlled trial"），单复数自动展开，
  仅用于多词英文短语并写进 METHOD.md；(c) scope 的 population/object/
  intervention/study_type 才默认 required，outcome/time/context 进分数证据
  不作门槛。最终 selftest 通过 PASS 8/8。

---

## 失败四：v1.1.0 把 64 次模型请求闲置，纯关键词判读打不过基础 Agent 直读

- **现象**：v1.1.0 拿到 64.6667（相对 v1.0.0 的 60 分 +4.6667）。把这 4.6667
  放回 1/3 档网格，只能由小格拼出（5+5+4 或 5+3+3+3），说明增量来自
  **机制格**——判据编号、引文、版本族、稳定性、recheck——而三个 15 分格
  （任务完成度、结果正确性、质量增益）没有整体抬档。同时，v1.1.0 的
  `SKILL.md` 把执行说成"跑一条命令就行"，而那条命令用关键词正则完成全部
  判断：评测 Agent 手上有 64 次模型请求、900 秒预算，一次都没用。
- **原因**：题面要求"相关性判断是否与可复核的标注标准一致"，标注标准是**语义**
  的。关键词网格只在词面重合时碰巧一致：同义改写、隐含人群（"participants
  aged 62±8" 是成人）、方法学措辞（"propensity-matched cohort" 是队列研究）
  都会判错或判 unknown。而对照的基础 Agent 是 LLM 直读摘要判相关性——同一个
  语义任务上，关键词匹配没有结构性胜算，所以**质量增益 15 分不可能从关键词
  路径拿到**。
- **改法**：本版把"读和引"交给评测 Agent（逐批读标题+摘要，按判据表给出三值
  状态、六槽画像与逐字引文），脚本只做"算和验"——引文闸门（fail-closed）、
  确定性分层与打分、版本族、冲突裁定、稳定性、复核队列、契约组装。判断缺失
  或引文被拒的记录**逐条**回退到 v1.1.0 已验证的关键词网格。这样：没有模型时
  产物与 v1.1.0 等价（地板不动），有模型时判断质量向 LLM 直读看齐并被结构化
  约束（判据网格、引文闸门、分层、稳定性）约束住。F9（幻觉引文被拒）与
  F10（判读纠正标题陷阱、`contrast.b2_model` 记到一次判定翻转）把这条改法
  翻成断言。

---

## 失败五：v1.2.0 包体 54 文件超过平台 50 文件上限，被格式预检拦截，沙箱评测从未开始

- **现象**：attempt 148316 在**格式预检**阶段被拦截，execLog 原文
  「outputs/ 文件总数 54 超过上限 50；results/ 文件总数 54 超过上限 50」，
  `countsTowardQuota=false`（不扣次数）。沙箱评测、对照运行、评审打分全部没有
  开始，判读入环的设计、SKILL.md、脚本质量从未被评判。
- **原因**：文件预算按「相对父版本增量」设定（v1.1.0 = 51，预算写成 +3 = 54），
  而平台硬上限是**绝对值 50**。预算必须相对平台上限设定，不能相对父版本增量设定。
  预检约束（文件数、单文件 ≤500KB、总计 ≤2MB、无符号链接、全部 UTF-8）与功能
  正确性同级：文件数超限时一切归零，与「跑不跑得通」无关。
- **改法**：本版把文件数压到 ≤44（提交红线 48、平台红线 50）。唯一有效路径是
  合并：`examples/traps/` 的 17 个夹具文件合并为单个 `fixtures.json`
  （`selftest.py` 物化回临时目录再按原流程跑，断言逐条不变）；`examples/judge/`
  两份预写判读合并为 `fixtures.json`（按 `fixture_id` 拆分物化）；`docs/` 由 6 份
  并到 4 份（CONTRAST→BOUNDARY、RECHECK→METHOD）。`scripts/` 的 14 个内核脚本与
  v1.2.0 逐字节一致（SHA-256 留证），内容能力一项不丢。文件数约束提到打包闸门
  最高优先级（§8），提交前 `find outputs -type f | wc -l` 必须 ≤48。

---

## 失败六：v1.3.0 文件数合规（35/50）却死于扩展名闸门——`.jsonl` 不在平台白名单

- **现象**：attempt 149112（v1.3.0-判读合规）提交时响应为 `status=submitted`、
  `scoringState.state=queued`，随后终态 `failed`、`scoreIsFinal=false`。execLog
  原文「outputs/examples/judge/fixtures.jsonl 属于不支持的文件类型
  （unsupported Skill resource: fixtures.jsonl）；results/... 同上」。
- **原因**：文件数从 54 压到 35，数量闸门已过；但随包的 `fixtures.jsonl`
  命中了**扩展名闸门**。实测能出分的两个包（v1.0.0、v1.1.0）扩展名集合只有
  `csv / json / md / py`，`.jsonl` 从未出现在任何出分包里。数量与类型是两道独立
  闸门，压数量不等于过预检。另一条教训：**提交响应的 `queued` 不是预检结论**，
  预检失败可以晚到数小时，只能靠单次 `status` 的 `execLog` 定终态。
- **改法**：本版把该夹具改为 `examples/judge/fixtures.json`（顶层 JSON 数组，
  判读内容逐字搬移；`selftest.py` 只换装载函数），并把提交形态固化为八条
  机器验收（S1–S8）：文件数 ≤40、扩展名白名单 `csv/json/md/py`、单文件 ≤500KB、
  总计 ≤2MB、无符号链接、全 UTF-8 无二进制、无禁带内容、frontmatter 合法。
  **数量与类型双查，且都不把上限当目标。**

---

每条改法都有对应夹具或命令可复现：`python3 scripts/selftest.py`、
`python3 scripts/recheck.py --result <result.json> --input <夹具目录>`。