# clean-standardize-audit

这道题要同时做到规得齐、换得准、合得对、追得回。这份 Skill 先建来源账本，再换算已知单位，再按行身份区分重复抽取、数值冲突和不同条件，最后审计每条变更是否带规则编号和定位。

使用者少做的步骤：对栏目、换单位、判断能否合并、把不敢确认的值单独列出。对应主产物是 `cleaned_table.csv`、`identity_report.json`、`audit.json`、`pending_review.json`。
