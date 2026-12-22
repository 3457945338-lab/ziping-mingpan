# Wave 5B 公网生产加固与运维手册（大白话版）

> **状态提示**：本手册属于 **Wave 5B（`$0` 本地生产加固阶段）** 交付资产。当前 `G9 / 公网部署 / 开源 / 对外推广` 仍处于锁定状态；正式上云前须等独立门禁复审通过并由项目负责人另行审批云主机与域名预算。本文所有域名、路径与密钥均为占位示例。

---

## 一、这套生产架构怎么保护站点（人话版）

1. **后端不直接暴露公网**：Python 服务（`serve.py`）只监听本机 `127.0.0.1:8787`，公网流量必须先经过门卫（Caddy 或 Nginx 反向代理），由门卫完成 HTTPS 加密、大包拦截和第一层防洪限流。
2. **真实 IP 防伪造**：门卫会直接用访客真实的连接地址覆写 `X-Real-IP` / `X-Forwarded-For`；同时 `serve.py` 只信任白名单里的门卫（默认 `127.0.0.1,::1`），哪怕攻击者在请求头里自己塞一堆假 IP，也会从右往左剥离并识别真实来源，绕不开限流。
3. **启动硬卡（Fail-Fast）**：只要开了 `ZIPING_ENV=production`，如果忘记配 `G8_01_HASH_KEY`、密钥少于 32 字节、或还是 `changeme` / `REPLACE_WITH...` 这类占位字样，服务直接拒绝启动，避免带着弱密钥上线。
4. **Cookie 与全站安全头**：生产模式下登录 Cookie 强制带 `Secure`（只在 HTTPS 传）、`HttpOnly`（前端脚本读不到）和 `SameSite=Lax`（防跨站冒充）；所有页面默认带防嗅探、防 iframe 嵌套、防外链泄漏的响应头与内容安全策略（CSP）。
5. **关闭调试入口与报错脱敏**：生产模式下 `/bridge` 本地桥接默认返回 `404`，所有异常分支只返回脱敏人话提示，绝不把内部路径或堆栈吐给访客。

---

## 二、准备生产环境变量（绝不进 Git）

1. 创建专用非 `root` 系统账号与隔离目录：
   ```bash
   sudo useradd --system --home /opt/ziping --shell /usr/sbin/nologin ziping
   sudo mkdir -p /etc/ziping /opt/ziping /var/lib/ziping /var/log/ziping /var/backups/ziping
   sudo chown -R ziping:ziping /var/lib/ziping /var/log/ziping /var/backups/ziping
   sudo chmod 750 /var/lib/ziping /var/log/ziping /var/backups/ziping
   ```
2. 生成两把**互相独立**的 64 位随机十六进制强密钥（分别给 `G8_01_HASH_KEY` 和 `ZIPING_BACKUP_KEY`）：
   ```bash
   python3 -c "import secrets; print(secrets.token_hex(32))"
   python3 -c "import secrets; print(secrets.token_hex(32))"
   ```
3. 复制模板并填写真实值：
   ```bash
   sudo cp /opt/ziping/deploy/wave5b-prod/ziping.env.example /etc/ziping/ziping.env
   sudo chown root:ziping /etc/ziping/ziping.env
   sudo chmod 640 /etc/ziping/ziping.env
   # 编辑 /etc/ziping/ziping.env，替换域名与两把随机密钥；
   # 如需在隐私与免责声明页展示联系邮箱，可按需配置 ZIPING_CONTACT_EMAIL=privacy@your-domain.example.com（替换占位邮箱）
   ```

---

## 三、反向代理二选一（Caddy 或 Nginx）

### 方案 A：Caddy（推荐，省心自动续签 HTTPS）
- 适合单机部署：自动申请并续签 Let's Encrypt 证书，自动把 HTTP 跳到 HTTPS。
- **外层限流提醒**：Caddy 核心未内置请求速率限制，上云若选 Caddy，建议在云防火墙/CDN 边缘层或使用带限流插件（如 `caddy-ratelimit`）的 Caddy 构建补齐外层限流；模板中已用 `?Referrer-Policy` 保护 `/share/*` 的 `no-referrer` 不被降级。
- 复制 `deploy/wave5b-prod/Caddyfile.example` 到 `/etc/caddy/Caddyfile`，把 `your-domain.example.com` 换成你的正式域名后重载 Caddy：
  ```bash
  sudo caddy validate --config /etc/caddy/Caddyfile
  sudo systemctl reload caddy
  ```

### 方案 B：Nginx（适合已有 Nginx 的服务器）
- 模板已配置 `proxy_hide_header` 避免与上游重复下发全站安全头，并原样透传上游 `Referrer-Policy`（保护 `/share/*` 的 `no-referrer`）；若服务器为 Nginx 1.25+，可按模板注释将 `listen 443 ssl http2;` 改为 `listen 443 ssl; http2 on;`。
- 复制 `deploy/wave5b-prod/nginx-ziping.conf.example` 到 `/etc/nginx/conf.d/ziping.conf`，替换域名与证书路径后检验并重载：
  ```bash
  sudo nginx -t
  sudo systemctl reload nginx
  ```

---

## 四、部署瘦身包与启动 Systemd 服务

