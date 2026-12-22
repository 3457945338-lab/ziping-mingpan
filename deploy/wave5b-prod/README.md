# Wave 5B 公网生产加固模板说明

本目录仅存放**纯占位符生产配置模板**，不含任何真实密钥、域名、公网 IP 或用户数据。

## 文件清单

1. `Caddyfile.example` — Caddy 反向代理模板（推荐：自动申请续签 HTTPS、单层覆写客户端真实 IP、封禁 `/bridge*`、限制请求体、下发安全头）。
2. `nginx-ziping.conf.example` — Nginx 反向代理模板（TLS 1.2/1.3、HTTP 301→HTTPS、HSTS、基础 `limit_req` 防洪、单层覆写 `X-Real-IP`/`X-Forwarded-For`、封禁 `/bridge`）。
3. `ziping.env.example` — 生产环境变量模板（含 64 位随机密钥生成命令与必填说明）。
4. `ziping.service.example` — Systemd 非 `root` 专用用户（`ziping`）最小权限服务单元模板。

完整的大白话部署、备份、恢复演练与上云前核对步骤，请阅读仓库文档：`docs/Wave5B-公网生产加固与运维手册.md`。
