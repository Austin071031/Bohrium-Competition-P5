# CHANGELOG

## v1.1.0-补检实证

- 只改一条：`scripts/run.py` 的 `supplementary()` 中，补检命中必须落在组织方本地导入记录中真实存在的记录上。漏检参考条目在本地库中找不到对应记录时，不再拿参考条目自身去匹配新查询（旧逻辑必然自命中，伪造一次补检命中并虚报遗漏下降），而是保留为残余漏检，维持 `not_in_local_corpus` 归因。
- `misses_decreased` 现在只在漏检数真实下降且新增命中全部有本地记录背书时为真；`coverage_rate_after_supplement` 不再被幽灵命中抬高。
- SKILL.md / README.md 同步说明该约束；其余流水线、输出字段与契约预填不变。
- 附带开发用检查 `checks/check_supplementary_hits.py` 与失败夹具 `checks/fixtures/ghost-supplementary/`（均标明 EXAMPLE，不进入提交包）。