1. **在本地构建瘦身部署包并完成冷启动自检**（输出路径必须位于 Git 仓库之外，严禁把部署包提交进仓库）：
   ```bash
   python3 tools/build_prod_bundle.py --out-dir /tmp/ziping-release-staging --self-check
   ```
   - 构建器只打入生产运行必需的 `server/`、`deploy/wave5b-prod/`、`tools/g8_01_backup.py` 与轻量古籍语料 4 项（共 5 个文件，解压后总大小远低于 `60 MB`），自动排除 `docs/`、`tests/`、扫描影印件、临时库、日志与密钥文件。
   - `--self-check` 会自动在独立临时目录解包，用 `ZIPING_ENV=production` 拉起服务并核验首页、隐私页、古籍语料接口（`4732` 段 / `405` 引证）及 `/bridge` 封禁，测完自动停机清场。
2. **上传并解压到 `/opt/ziping`**，安装服务单元（若在虚拟环境 venv 中安装 `cryptography` 等依赖，请将 `ziping.service` 的 `ExecStart` 与下方定时备份 cron 中的 `/usr/bin/python3` 同步替换为 venv 路径，如 `/opt/ziping/.venv/bin/python3`）：
   ```bash
   sudo cp /opt/ziping/deploy/wave5b-prod/ziping.service.example /etc/systemd/system/ziping.service
   sudo systemctl daemon-reload
   sudo systemctl enable --now ziping.service
   sudo systemctl status ziping.service
   ```

---

## 五、SQLite 在线加密热备与恢复演练

`tools/g8_01_backup.py` 使用 SQLite 官方在线 `backup()` 接口先导出一致快照（不影响在线写入，不拷贝损坏的半截 WAL 文件），再用 `PBKDF2-HMAC-SHA256`（`>= 200,000` 次迭代）派生密钥并通过 `AES-256-GCM` 认证加密生成 `.zpbk` 文件与 `.sha256` 校验文件。

### 1. 手动执行一次热备与校验
```bash
# 从受保护环境文件读取 ZIPING_BACKUP_KEY，切勿把密钥直接写在命令行参数里
set -a && source /etc/ziping/ziping.env && set +a

python3 /opt/ziping/tools/g8_01_backup.py backup \
  --db /var/lib/ziping/g8_01.sqlite3 \
  --out-dir /var/backups/ziping \
  --retain 14

python3 /opt/ziping/tools/g8_01_backup.py verify \
  --backup /var/backups/ziping/<最新文件名>.zpbk
```

### 2. 配置每日定时备份（cron 示例，以 `ziping` 用户运行）
```cron
# 每天凌晨 03:15 执行一次加密热备，保留最近 14 份
15 3 * * * /bin/bash -lc 'set -a && source /etc/ziping/ziping.env && set +a && /usr/bin/python3 /opt/ziping/tools/g8_01_backup.py backup --db /var/lib/ziping/g8_01.sqlite3 --out-dir /var/backups/ziping --retain 14 >> /var/log/ziping/backup.log 2>&1'
```

### 3. 定期恢复演练步骤（建议每月演练一次）
1. **恢复到临时文件**（不要直接覆盖线上库）：
   ```bash
   python3 /opt/ziping/tools/g8_01_backup.py restore \
     --backup /var/backups/ziping/<最新文件名>.zpbk \
     --dest /tmp/ziping-restore-drill.sqlite3
   ```
   工具会自动解密、验证密文完整性并运行 `PRAGMA integrity_check == ok`。
2. **核对记录数后立即删除明文演练文件**：
   ```bash
   rm -f /tmp/ziping-restore-drill.sqlite3
   ```
3. **故障真正回滚时**：先 `sudo systemctl stop ziping.service`，再加 `--force` 恢复到 `/var/lib/ziping/g8_01.sqlite3`，确认属主为 `ziping:ziping` 后重启服务。

---

## 六、上云前最终检查清单

- [ ] 正式域名解析生效，HTTPS 证书有效，HTTP 访问自动 301/308 跳转 HTTPS。
- [ ] `ziping.env` 权限为 `640` 且属主 `root:ziping`，两把密钥均为 `secrets.token_hex(32)` 新生成，Git 仓库内零真实密钥。
- [ ] `ZIPING_ENV=production`、`ZIPING_BIND_HOST=127.0.0.1`、`ENABLE_LOCAL_BRIDGE=0`、`ZIPING_FORCE_SECURE_COOKIE=1` 全部生效。
- [ ] 公网访问 `/bridge` 与 `/bridge/health` 返回 `404`；访问 `/preview/g6c/privacy` 与 `/privacy` 返回 `200` 且显示完整中文免责声明。
- [ ] 响应头包含 `Strict-Transport-Security`、`X-Content-Type-Options: nosniff`、`X-Frame-Options: DENY`、`Referrer-Policy`、`Permissions-Policy` 与 `Content-Security-Policy`。
- [ ] 注册/登录返回的 `Set-Cookie` 包含 `Secure`、`HttpOnly`、`SameSite=Lax`。
- [ ] `/api/g8-04/corpus/summary` 返回 `available: true`、`segments_count: 4732`、`citations_count: 405`。
- [ ] 至少完成一次真实加密备份、`verify` 校验与临时目录 `restore` 演练，并将备份密钥离线妥善保管。
