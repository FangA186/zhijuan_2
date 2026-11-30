# 知卷生产部署套件（Ubuntu 24.04 单机标准）

目录结构：
- `docker-compose.prod.yaml`：仅监听 `127.0.0.1` 的 PostgreSQL 18 + RabbitMQ 4
- `.env.prod.example`：生产环境变量模板（复制到 `/opt/zhijuan/.env`，`chmod 600`）
- `systemd/`：`zhijuan-api`、`zhijuan-worker`、`zhijuan-scheduler` 守护进程配置
- `Caddyfile.example`：`zhijuan.vip` + `api.zhijuan.vip` 自动 HTTPS 反代配置
- `migrate-db.sh`：按序幂等执行 `database/001_*.sql` 迁移并记账到 `schema_migrations`
- `backup-db.sh`：PostgreSQL 压缩备份（默认保留 14 天，放 `/opt/zhijuan/backups/`）
- `deploy.sh`：一键发布脚本（备份 → 拉代码 → 起容器与迁移 → 装依赖与构建 → 重启服务 → 健康检查）

## 首次部署

```bash
# 1. 拉取代码到 /opt/zhijuan
git clone git@github.com:FangA186/zhijuan_2.git /opt/zhijuan
cd /opt/zhijuan

# 2. 创建生产环境变量与密钥目录（仅保存在服务器，不入 Git）
cp deploy/.env.prod.example /opt/zhijuan/.env
chmod 600 /opt/zhijuan/.env
mkdir -p /opt/zhijuan/secrets && chmod 700 /opt/zhijuan/secrets
# 编辑 /opt/zhijuan/.env 填入真实强密码与密钥

# 3. 执行首次发布
bash deploy/deploy.sh main

# 4. 配置每日凌晨 03:30 自动备份数据库（crontab -e）
# 30 3 * * * /opt/zhijuan/deploy/backup-db.sh >> /opt/zhijuan/logs/backup.log 2>&1
```

## ICP 备案通过后开启 HTTPS

确认 `zhijuan.vip` 与 `api.zhijuan.vip` 的 DNS A 记录指向服务器公网 IP 后：

```bash
sudo cp /opt/zhijuan/deploy/Caddyfile.example /etc/caddy/Caddyfile
sudo systemctl enable --now caddy
curl -fsS https://api.zhijuan.vip/v1/health
```

## 日常发版与回滚

```bash
# 发版（可传分支名或 Git Tag）
bash /opt/zhijuan/deploy/deploy.sh v1.4.1

# 查看日志
journalctl -u zhijuan-api -n 100 --no-pager
journalctl -u zhijuan-worker -n 100 --no-pager

# 回滚代码到上一个版本
cd /opt/zhijuan && git checkout <PREV_SHA>
sudo systemctl restart zhijuan-api zhijuan-worker zhijuan-scheduler
```
