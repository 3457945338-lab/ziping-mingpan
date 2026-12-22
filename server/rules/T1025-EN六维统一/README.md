# T1025 · English Six-Dimension Unified Report

Status: internal integration pilot. This package does not modify the public
order pages.

## Shared core

`server/app/en_six_dim_report.py` prepares each pair once, then calls six
independent dimension builders:

1. Communication
2. Emotion
3. Values
4. Pace
5. Expression
6. Stability

Stability uses the signed Bazi state model v0.2.2. The other five dimensions
retain their own signed-rule or facts-only logic from T1023/T1024.

## Run

```powershell
& "C:\Users\Admin\AppData\Local\Programs\Python\Python312\python.exe" `
  -X utf8 "tools/透视镜qa/build_en_six_dim_pilot.py" `
  --out "server/rules/T1025-EN六维统一/_产出-pilot"
```

## Current output

- 169 complete English reports.
- 1,014 dimension outputs.
- Three English samples selected by combined coverage.
- Three matching Chinese QA sheets.
- `stats.json` with uniqueness, word counts, tiers, and source counts.

## Rules

- A dimension is never selected by a hard-coded pair id.
- Values and Pace remain facts-only while no rules are signed.
- Rule identifiers never appear in report prose.
- Absolute English determinism terms are rejected.
- Stability v0.2.2 keeps reader-facing conclusions, one weight note, and all
  classical source lines.

## Internal preview endpoint

Set `ENABLE_EN_SIX_DIM_PREVIEW=1` before starting `server/app/serve.py`, then
POST to `/api/en-six-dim/preview`.

```json
{
  "a": {"d": "1990-05-20", "t": "08:30", "c": "beijing", "gender": "female"},
  "b": {"d": "1992-09-12", "t": "20:00", "c": "hangzhou", "gender": "male"}
}
```

The endpoint returns the unified English report, Chinese QA sheet, per-dimension
metadata, and the report version. It does not create an order or persist birth
data.

An internal shadow can be enabled separately:

```text
ENABLE_EN_SIX_DIM_SHADOW=1
EN_SIX_DIM_SHADOW_DIR=/home/ubuntu/app/reports/_six-dim-shadow
```

Each accepted order may then write one private mode-0600 JSON report under that
directory. Email and note are excluded, no public route serves the shadow
files, and a shadow failure does not fail the order.

The current public form does not collect gender. Each shadow file records
`default:female` for A and `default:male` for B when gender is absent. These
must be confirmed before the shadow report can replace customer-facing
delivery.

Before enabling the flag in production, build the flat runtime bundle:

```powershell
& "C:\Users\Admin\AppData\Local\Programs\Python\Python312\python.exe" `
  -X utf8 "tools/透视镜qa/build_en_six_dim_runtime_bundle.py" `
  --out "D:\agent-tools\Codex交付\EN-02-runtime-bundle-20261105"
```

Upload the bundle's `app/` contents to `/home/ubuntu/app/`. The bundle adds the
required QA modules and signed rules while retaining their relative paths.
Enabling the endpoint after uploading only `server/app` is unsupported.

The public order flow still uses the existing service path. Replacing `/order`
and generated report storage is a separate rollout step.
