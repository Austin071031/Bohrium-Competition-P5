# SUBMISSION — xrd-data-truth-audit（XRD 图稿自查与修复 · 方向 A：上游数据真实性）

## 好任务

**适用对象与场景**：材料表征论文中按约定双面板模板拼版的 XRD 图稿包
（`figure.svg` + `figure.png` + `data.json` + `tools/svg2png.py`）。数据本身
没有问题，但拼图标注阶段引入了四类典型错误：峰位标签（hkl/2θ）标错、样品
名称混淆、PDF 标准卡片编号写错、图例颜色与曲线对不上。本 Skill 面向
「投稿前/返修前对图稿包做逐项自查并最小修复」这一任务。

**典型输入**：一个图稿包目录。`data.json` 是唯一真值来源（样品名/颜色/
衍射点/峰位、标准卡片、坐标刻度与轴题、可选 `output_contract`）；
`figure.svg` 是待审图稿；`tools/svg2png.py` 是包内转换器。样品数量与名称、
峰位、刻度、卡片数据、单/双栏版面在题目声明范围内变化，脚本按结构自适应，
不写死任何案例常量。

**期望产出**：修复后的 `figure.svg`、用包内工具从修复后 SVG 重新导出的
`figure.png`、逐元素证据台账 `issues.json`、统一约定 `result.json`
（含 `case_id` 与全部 `output_contract` 字段，诚实 partial）。

**明确不处理**：任意科研图修复、未知物相识别、晶体结构分析、新材料学结论；
不修改实验曲线点数据与原本正确的数据位置；缺失/不可判的槽位只报告、不臆造。

**为什么值得做**：人工逐项比对费时且必漏。把「data.json → 期望台账 →
逐槽绑定裁决 → 最小修补」固化成脚本后，每项修改都有数据引证，每个正确
元素都有保全证明，自查从经验活变成可复核的证据链。

## 好作品

**入口与分工**：`SKILL.md` 写运行契约与判断规则（平台 AI 读它并执行脚本）；
根级 `fix_figure.py` 是题面固定 CLI `fix_figure.py <图稿包目录> <输出目录>`；
`scripts/` 六个模块各司一职：

| 模块 | 职责 |
| --- | --- |
| `expect.py` | 把 data.json 编译成期望槽位台账；键名别名+值形状识别，逐事实记录 JSON pointer |
| `svgread.py` | 原文读取 SVG，记录每个元素的字节跨度；从刻度标签做逐面板轴标定（轴线分组+最小二乘） |
| `bind.py` | 期望→图稿绑定：曲线↔样品按图案相关系数、峰标签按最近对全局唯一指派、图例行按色块邻接文本、卡片按 PDF 号文本；逐槽裁决 ok/mismatch/missing/ambiguous |
| `repair.py` | 只做字节区间拼接（文本内容/声明的颜色属性/高置信门控的卡片棒 x 位置）；前后保全清单哈希对账 |
| `export.py` | 优先调用包内 tools/svg2png.py（从其 argparse 声明自动探测 CLI）；失败才用内部 Pillow 降级渲染并如实披露 |
| `report.py` | issues.json 证据台账 + result.json 契约填充（未知契约字段置 null 并给原因） |

**主要判断规则**：归一化比较（大小写/空白/hkl 括号/颜色 3-6 位 hex/rgb/
颜色名）避免风格差异误报；ambiguous/missing 一律 reported_only；曲线
stroke 仅在 data.json 明确声明该样品颜色且曲线偏离时才改（只改属性、
永不改点）；卡片棒位置修复须标定残差 <0.5px 且偏差 >0.5°；任何输入缺失
都走诚实降级（原图不动 + partial + 原因，退出码 0）。

**如何复用**：把新图稿包放进任意目录，跑同一条命令；data.json 键名变化
由别名表吸收（selftest 含整套改名夹具）。`references/` 三份文档分别写
契约、模式别名、证据语义。

## 好效果

以下全部为本机真实执行（合成夹具，明确标注 SYNTHETIC，非官方测试案例）：

| 验证 | 结果 |
| --- | --- |
| `scripts/selftest.py` | **PASS 23/23** |
| 合成缺陷样例（5 处注入：1 错 hkl、2 样品名互换、1 错 PDF 号、1 错图例色） | 召回 5/5、精确 5/5（零多余报告），全部 `fixed`，`status=success` |
| 干净样例 | 0  issue、输出 SVG 与输入**逐字节相同**、`status=success` |
| 保全证明 | 65 个元素前后哈希对账，violations=0，曲线 points 逐字节相同；修复 diff 恰好 5 行替换 |
| 导出 | `exporter=provided_tool`（包内 svg2png.py 真实执行），PNG 2000×880 真实落盘 |
| 目检 | 本会话无多模态读图能力，采用像素探针+ASCII 缩略渲染做程序化目检：修复后图例色探针 (214,39,40)=#d62728、(31,119,180)=#1f77b4，双面板布局正确 |
| 确定性 | 同输入同输出目录重跑，figure.svg/figure.png/issues.json/result.json 四产物逐字节一致 |
| 模式别名鲁棒性 | data.json 几乎全部键改名（specimens/sample/colour/pattern{x,y}/reflections{position,miller,value}/pdf_cards{card,sticks}/layout.ticks）后裁决不变，仍 5/5 |
| 降级态 | 缺 data.json：退出码 0、原图不动、`status=partial`、原因入 uncertainty、零臆造 issue |

**仍会失败或有限制**：轴标定失败时几何绑定检查降为 report-only（partial）；
包内转换工具缺失/失败时用内部近似渲染并披露（`export_consistent=false`）；
峰标签密集重叠超出 14px 绑定窗时可能漏绑（报 missing/ambiguous 而非误改）；
未声明颜色且曲线色无法绑定时图例色槽位 ambiguous；单栏极窄版面未单独
做夹具验证（面板发现逻辑与面板数无关，但卡片棒检查默认取最右面板）。

**凭证与合规**：包内无任何账号/令牌；全部为 UTF-8 文本文件；合成示例的
figure.png 不在包内（运行时生成）。
