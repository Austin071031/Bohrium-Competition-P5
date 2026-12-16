# 来源准入闸门

重心在句子进入稿件之前，不在成稿之后重算统计量或核对 DOI。

一条命令：`python3 scripts/admit.py --input <案例目录> --work <工作目录> --output <输出目录>`（`scripts/run.py` 同参数转发）。Harbor 上三个路径分别是 `/input`、`/app/work`、`/app/output`。

`examples/synthetic/` 是合成示例。`python3 scripts/selftest.py` 会真实跑一遍并检查：初稿里的 180 mAh/g 和因果句进不了正文，表里的 151 和 149 同时保留且不选边，以及标题、单位、引用、多 CSV 的回归。
