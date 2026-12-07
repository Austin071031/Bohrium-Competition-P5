# 玻尔产品竞赛第五期（12月赛）

玻尔 AI 产品挑战赛 12 月赛的期次仓库，所有赛道放在这一个私有仓库里。默认不领取 GitHub 公开链接附加分。密钥和评测轨迹不入库。

- 竞赛主页：https://play.bohrium.com/challenges?contest=bohr-product&period=2026-12
- 期次仓库：https://github.com/Austin071031/Bohrium-Competition-P5.git
- 赛期：2026-12-02 21:00 至 2027-01-01 00:00（北京时间）
- 共 11 个赛道、57 道题。开荒提示词汇总在根目录 `开荒提示词.md`。学术 PPT 模板与格式适配的第一次提交不用那份通用探针，提示词在 `学术PPT/学术 PPT 模板与格式适配/第一次提交提示词.md`。科研数据清洗与处理的第三次提交提示词在 `科研数据分析/科研数据清洗与处理/第三次提交提示词.md`，第四次在 `科研数据分析/科研数据清洗与处理/第四次提交提示词.md`。科研数据可视化的第三次提交提示词在 `科研数据分析/科研数据可视化/第三次提交提示词.md`，第四次在 `科研数据分析/科研数据可视化/第四次提交提示词.md`。多步骤数据分析 Agent 的第三次提交提示词在 `科研数据分析/多步骤数据分析 Agent/第三次提交提示词.md`。

## 目录结构

```
<赛道名称>/
  <题目名称>/
    SUBMISSION.md              # 题目总览
    提交登记说明.md            # 只有对不上版本目录的 attempt 才写这里
    vX.Y.Z-方向短名/           # 第三级是版本，开荒后再建
      <技能文件>
      SUBMISSION.md
      CHANGELOG.md
README.md                      # 仓库根索引，一行一个版本
开荒提示词.md                  # 每题一份已填参数的开荒提示词
```

`赛道名称` 和 `题目名称` 与目录名逐字相同。新版本不覆盖旧目录。已有行只更新分数和状态，不改 attempt 绑定，也不按提交时间重排。

## 赛题目录

### 文献检索（6 题）

