# T1021 · 透视镜 2.0 第 3 步：20 条样板

依据 `D02-R3`、合同 v0.3.2 与《第3步-20条样板规格与验收 v0.3》。

## 交付

- `_归档/`：旧 20 条候选名单，原样移入，不删除。
- `_产出/rules-v2-step3.jsonl`：rules-v2 r1 的 1998 条 + 新 20 条样板，共 2018 条。
- `_产出/samples-v1.json`：沟通 7 / 安全感 7 / 稳定性 6。
- `_产出/test-results.jsonl`：80 个测试的实际结果。
- `tests/rules/samples-v1.jsonl`：80 个测试输入。
- `_产出/acceptance/`：船长 `check_samples.py` 验收结果。
- `_产出/sample-report.md`：配额、来源与测试分布说明。
- `samples-review.jsonl`：20 条样板的前后原文、`pair_in_quote` / `claim_supported` 理由；`by` 留空待船长签字。
- `facts-registry.json`：样板用到的每个 `A.` / `B.` 字段和真实取值函数。

## 复现

```bash
python tools/透视镜qa/prepare_sample_library.py \
  <canonical-20261031> .tmp/canonical-lib-step3

python tools/透视镜qa/build_samples_v1.py \
  --base-rules server/rules/T1020-透视镜2.0第2步分流/_产出/rules-v2.jsonl \
  --canonical <canonical-20261031> \
  --rules-out server/rules/T1021-透视镜2.0第3步样板/_产出/rules-v2-step3.jsonl \
  --samples-out server/rules/T1021-透视镜2.0第3步样板/_产出/samples-v1.json \
  --tests-out tests/rules/samples-v1.jsonl \
  --results-out server/rules/T1021-透视镜2.0第3步样板/_产出/test-results.jsonl \
  --report-out server/rules/T1021-透视镜2.0第3步样板/_产出/sample-report.md \
  --review-out samples-review.jsonl \
  --facts-out facts-registry.json \
  --births-out tests/rules/births-v1.json

python tools/透视镜qa/check_samples.py \
  --v2 server/rules/T1021-透视镜2.0第3步样板/_产出/rules-v2-step3.jsonl \
  --samples server/rules/T1021-透视镜2.0第3步样板/_产出/samples-v1.json \
  --tests tests/rules/samples-v1.jsonl \
  --results server/rules/T1021-透视镜2.0第3步样板/_产出/test-results.jsonl \
  --library .tmp/canonical-lib-step3 \
  --review samples-review.jsonl \
  --facts facts-registry.json \
  --births tests/rules/births-v1.json \
  --repo-root . \
  --out server/rules/T1021-透视镜2.0第3步样板/_产出/acceptance
```

D02-R3 机器门禁：`samples=20`、`tests=80`、`non_signature_errors=0`。船长签字前应只剩 20 个 `signature_errors`，因此 `pass=false` 是预期的；签字齐全后才要求 `errors=0`、`pass=true`。
