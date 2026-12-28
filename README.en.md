# Ziping Mingpan · Open-source Four Pillars chart & evidence engine

[简体中文](./README.md) · **English**

> A traditional Chinese Four Pillars (Bazi) learning tool that keeps its explanations close to verifiable facts and classical sources.

[![License: MIT](https://img.shields.io/badge/code-MIT-blue.svg)](./LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://www.python.org/)

**Website** · [ziping.twocharts.app](https://ziping.twocharts.app/?from=gh-readme)　**Privacy** · [Privacy & disclaimer](https://ziping.twocharts.app/privacy)　**Community** · [Issues](https://github.com/3457945338-lab/ziping-mingpan/issues) · [Discussions](https://github.com/3457945338-lab/ziping-mingpan/discussions)

![Home page](docs/screenshot-home-en.png)

Ziping Mingpan is an open-source learning tool for reading Four Pillars charts. The home page introduces a teaching sample chart, and the form includes an optional manual "Use Example Details" button for quick exploration; real charts always require solar birth date, local time and birthplace. Then inspect the facts, the rule behind a statement, and the classical source it points to.

## What it does

- Four Pillars charting: year, month, day and hour pillars, Ten Gods, hidden stems, Luck Cycles, annual/monthly cycles and solar-term data.
- Global locations & true solar time: built-in catalog of **605** birthplaces (**389** prefecture-level and above cities across China, Hong Kong, Macau and Taiwan, plus **216** international country and regional timezone entries covering **220** timezones) with bilingual search.
- Bilingual UI & reports (Simplified Chinese / English): automatically detects the browser language with a top-bar `EN / 中文` switcher across landing pages, chart forms, 13-topic single/two-chart reports and tools.
- Single-chart and two-chart views.
- Evidence: chart facts, rule references and classical Chinese source text. The bundled corpus currently has **4,732** curated segments and **405** citation cards.
- Explanations across 13 topics, from chart overview and character to relationships, career, wealth, health, family and more.
- Report export and print.
- Canonical entries & bookmarks: direct landing page `/`, canonical app routes `/app/` `/app/form` `/app/single` `/app/pair` `/app/evidence` `/app/tools/*` `/app/facts/` (keeping `/preview/g6c/*` compatible for older bookmarks), channel landing pages (`/go/<channel>`), and bilingual `/privacy`.
- Runs locally: core charting and evidence reading need no cloud account.

## Run locally

Requires Python **3.12+** (Windows, macOS or Linux).

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
python run_local.py
```

Open <http://127.0.0.1:8787/>. The launcher uses a temporary database and access log and removes them on exit; no secret needs to be prepared. To use another port:

```bash
python run_local.py 8790
```

For production hardening and deployment, read [the operations manual](./docs/Wave5B-公网生产加固与运维手册.md) and [`deploy/wave5b-prod/`](./deploy/wave5b-prod/). Inject production secrets through environment variables only — never commit them.

## Data and evidence

- Runtime corpus: `zhiming-data/g8-04-corpus-v2/` (`manifests/`, `segments/`, `citations/`, `attribution/`).
- Sources and licences: the classical texts are treated as public domain; the transcription based on Chinese Wikisource pages is used under **CC BY-SA 4.0**. Per-volume oldid and SHA-256 values are in [ATTRIBUTION.md](./zhiming-data/g8-04-corpus-v2/attribution/ATTRIBUTION.md) and [NOTICE.jsonl](./zhiming-data/g8-04-corpus-v2/attribution/NOTICE.jsonl).
- This repository ships the five core corpus files needed to run the site; larger data releases will follow.

## Scope

This repository contains the **Ziping Mingpan** product: charting engine, pages and entries, rule and evidence corpus, deployment templates, backup tool and build script.

It does **not** contain production secrets, real user data, server logs or databases, or unrelated material from other older projects. Those must never be committed to a public repository.

## Licence

- Code: **MIT**, see [LICENSE](./LICENSE).
- Original documentation and data: **CC BY 4.0**, unless stated otherwise.
- Classical corpus: used under the source terms described above, with attribution kept.

## Contributing

- For a charting or evidence issue, include a reproducible example, the settings used and the expected result. Remove real birth dates, names and contact details from public reports.
- Corrections, tests, documentation and source references are welcome. Read [CONTRIBUTING.md](./CONTRIBUTING.md) before opening an issue or pull request.
- Please do not put real birth details or private reports into issues, screenshots or commits.

## Disclaimer

This project is for learning about traditional culture. It is not medical, legal, financial or life-decision advice, and it makes no claim of predictive accuracy. Sample charts are fictional; do not infer anything about a real person from them.

## Status

- `v0.1.4`: unified warm paper, ink and vermilion editorial styling across the landing page (asymmetric hero and three-column guide), main app (defaulting to paper theme with ink toggle), chart fact map, and privacy page, with refined English typography and 390/320 narrow-screen alignment.
- `v0.1.3`: finished-product polish — single-step landing CTA to `/app/form`, canonical `/app/` routes (keeping `/preview/g6c/*` bookmarks working), full bilingual `/privacy` with international crisis resources, English document titles, Luck Cycle and Q&A drawer layout fixes, `/favicon.ico`, 1200×630 Open Graph cover, bilingual offline page, versioned static asset caching, optional manual "Use Example Details" button (never auto-prefilled), and retirement of public `/legacy` and personal email links.
- `v0.1.2`: added site-wide English/Chinese auto-detection and `EN / 中文` toggle, expanded the birthplace catalog to **605** locations across **220** timezones, and enforced mandatory birth date, time and place across all entrypoints (including `/legacy` and tool pages).
- `v0.1.1`: birth date, time and place are required for a chart; prefilled sample values and automatic sample-report loading are removed; the fixed home example is only a teaching sample.
- `v0.1.0`: public runtime code, classical evidence corpus, deployment templates and backup tool.
- Next: full regression tests and CI, further data releases, and ongoing bilingual refinements. Suggestions are welcome in Discussions.

## Acknowledgements

- The editors and transcribers of the Chinese Wikisource texts; see [ATTRIBUTION.md](./zhiming-data/g8-04-corpus-v2/attribution/ATTRIBUTION.md) for versions and checksums.
- Everyone who wants to treat traditional astrology as checkable knowledge rather than a black box.
