# 专利与技术文献检索（探针骨架）

这是第五期「文献检索 / 专利与技术文献检索」的开荒探针，不是提分版。技能目录名与 frontmatter `name` 均为 `patent-tech-literature-search`。

## 做什么

读取案例输入里的本地专利著录项、全文/首页摘录和科技论文记录，规范化公开号、申请号、授权号和优先权号（不混用这几类号码），按号码或主题/IPC 在本地语料中检索，仅在本地出现相同族标识或号码核心时归并，并尽快写出带契约字段的 `/app/output/result.json`。不发起在线请求，不编造专利、论文、同族或官方法律状态。

## 一条命令

```bash
python3 /skills/weekly-skill/scripts/run.py
```

默认路径：`--input /input --work /app/work --output /app/output`。

本地夹具：

```bash
python3 scripts/run.py \
  --input /workspace/bohr-p5-kaohuang/work/challenge-ad3e9357/fixture/input \
  --work  /workspace/bohr-p5-kaohuang/work/challenge-ad3e9357/fixture/work \
  --output /workspace/bohr-p5-kaohuang/work/challenge-ad3e9357/fixture/output
```

## 五段职责

1. 分类：识别 `case.json`、`task.md`、专利记录、摘录/PDF、论文和查询文件。
2. 有界机械修复：编码、专利号与 IPC 规范化；坏文件记录后跳过；摘录或 OCR 文本按所见保留。
3. 契约预填：写入全部 `output_contract` 字段和 `case_id`；不能确定的标 `draft`。
4. 交付核验：主文件落盘并可解析。
5. 一条运行命令：上面这一条。

## 限制

本骨架只读本地文件，不做官方登记簿核验，也不做扩展族或权利要求范围等同判断。结果通常是 `partial`，并写明缺什么。示例夹具中的输出只是示例，不是正式案例答案。

## 适用与不适用

- 适用：本地已有专利或技术文献材料，需要一份可追溯的候选集和筛选依据。
- 不适用：实时远程检索、侵权或自由实施结论、绕过访问限制。