- [文献筛选与智能排序](https://play.bohrium.com/challenge/challenge-2dd1f64c) — `challenge-2dd1f64c`
- [多数据库联合检索](https://play.bohrium.com/challenge/challenge-5c918ff0) — `challenge-5c918ff0`
- [最新文献发现与追踪](https://play.bohrium.com/challenge/challenge-1e85736f) — `challenge-1e85736f`
- [检索覆盖率与遗漏分析](https://play.bohrium.com/challenge/challenge-0467f5db) — `challenge-0467f5db`
- [文献研究质量评价](https://play.bohrium.com/challenge/challenge-bace1c46) — `challenge-bace1c46`
- [专利与技术文献检索](https://play.bohrium.com/challenge/challenge-ad3e9357) — `challenge-ad3e9357`

### 文献阅读（9 题）

- [文献文档解析](https://play.bohrium.com/challenge/product-arena-08-3027d350) — `product-arena-08-3027d350`
- [科研图表解析](https://play.bohrium.com/challenge/challenge-f35e4ca5) — `challenge-f35e4ca5`
- [文献翻译](https://play.bohrium.com/challenge/product-arena-01-5a9928c1) — `product-arena-01-5a9928c1`
- [多文档比较与整合](https://play.bohrium.com/challenge/challenge-95061011) — `challenge-95061011`
- [公式解析与数学推理](https://play.bohrium.com/challenge/challenge-7c37626c) — `challenge-7c37626c`
- [论文复现与方法验证](https://play.bohrium.com/challenge/challenge-da62e8d4) — `challenge-da62e8d4`
- [文献数据清洗与标准化](https://play.bohrium.com/challenge/challenge-f4bca185) — `challenge-f4bca185`
- [Nanopublication](https://play.bohrium.com/challenge/product-arena-09-0e8befd4) — `product-arena-09-0e8befd4`
- [文献知识图谱构建](https://play.bohrium.com/challenge/product-arena-10-760d1a0b) — `product-arena-10-760d1a0b`

### 学术写作（8 题）

- [学术论文写作](https://play.bohrium.com/challenge/challenge-308a6fdc) — `challenge-308a6fdc`
- [LaTeX 写作与编译](https://play.bohrium.com/challenge/product-arena-07-865de7e4) — `product-arena-07-865de7e4`
- [AI 特征如何改得更好](https://play.bohrium.com/challenge/ai-e194e609) — `ai-e194e609`
- [AI 特征是否构成编辑问题](https://play.bohrium.com/challenge/ai-53cb5f80) — `ai-53cb5f80`
- [起草中的冗余防御性表达预防](https://play.bohrium.com/challenge/challenge-b54a152b) — `challenge-b54a152b`
- [去除稿件中的冗余防御性表达](https://play.bohrium.com/challenge/challenge-44dab433) — `challenge-44dab433`
- [去防御性写作 Skill 的触发与范围判断](https://play.bohrium.com/challenge/challenge-7817b701) — `challenge-7817b701`
- [专业领域中英术语库建设](https://play.bohrium.com/challenge/challenge-4ca18f1d) — `challenge-4ca18f1d`

### 资料管理（4 题）

- [科研资料库与文件管理](https://play.bohrium.com/challenge/challenge-2bfd9194) — `challenge-2bfd9194`
- [文献与资料自动分类](https://play.bohrium.com/challenge/challenge-666fefb0) — `challenge-666fefb0`
- [科研知识库问答](https://play.bohrium.com/challenge/challenge-80dd5ddc) — `challenge-80dd5ddc`
- [阅读批注与知识沉淀](https://play.bohrium.com/challenge/challenge-c050aaed) — `challenge-c050aaed`

### 深度研究与文献综述（4 题）

- [深度研究](https://play.bohrium.com/challenge/agent-f8fb8bda) — `agent-f8fb8bda`
- [系统性文献综述](https://play.bohrium.com/challenge/challenge-51977f9b) — `challenge-51977f9b`
- [研究前沿与趋势分析](https://play.bohrium.com/challenge/challenge-073af7d3) — `challenge-073af7d3`
- [科研选题与创新性评估](https://play.bohrium.com/challenge/challenge-041f89c5) — `challenge-041f89c5`

### 学术审查（3 题）

- [引用与事实核验](https://play.bohrium.com/challenge/challenge-cbe96f01) — `challenge-cbe96f01`
- [研究方法与统计审查](https://play.bohrium.com/challenge/challenge-9e7302fd) — `challenge-9e7302fd`
- [论文逻辑与论证审查](https://play.bohrium.com/challenge/challenge-16d4414d) — `challenge-16d4414d`

### 科研数据分析（4 题）

- [科研数据清洗与处理](https://play.bohrium.com/challenge/challenge-a0e888fa) — `challenge-a0e888fa`
- [统计分析与结果解读](https://play.bohrium.com/challenge/challenge-c0e1e220) — `challenge-c0e1e220`
- [科研数据可视化](https://play.bohrium.com/challenge/challenge-9562cc8d) — `challenge-9562cc8d`
- [多步骤数据分析 Agent](https://play.bohrium.com/challenge/agent-6aefb2fd) — `agent-6aefb2fd`

### 科研绘图（10 题）

- [系列图的素材与风格统一](https://play.bohrium.com/challenge/challenge-c6011c12) — `challenge-c6011c12`
- [关系图的箭头校正与版面重排](https://play.bohrium.com/challenge/challenge-1233bebf) — `challenge-1233bebf`
- [局部修改与连续版本保护](https://play.bohrium.com/challenge/challenge-0000dcf9) — `challenge-0000dcf9`
- [文字修正与中英双语排版](https://play.bohrium.com/challenge/challenge-f2630d48) — `challenge-f2630d48`
- [XRD 图稿自查与修复](https://play.bohrium.com/challenge/xrd-60bd1981) — `xrd-60bd1981`
- [电池充放电与循环性能作图](https://play.bohrium.com/challenge/challenge-c855eb23) — `challenge-c855eb23`
- [荧光显微组图与比例尺](https://play.bohrium.com/challenge/challenge-b4718418) — `challenge-b4718418`
- [生物实验样本计数与误差线](https://play.bohrium.com/challenge/challenge-c4f793cd) — `challenge-c4f793cd`
- [曲线图片的数据恢复与可编辑重绘](https://play.bohrium.com/challenge/challenge-c429b75d) — `challenge-c429b75d`
- [规范导出与文件检查](https://play.bohrium.com/challenge/challenge-aa714625) — `challenge-aa714625`

### 学术PPT（3 题）

- [论文转学术 PPT](https://play.bohrium.com/challenge/ppt-c7b80f0d) — `ppt-c7b80f0d`
- [学术 PPT 生成与编辑](https://play.bohrium.com/challenge/ppt-6ad93034) — `ppt-6ad93034`
- [学术 PPT 模板与格式适配](https://play.bohrium.com/challenge/ppt-710fbc72) — `ppt-710fbc72`

### 实验方案设计（4 题）

- [实验方案生成与优化](https://play.bohrium.com/challenge/challenge-cf1995b5) — `challenge-cf1995b5`
- [实验方案可行性评估](https://play.bohrium.com/challenge/challenge-2e2c5820) — `challenge-2e2c5820`
- [实验参数优化建议](https://play.bohrium.com/challenge/challenge-ec02b694) — `challenge-ec02b694`
- [实验结果解释与异常分析](https://play.bohrium.com/challenge/challenge-8354c69a) — `challenge-8354c69a`

### 科研软件插件与自动化（2 题）

- [个人科研插件：改进你自己的科研工作流程](https://play.bohrium.com/challenge/challenge-cc48cba0) — `challenge-cc48cba0`
- [科研协作插件：改进课题组的科研协作流程](https://play.bohrium.com/challenge/challenge-8dcf809c) — `challenge-8dcf809c`

合计 11 个赛道、57 道题。

## 版本索引
| 文献检索 | 多数据库联合检索 | v1.0.0-探针 | 文献检索/多数据库联合检索/v1.0.0-探针 | 137450 | 能跑通的最小探针骨架：从本地多库响应按精确 DOI 归并并预填 result.json，不加方向检查（得分 67.6667，已出分） |

| 赛道名称 | 题目名称 | 版本 | 三级路径 | attempt | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| 文献检索 | 文献研究质量评价 | v1.0.0-探针 | 文献检索/文献研究质量评价/v1.0.0-探针 | 137664 | 能跑通的最小探针骨架，不加方向检查（得分 66，已出分） |
| 文献检索 | 文献研究质量评价 | v1.1.0-增益补齐 | 文献检索/文献研究质量评价/v1.1.0-增益补齐 | 141155 | 评价表、弃权、分级阈值和复核队列写入 result.json（预检失败，未进入沙箱评测；本题最高 75.3333，rank 10） |
| 文献检索 | 文献研究质量评价 | v1.2.0-判断落地 | 文献检索/文献研究质量评价/v1.2.0-判断落地 | 144575 | 页码级定位、引文校验、算术核对、scale_effects、独立 recheck（得分 75.3333，已出分；本题最高终分 75.3333，rank 10） |
| 文献检索 | 文献研究质量评价 | v1.3.0-检索闭环 | 文献检索/文献研究质量评价/v1.3.0-检索闭环 | 145603 | 检索闭环（查询/候选/排序/迭代/遗漏结构化）+ 区间分级 bounds + 裁决回流 + full-vs-generic 对照 + 16 格评审导览（得分 66.6667，已出分） |
| 文献检索 | 文献研究质量评价 | v1.4.0-锚定判准 | 文献检索/文献研究质量评价/v1.4.0-锚定判准 | 145826 | 产物形状回 v1.2.0 + 五段判准增量，显式 grok-4.7/cursor-agent 提交（得分 75，已出分） |
| 文献检索 | 文献研究质量评价 | v1.5.0-证据综合作答 | 文献检索/文献研究质量评价/v1.5.0-证据综合作答 | 148320 | 评价行零改动 + 两块新交付物：key_results（效应量/CI/p、比例、倍数、前后变化、阴性结果、样本量、随访、危害，逐条带引文与定位）+ 证据综合（纳入口径、answer、certainty、conflicts、not_poolable；不做定量合并）（得分 52.3333，已出分） |
| 文献阅读 | 文献文档解析 | v1.0.0-探针 | 文献阅读/文献文档解析/v1.0.0-探针 | 137432 | 能跑通的最小探针骨架：按页提取 PDF 文本层并预填 result.json，不加方向检查（得分 50.6667，已出分） |

| 文献阅读 | 文献数据清洗与标准化 | v1.0.0-探针 | `文献阅读/文献数据清洗与标准化/v1.0.0-探针` | 137669 | 能跑通的最小清洗骨架，不加方向检查 |
| 文献检索 | 最新文献发现与追踪 | v1.0.0-探针 | 文献检索/最新文献发现与追踪/v1.0.0-探针 | 137632 | 本地快照比对与去重，不加方向检查（得分 68，已出分） |
| 文献检索 | 最新文献发现与追踪 | v1.1.0-水位链路 | 文献检索/最新文献发现与追踪/v1.1.0-水位链路 | 148318 | 把一次性快照差分扩成可执行追踪链路：水位状态、`[start, end)` 窗口引擎、显式版本链、提醒合并抑制、幂等重跑与独立回放（evaluation_error：Harbor verifier JudgeUnavailable，未形成分数） |
| 文献检索 | 最新文献发现与追踪 | v1.2.0-窗口语义 | 文献检索/最新文献发现与追踪/v1.2.0-窗口语义 | 149193 | 以 v1.1.0 为底稿修六处会在真实案例上判错的设计：增量与投递分离、按来源取发表日期、关系边并链、撤稿通知回链、task.md 窗口、单次原子写四槽产物；7 文件、本地夹具 PASS 52/52 且每组 --verify PASS（evaluation_error：Harbor verifier JudgeUnavailable，未形成分数） |
| 文献阅读 | 多文档比较与整合 | v1.0.0-探针 | 文献阅读/多文档比较与整合/v1.0.0-探针 | 137438 | 能跑通的最小探针骨架：跨文档统一字段比较矩阵并预填 result.json，不加方向检查（得分 66，已出分；本题最高终分 67，rank 17） |

| 文献阅读 | Nanopublication | v1.0.0-探针 | 文献阅读/Nanopublication/v1.0.0-探针 | 137442 | 探针骨架：按句拆断言并绑定原文引文，预填 result.json |

| 文献阅读 | 论文复现与方法验证 | v1.0.0-探针 | 文献阅读/论文复现与方法验证/v1.0.0-探针 | 137452 | 能跑通的最小探针骨架：实际运行包内两份候选数值方法，对照来源、环境与事前容差并预填 result.json，不加方向检查 |

开赛后每提交一个版本追加一行；已有行只更新分数和状态，不改 attempt 绑定，也不按时间重排。
| 文献检索 | 检索覆盖率与遗漏分析 | v1.0.0-探针 | 文献检索/检索覆盖率与遗漏分析/v1.0.0-探针 | 137449 | 最小覆盖率—漏检—本地补检骨架，不加方向检查（得分 75，已出分） |
| 文献阅读 | 公式解析与数学推理 | v1.0.0-探针 | 文献阅读/公式解析与数学推理/v1.0.0-探针 | 137467 | 能跑通的最小探针骨架：从提供的 MathML 抽出 LaTeX 与变量表并预填 result.json，不加方向检查（得分 53.3333，已出分；本题最高终分 66.3333，rank 12） |
| 文献阅读 | 科研图表解析 | v1.0.0-探针 | 文献阅读/科研图表解析/v1.0.0-探针 | 137547 | 能跑通的最小探针骨架：盘点给定原图并解析原表，预填 result.json，不加方向检查（evaluation_error，未出分；本题最高终分 70.3333，rank 13） |
| 文献检索 | 文献筛选与智能排序 | v1.0.0-探针 | 文献检索/文献筛选与智能排序/v1.0.0-探针 | 137548 | 最小全记录筛选与排序骨架，不加方向检查（得分 60，已出分） |
| 文献检索 | 专利与技术文献检索 | v1.0.0-探针 | 文献检索/专利与技术文献检索/v1.0.0-探针 | 137577 | 能跑通的最小探针骨架：本地专利号规范化与主题检索并预填 result.json，不加方向检查（得分 62.3333，已出分） |
| 文献检索 | 专利与技术文献检索 | v1.1.0-增益补齐 | 文献检索/专利与技术文献检索/v1.1.0-增益补齐 | 141287 | 增益补齐：检索式分流/同族口径/法律状态分级/权利要求定位/红标降级/复核队列/方法边界（得分 64.3333，已出分） |
| 文献阅读 | 文献翻译 | v1.0.0-探针 | 文献阅读/文献翻译/v1.0.0-探针 | 137595 | 能跑通的最小探针骨架：按页切段并预填双语对照槽位的 result.json，不加方向检查（evaluation_error，未出分） |
| 文献阅读 | 文献知识图谱构建 | v1.0.0-探针 | 文献阅读/文献知识图谱构建/v1.0.0-探针 | 137619 | 能跑通的最小探针骨架：从两篇独立论文构建带证据的图谱并预填 result.json，不加方向检查 |

| 学术写作 | LaTeX 写作与编译 | v1.0.0-探针 | 学术写作/LaTeX 写作与编译/v1.0.0-探针 | 138017 | 能跑通的最小探针骨架：盘点 TeX 工程并预填可编辑源码与 result.json，不加方向检查 |
| 学术写作 | AI 特征如何改得更好 | v1.0.0-探针 | `学术写作/AI 特征如何改得更好/v1.0.0-探针` | 138073 | 能跑通的最小保真改写骨架，不加方向检查 |
| 学术写作 | 学术论文写作 | v1.0.0-探针 | 学术写作/学术论文写作/v1.0.0-探针 | 138086 | 能跑通的最小探针骨架：按章节原样写入稿件并预填 result.json，不加方向检查 |
| 学术写作 | AI 特征是否构成编辑问题 | v1.0.0-探针 | 学术写作/AI 特征是否构成编辑问题/v1.0.0-探针 | 138102 | 能跑通的最小判断骨架：逐项预填应保留并写出 result.json，不加方向检查 |
| 学术写作 | 起草中的冗余防御性表达预防 | v1.0.0-探针 | 学术写作/起草中的冗余防御性表达预防/v1.0.0-探针 | 138118 | 能跑通的最小起草骨架，按来源状态写入讨论并预填 result.json，不加方向检查 |
| 学术写作 | 去除稿件中的冗余防御性表达 | v1.0.0-探针 | 学术写作/去除稿件中的冗余防御性表达/v1.0.0-探针 | 138129 | 能跑通的最小探针骨架：规范化空白并预填完整讨论与 result.json，不加方向检查 |
| 学术写作 | 去防御性写作 Skill 的触发与范围判断 | v1.0.0-探针 | 学术写作/去防御性写作 Skill 的触发与范围判断/v1.0.0-探针 | 138133 | 能跑通的最小触发与范围判断骨架，预填 result.json，不加方向检查 |
| 学术写作 | 专业领域中英术语库建设 | v1.0.0-探针 | 学术写作/专业领域中英术语库建设/v1.0.0-探针 | 138163 | 能跑通的最小术语库骨架：从本地材料建表/核对/维护并预填契约文件与 result.json，不加方向检查 |
| 学术PPT | 学术 PPT 模板与格式适配 | v1.0.0-初版 | 学术PPT/学术 PPT 模板与格式适配/v1.0.0-初版 | 138687 | 74063 原样：模板母版逐页套版并保留 file:line 证据映射（evaluation_error，未出分；本题最高终分 83，rank 3） |
| 文献检索 | 检索覆盖率与遗漏分析 | v1.1.0-补检实证 | 文献检索/检索覆盖率与遗漏分析/v1.1.0-补检实证 | 138679 | 补检命中须有本地导入记录背书，幽灵命中保持残余漏检（得分 73，已出分） |
| 文献检索 | 检索覆盖率与遗漏分析 | v1.2.0-不可用处置 | 文献检索/检索覆盖率与遗漏分析/v1.2.0-不可用处置 | 139061 | 撤稿/无法获取全文条目不补检找回、不漏检误归因（得分 78.3333，已出分） |
| 资料管理 | 科研资料库与文件管理 | v1.0.0-初版 | 资料管理/科研资料库与文件管理/v1.0.0-初版 | 138898 | 108118 原样（得分 68.6667，已出分；本题最高 74，rank 3/31） |
| 学术PPT | 学术 PPT 模板与格式适配 | v1.0.1-打包修复 | 学术PPT/学术 PPT 模板与格式适配/v1.0.1-打包修复 | 138978 | 平台未评（沙箱 ConnectTimedout）后重交同一清洗包，技能正文不动（得分 62.3333，已出分） |
| 科研数据分析 | 科研数据清洗与处理 | v1.0.0-初版 | 科研数据分析/科研数据清洗与处理/v1.0.0-初版 | 139083 | 按数据字典与工作单做有界机械清洗，质量报告数字从清洗表重算（得分 55.6667，已出分；本题 rank 29） |
| 科研数据分析 | 科研数据清洗与处理 | v1.1.0-补齐主产物 | 科研数据分析/科研数据清洗与处理/v1.1.0-补齐主产物 | 140023 | 补齐主产物：多表跨表去重、字典换算、工作单执行、质量报告重复组（得分 55.3333，已出分；低于父版本 55.6667，不并入父版本） |
| 科研数据分析 | 统计分析与结果解读 | v1.0.0-初版 | 科研数据分析/统计分析与结果解读/v1.0.0-初版 | 139097 | 五段式确定性统计管线：描述统计+假设检验+效应量+置信区间+结果解读（得分 59，已出分） |
| 科研数据分析 | 科研数据可视化 | v1.0.0-探针 | 科研数据分析/科研数据可视化/v1.0.0-探针 | 139268 | 五段式出图骨架：材料分类→有界机械准备→按数据结构选图（色盲安全+灰度可辨编码）→图上元素与源表重算核验→契约全字段预填（不加方向检查）（得分 74.6667，已出分；本题 rank 8） |
| 科研数据分析 | 科研数据可视化 | v1.1.0-增益补齐 | 科研数据分析/科研数据可视化/v1.1.0-增益补齐 | 140112 | 增益补齐：对数轴检测+分组显著性标注（Welch t/ANOVA）+目标期刊栏宽适配（得分 66，已出分；本题最高分 74.6667、rank 8） |
| 科研数据分析 | 科研数据可视化 | v1.2.0-分组分面 | 科研数据分析/科研数据可视化/v1.2.0-分组分面 | 140710 | 分组分面：低基数整数类别改分组轴+多项测量分面+每成分分面散点+箱线逐组核验（得分 65.3333，已出分；本题最高分 74.6667、rank 8） |
| 科研数据分析 | 科研数据可视化 | v1.3.0-图上标注 | 科研数据分析/科研数据可视化/v1.3.0-图上标注 | 141403 | 图上标注：柱/箱线图上 n+error bars: SD+散点图注 n 改绘制点数+字典「单位」键回退（得分 66.3333，已出分；本题最高分 74.6667、rank 10） |
| 科研数据分析 | 多步骤数据分析 Agent | v1.0.0-探针 | 科研数据分析/多步骤数据分析 Agent/v1.0.0-探针 | 139550 | 探针骨架：一条命令串通导入—清洗—统计—作图—报告五段并预填 result.json 全部契约字段，不加方向检查（得分 56，已出分） |
| 科研数据分析 | 多步骤数据分析 Agent | v1.1.0-增益补齐 | 科研数据分析/多步骤数据分析 Agent/v1.1.0-增益补齐 | 140215 | 增益补齐：整数编码分组识别+回归目标识别与回归分析+正态性/多重比较+结构化结论（得分 60.6667，已出分） |
| 科研数据分析 | 多步骤数据分析 Agent | v1.2.0-跨表协议 | 科研数据分析/多步骤数据分析 Agent/v1.2.0-跨表协议 | 149786 | 跨表协议：比较结论回组间检验+多表主键对齐+正态拒绝后秩检验+图轴跟随结论+去列上限与 .data 读取+SKILL 使用协议+可复跑作图/全链脚本+契约统计键填值+task.md SELECT 只读执行（父本 v1.1.0 60.6667；attempt 149786 已提交，排队评测中） |
| 学术PPT | 学术 PPT 模板与格式适配 | v1.1.0-补齐主产物 | 学术PPT/学术 PPT 模板与格式适配/v1.1.0-补齐主产物 | 140040 | 补父版未做对的原生表格移植：起始稿 a:tbl 连同数据保留（得分 62.3333，已出分） |
| 学术PPT | 学术 PPT 模板与格式适配 | v1.2.0-增益套用 | 学术PPT/学术 PPT 模板与格式适配/v1.2.0-增益套用 | 140602 | 听众时长收束页内行数 + 溢出先收行距再降字号 + 同版式标题纵坐标对齐（得分 61，已出分） |
| 科研数据分析 | 统计分析与结果解读 | v1.1.0-增益补齐 | 科研数据分析/统计分析与结果解读/v1.1.0-增益补齐 | 140123 | 增益补齐：整数分组识别+预测目标识别+契约字段填值+结构化结论（得分 65，已出分） |
| 文献检索 | 检索覆盖率与遗漏分析 | v1.3.0-补齐主产物 | 文献检索/检索覆盖率与遗漏分析/v1.3.0-补齐主产物 | 140012 | 漏检归因用参考集自身元数据、补检不误拒本地记录（得分 76.6667，已出分） |
| 文献检索 | 检索覆盖率与遗漏分析 | v1.4.0-定向增益 | 文献检索/检索覆盖率与遗漏分析/v1.4.0-定向增益 | 140583 | 按漏检类别定向补检（分次 pass）+同参考集前后对照（得分 75，已出分） |
| 科研数据分析 | 科研数据清洗与处理 | v1.2.0-字段增益 | 科研数据分析/科研数据清洗与处理/v1.2.0-字段增益 | 140625 | 字段增益：宽指标列字段规则、工作单步骤账（拒绝填补/删行）、可逆一致性（得分 58，已出分；本题最高终分 58，rank 31） |
| 科研数据分析 | 统计分析与结果解读 | v1.2.0-使用与创新 | 科研数据分析/统计分析与结果解读/v1.2.0-使用与创新 | 140739 | 使用与创新：列级单位绑定+多重回归主结果+家族 Holm 与图选择+SQLite 按行数选表（得分 57.33，已出分） |
| 科研数据分析 | 统计分析与结果解读 | v1.3.0-分组描述 | 科研数据分析/统计分析与结果解读/v1.3.0-分组描述 | 141333 | 分组描述：descriptive_by_group 按组给出 n/中心/离散/分位数/均值 95% 区间（父本 v1.1.0，得分 57.67，已出分） |
| 文献检索 | 专利与技术文献检索 | v1.2.0-结论核验 | 文献检索/专利与技术文献检索/v1.2.0-结论核验 | 144698 | 结论核验：实体解析/号码定型/同族语义/状态期限/权项版本/遗漏审计/结论分级与 recheck（父版本 v1.1.0，得分 0，已出分） |
| 文献检索 | 专利与技术文献检索 | v1.3.0-结果修正 | 文献检索/专利与技术文献检索/v1.3.0-结果修正 | 145522 | 结果修正（底稿回归 v1.1.0）：文献级去重/同族只在文献间/号码核心单类型/状态表只含专利/terms 干净/动作级队列；身份固定 claude+dsh；顶层仅 documents+number_conflicts（父版本 v1.1.0，得分 64.6667，已出分） |
| 资料管理 | 科研资料库与文件管理 | v1.1.0-别名与约定目录 | 资料管理/科研资料库与文件管理/v1.1.0-别名与约定目录 | 145575 | 别名归并与约定目录（得分 0，已出分；低于父版 68.6667） |
| 学术PPT | 学术 PPT 模板与格式适配 | v1.3.0-内容编译 | 学术PPT/学术 PPT 模板与格式适配/v1.3.0-内容编译 | 145350 | 内容编译：模型写计划+脚本编译模板+自动兜底地板，删除行数收束，新增 prepare/compile/图号注册表/OCR全页/导出字体检测（得分 55.6667，已出分；评分父本 v1.1.0=62.3333，代码父本 v1.2.0=61） |
| 文献检索 | 文献筛选与智能排序 | v1.1.0-判据分层 | 文献检索/文献筛选与智能排序/v1.1.0-判据分层 | 145751 | 三值判据网格+画像+硬闸门分层+稳定性审计，判据/引文/分层/排序可复算（父版本 v1.0.0-探针＝60，得分 64.6667，已出分） |
| 文献检索 | 专利与技术文献检索 | v1.4.0-结论与鲁棒 | 文献检索/专利与技术文献检索/v1.4.0-结论与鲁棒 | 146956 | 结论与鲁棒：schema 无关读入（容器/键别名+camelCase+materials list）/扫描件 PDF 权项定位/交付结论对象 answers+coverage_matrix（守卫计数在 method.guards）；顶层仅加两个键，回退等价 v1.3.0（父版本 v1.3.0，得分 57，已出分） |
| 文献检索 | 多数据库联合检索 | v1.1.0-归并溯源 | 文献检索/多数据库联合检索/v1.1.0-归并溯源 | 148315 | 字段映射表 + 可解释去重与仲裁 + 冲突消解 + 覆盖分析 + 全链路溯源 + 失败降级 + 方法边界（父版本 v1.0.0-探针＝67.6667，evaluation_error，未形成分数） |
| 文献检索 | 文献筛选与智能排序 | v1.2.0-判读入环 | 文献检索/文献筛选与智能排序/v1.2.0-判读入环 | 148316 | 判读入环：读和引交给评测 Agent（逐条三值状态+六槽画像+逐字引文），脚本做 fail-closed 引文闸门与确定性分层打分去重稳定性；缺判读逐条回退 v1.1.0 关键词网格，9 个夹具逐字段等价；selftest PASS 10/10（父版本 v1.1.0-判据分层＝64.6667，预检失败：outputs 54 文件超 50 上限，未进入沙箱评测，不扣次数，未评分） |
| 文献检索 | 文献筛选与智能排序 | v1.3.0-判读合规 | 文献检索/文献筛选与智能排序/v1.3.0-判读合规 | 149112 | 包体合规 54→35 过 50 文件上限（traps/judge 夹具合并物化、docs 6→4）+ 判读执行率加固（prepare NEXT-ACTION/finalize 播报/无参警告/BATCHES 拆批）；14 内核脚本 SHA-256 冻结，selftest PASS 10/10、回退等价 9/9（父版本 v1.2.0-判读入环＝54>50 预检失败未评分；预检失败：随包 examples/judge/fixtures.jsonl 属不支持文件类型，未进入沙箱评测，不扣次数，未评分） |
| 文献检索 | 多数据库联合检索 | v1.2.0-归并复交 | 文献检索/多数据库联合检索/v1.2.0-归并复交 | 149102 | 机制与 v1.1.0-归并溯源逐字节相同，只重写 CHANGELOG 并更新版本与提交信息；守成 10 组夹具 16 次运行退出码全 0（归因父版本 v1.0.0-探针＝67.6667，evaluation_error：平台侧 JudgeUnavailable，未形成分数） |
| 资料管理 | 科研资料库与文件管理 | v1.1.1-别名与约定目录重包 | 资料管理/科研资料库与文件管理/v1.1.1-别名与约定目录重包 | 149386 | v1.1.0 字节钉死重包（父版本 145575，已提交·queued，待出分） |
| 学术PPT | 学术 PPT 模板与格式适配 | v1.4.0-保真主线 | 学术PPT/学术 PPT 模板与格式适配/v1.4.0-保真主线 | 149748 | 回 v1.1.0 引擎；原文顺序均分消灭空壳补页 + 标题逐字取自原文；页上文字逐字保真、零模型请求；selftest 0、夹具 30/30（得分 57.6667，已出分；评分/代码父本 v1.1.0=62.3333） |
| 科研数据分析 | 统计分析与结果解读 | v1.4.0-解释增益 | 科研数据分析/统计分析与结果解读/v1.4.0-解释增益 | 149751 | 冻结计算层（scripts 与 v1.1.0 逐字节相同）：SKILL.md 加 7 步 Final answer protocol + frontmatter 触发/不触发边界；新增 decision_matrix 与 interpretation_playbook；examples 补期望输出+复算清单；README/CHANGELOG 补失败模式表与题面输出逐行映射（父本 v1.1.0＝65，已提交·queued，待出分） |
| 科研数据分析 | 科研数据清洗与处理 | v1.3.0-故障覆盖 | 科研数据分析/科研数据清洗与处理/v1.3.0-故障覆盖 | 149756 | 故障覆盖：输入形态鲁棒性（字典多格式/表头探测/列名归一）+ 编码存储故障映射表 + 哨兵扩展与检出限分类 + 内嵌单位与工作单规则提取 + 字段级清单与近似重复保守标记（父版本 v1.2.0-字段增益＝58，已提交·queued，待出分） |
| 科研数据分析 | 科研数据可视化 | v1.4.0-复刻修复 | 科研数据分析/科研数据可视化/v1.4.0-复刻修复 | 149793 | 先复刻 UCI Concrete 1030 / Iris 150 bezdek / Wine 178 并建 48 格措辞×列名矩阵盲测父本；计算层（选图/聚合/渲染）与 v1.0.0 逐字节一致，新增 element_manifest.json 逐元素重算清单 + verify_manifest.py 独立复核，图注按题面九要素逐项补齐，UTF-16 与退化样本诚实 partial，reproduce.sh 可移植、plot_script.py 重画与管线产物逐字节一致；66 格回归 0 硬失败（父版本 v1.0.0-探针＝74.6667，已提交·queued，待出分） |
| 文献检索 | 多数据库联合检索 | v1.3.0-合规打包 | 文献检索/多数据库联合检索/v1.3.0-合规打包 | 150002 | 引擎（run.py/merge.py/field_map.json/examples）与 v1.2.0 逐字节相同，只把提交包改成 CLI `--outputs` 路径并补齐 arm_manifest.json 与 traces/trace.jsonl（前两次 JudgeUnavailable 的根因），9 条打包闸门全过，SKILL.md/README 补失败处置与映射表复用；18 次夹具退出码全 0（归因父版本 v1.0.0-探针＝67.6667，已提交·queued，待出分） |
