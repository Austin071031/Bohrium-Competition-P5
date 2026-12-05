# 失败记录（FAILURE_NOTES.md）

三条真实失败记录：现象、原因、改法。它们不是自夸清单，是本次迭代实际踩到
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

每条改法都有对应夹具或命令可复现：`python3 scripts/selftest.py`、
`python3 scripts/recheck.py --result <result.json> --input <夹具目录>`。