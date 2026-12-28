# 子平命盘 · 开源四柱排盘与证据引擎

**简体中文** · [English](./README.en.md)

> 把八字排盘和解读，落回能核对的事实与出处。

[![License: MIT](https://img.shields.io/badge/code-MIT-blue.svg)](./LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://www.python.org/)

**官网** · [ziping.twocharts.app](https://ziping.twocharts.app/?from=gh-readme)　**隐私说明** · [隐私与免责声明](https://ziping.twocharts.app/privacy)　**参与** · [Issues](https://github.com/3457945338-lab/ziping-mingpan/issues) · [Discussions](https://github.com/3457945338-lab/ziping-mingpan/discussions)

![首页示例](docs/screenshot-home.png)

子平命盘是一个面向普通人的四柱八字学习工具：先学会看懂一张盘，再查看每个判断的事实依据和古籍出处。首页展示教学示例盘，排盘页提供可选的手动“填入示例生辰”体验按钮；正式排盘需要填写完整的出生日期、时间与地点，在线版本不要求先登录。

## 能做什么

- **排盘**：年、月、日、时四柱，天干地支、十神、藏干、大运、流年、流月与节气信息。
- **全球地点与真太阳时**：内置 **605 个**出生地点（中国大陆、港澳台 **389 个**地级及以上城市，海外 **216 项**国家与跨时区条目，覆盖 **220 个**时区），支持中英文检索与真太阳时换算。
- **中英双语**：按浏览器语言自动识别简体中文或英文界面，右上角随时手动切换 `EN / 中文`；13 维单盘/双盘解读、入口页与工具页均支持双语输出。
- **单盘 / 双盘**：单人细盘、双盘对照。
- **证据**：按维度查看命盘事实、规则依据与古籍原文；当前语料包含 **4,732 段**整理文本和 **405 张**引证卡。
- **解读**：按 13 个主题展开（命格总览、性格与行为、感情与亲密、事业与职业、财富与资源、健康与节律、家庭与手足、子女与照护、迁移与变化、人际与网络、居家与环境、内在与意义、父母与权威）。
- **导出**：报告导出与打印。
- **正式入口与渠道承接**：网站直达 `/`、主应用正式路由 `/app/` `/app/form` `/app/single` `/app/pair` `/app/evidence` `/app/tools/*` `/app/facts/`（同时保留 `/preview/g6c/*` 旧书签兼容）、渠道承接页 `/go/<channel>` 与手机主屏入口。
- **本地优先**：核心排盘、证据阅读与页面可以在本机运行，不需要云端账号。

## 本地运行

需要 Python **3.12+**（Windows、macOS、Linux 均可）。

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
python run_local.py
```

然后打开 <http://127.0.0.1:8787/>。`run_local.py` 会使用临时数据库和临时访问日志，并在退出后清除；不需要准备密钥。更换端口：

```bash
python run_local.py 8790
```

如果要运行在生产模式，请先阅读 [公网生产加固与运维手册](./docs/Wave5B-公网生产加固与运维手册.md) 和 [`deploy/wave5b-prod/`](./deploy/wave5b-prod/)。生产环境的密钥只能用环境变量注入，绝不要提交进仓库。

## 数据与证据

- 线上轻量语料：`zhiming-data/g8-04-corpus-v2/`（`manifests/`、`segments/`、`citations/`、`attribution/`）。
- 来源与许可：古籍原文按公版处理；整理所依据的中文维基文库页面文字按 **CC BY-SA 4.0** 使用，逐卷 oldid 与 SHA-256 见 [ATTRIBUTION.md](./zhiming-data/g8-04-corpus-v2/attribution/ATTRIBUTION.md) 与 [NOTICE.jsonl](./zhiming-data/g8-04-corpus-v2/attribution/NOTICE.jsonl)。
- 本仓库只带运行所需的 5 个核心语料文件；更大规模的数据版本会在后续 Release 中发布。

## 仓库范围

本仓库是**子平命盘**这个产品：排盘引擎、页面与入口、规则与证据语料、部署模板、备份工具和构建脚本。

**不放进仓库的内容**：运行密钥、真实用户数据、服务器日志与数据库，以及和子平命盘无关的旧项目资料。任何开源仓库都不应提交这些内容；这不是把产品核心留作闭源。

## 许可证

- 代码：**MIT**，见 [LICENSE](./LICENSE)。
- 我们原创的文档与数据：除另有说明外，按 **CC BY 4.0** 使用。
- 古籍语料：按[数据与证据](#数据与证据)中的来源许可使用并保留署名。

## 参与

- 发现排盘或证据问题：请附可复现的示例、设置和预期结果；公开反馈时请隐去真实生日、姓名和联系方式。
- 欢迎补充测试、文档、出处与修正；提 Issue 或开 PR 前请先看 [CONTRIBUTING.md](./CONTRIBUTING.md)。
- 不要在 Issue、截图或提交里放入真实出生资料和私人报告。

## 免责声明

本项目用于传统文化学习与示例。内容不构成医疗、法律、投资或人生重大决定的建议，也不承诺预测结果的准确性。示例盘为虚构样例，请勿据此推断真实个人。

## 当前状态

- `v0.1.3`：成品门面与体验打磨——首屏一步直达排盘表单，启用正式 `/app/` 路由并兼容旧书签；全面补齐双语 `/privacy` 隐私页（含国际危机援助指引）、英文标签页标题与大运/追问抽屉排版；补齐 `/favicon.ico`、1200×630 分享封面图、双语离线提示与静态资源版本化缓存；表单提供手动点击的「填入示例生辰」体验按钮（不自动预填），并下线公开站 `/legacy` 旧页与个人邮箱。
- `v0.1.2`：上线全站中英双语自动识别与切换（`EN / 中文`）；出生地点扩充至 **605 个**（覆盖 **220 个**时区）；所有新旧入口与工具页统一强制填写出生日期、出生时间与出生地点，移除全部「跳过时辰」旧逻辑。
- `v0.1.1`：排盘表单必须填写出生日期、时间与地点；移除样例默认值和自动加载样例报告；首页固定示例盘仅作教学演示。
- `v0.1.0`：公开运行代码、古籍证据语料、部署模板与备份工具。
- 后续：补上完整回归测试与 CI、继续整理数据版本与多语种细节优化；欢迎在 Discussions 里提建议。

## 致谢

- 古籍原文与中文维基文库的整理、校订者；具体版次与校验值见语料的 [ATTRIBUTION.md](./zhiming-data/g8-04-corpus-v2/attribution/ATTRIBUTION.md)。
- 以及所有愿意把传统命理当作可核对知识、而不是黑箱来一起改进的人。
