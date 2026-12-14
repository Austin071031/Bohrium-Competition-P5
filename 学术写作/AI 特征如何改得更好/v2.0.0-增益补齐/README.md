# ai-feature-rewrite

保真改写 Skill：把科研 Word 稿里圈定的编号段落（E01..E0n，带黄色高亮）改得
没有 AI 味，同时一字不丢事实、条件、引文落点、证据关系与论断力度。

## 适用

- 输入：一份含黄色高亮编号段落的科研 Word 稿，`case.json`、`task.md`、`materials/`。
- 输出：每段一段可直接粘贴的替换稿 + 一段保真核对表，落到 `/app/output/result.json`。
- 不处理：未编号段落；只提到 `E0x` 而无高亮的段落；不含高亮目标段的稿件（报 `failed`）。

## 用法

Harbor 上一条命令（无参数）：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

它抽取目标、写一份安全基线、核验并落盘 `result.json`。要进一步提升去 AI 味儿
效果，改工作文件再重发：

```bash
# 1 看每个目标、它的护栏与基线
python3 /skills/weekly-skill/scripts/run.py extract
# 2 在 /app/work/rewrites.json 里逐条改写（JSON 对象 id -> 替换稿）
# 3 证明改写没丢事实，再落盘
python3 /skills/weekly-skill/scripts/run.py verify && python3 /skills/weekly-skill/scripts/run.py emit
```

本地可覆盖三个目录：

```bash
python3 scripts/run.py --input <case> --work <work> --output <out>
```

退出码：`0` 通过，`1` 有护栏失败（见 `work/fidelity_report.json`），`2` 缺输入。
仅用 Python 3.8+ 标准库。

## 自检

```bash
python3 scripts/selfcheck.py
```

现场生成一个迷你案例，断言：只收录带高亮的编号目标、基线六条护栏全过、核验器
能拒绝被植入的错误（丢数字/丢引文/升级研究状态/写反否定）。

## 依赖与限制

- 只读 Word `document.xml` 文本层；页眉、批注、文本框可能漏读，漏掉的目标写进
  `uncertainties`。
- 基线只做「删引导语 + 删完全重复句」，名词化与重排交给使用者；因此基线常报
  `partial`，直到真做一遍改善。
- 核验器只查事实/引文/否定/状态/边界是否在，不判文笔好不好。

## 版本

- `v2.0.0`（本版）：AI 特征清单 + 六条保真护栏的确定性核验器 + `extract/verify/emit`
  三段式；相对父版本 v1.0.0 探针未做的名词化、重复、拔高与边界保护全部覆盖。
