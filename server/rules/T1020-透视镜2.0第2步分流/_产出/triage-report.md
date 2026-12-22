# 透视镜 2.0 · 第 2 步全量分流报告

> 版本：2.0-step2-r1-20261031｜基线：origin/main@e98a0d7｜生成：2026-10-31T18:06:43+08:00

## 结果

- 输入/输出：1998 条；新 rule_id 唯一数 1998。
- 分层：{"advice": 165, "evidence": 1833}。
- 状态：{"needs_review": 697, "reference": 1301}。
- scope：{"advice": 165, "cross_formula": 56, "single_fact": 1777}。
- 心理建议：165 条；其中可计分 0 条。
- 用神空壳降级：113 条。
- 旧编号重复：62 个编号、132 行受影响，其中比首条多出 70 行；已全部重新编号并保留 legacy_ids。
- 同条件多结论：149 组、652 行，未合并结论。
- Christian Astrology：54 条，全部 needs_review。
- Tetrabiblos 第四卷找不到：44 个编号、60 行，全部 needs_review。
- 跨盘条件未机器化：56 条；保留 pair_rule 原文 56 条。
- required 非字符串：0 条；空条件仍为 reference：0 条。
- claim 含绝对化禁词：0 条。

## 口径

- 心理 165 条全部 scope=advice、layer=advice，永不进入命理评分。
- 双人表只有在旧表“成对比对规则”和“成对规则出处”都非空时，才归 cross_formula；其余按 single_fact 作背景。
- 第 2 步只做分流。没有测试和破格审计的规则不得直接标 active，因此本批 active_exact/active_derived 均为 0。
- 原规则表不覆盖；本目录全部为新产物。

## 文件

- rules-v2.jsonl：每行一条 v2 规则。
- id-migration.csv/json：旧编号→新编号、状态与去向。
- conflict-groups.json：同条件多结论分组。
- needs-review.jsonl：待人工或后续门禁处理的规则。
- quote-check-used.csv：本次分流采用的第 1 步逐条引文核对结果。
- triage-summary.json：完整计数。
- validation.json：1998 条不丢不重等硬校验结果。
