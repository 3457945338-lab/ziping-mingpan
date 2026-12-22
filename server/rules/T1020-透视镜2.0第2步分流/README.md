# T1020 · 透视镜 2.0 第 2 步全量分流

本目录是 `D01`（2026-10-31）的独立产物，不覆盖 T1015/T1016/T1017 原表。
当前产物已按 D01-R1 和合同 v0.3.1 补充返工，并通过 `check_triage.py`。

重跑：

```bash
python tools/透视镜qa/triage_rules_v2.py \
  --csv docs/透视镜/透视镜-规则数据体检清单-20261031.csv \
  --single server/rules/T1017-单人六维蒸馏/_产出/单人六维规则表-古籍侧.json \
  --pair server/rules/T1015-六维分换有出处规则/规则表-六维.json \
  --yongshen server/rules/T1016-用神篇原料/_产出/用神规则-汇总.json \
  --canonical G:/packs/classics/canonical-20261031 \
  --contract docs/透视镜/透视镜2.0-第0步-规则与报告合同v2-船长-20261031-v0.3.md \
  --tetrabiblos-report docs/透视镜/第1步试跑记录-Tetrabiblos引文核对-船长-20261031.md \
  --quote-results <第1步 quote_check.csv> \
  --out server/rules/T1020-透视镜2.0第2步分流/_产出
```

`--quote-results` 可不传；传了会优先采用第 1 步逐条核对结果。
传了以后会原样保存为 `_产出/quote-check-used.csv`，便于船长复核。

验收：

```bash
python tools/透视镜qa/test_triage_rules_v2.py
```

硬门槛：1998 条一条不丢、不重复；新 rule_id 唯一；心理 165 条全部只进 advice；第 2 步不提前激活任何规则。
