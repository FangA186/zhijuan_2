# 知卷生产部署套件（全 Docker Compose + GitHub Actions CI/CD）

## 架构说明
- **CI/CD（方案 B）**：GitHub Actions 在免费云端 Runner 上执行离线检查与前端构建（`apps/web/dist`），通过 SSH `rsync` 同步干净代码与前端产物到服务器 `/opt/zhijuan`，然后触发服务器执行 Docker Compose 全容器构建与滚动启动。
- **服务器容器清单**（[docker-compose.prod.yaml](./docker-compose.prod.yaml)）：
  - `postgres`（PostgreSQL 18）、`rabbitmq`（RabbitMQ 4）—— 仅监听 `127.0.0.1`
  - `api`、`worker`、`scheduler` —— 复用 [Dockerfile.backend](./Dockerfile.backend)（内置 Python 3.12 + LibreOffice + Poppler + 中文字体 + ffmpeg；首次构建缓存系统层，后续改代码仅 10～20 秒）
  - 宿主机 **Caddy** 统一对外提供 `80/443` 自动 HTTPS（托管 `/opt/zhijuan/apps/web/dist` 并反代 `127.0.0.1:8000`）

## 一次性初始化（只需做一次）

### 1. 在 GitHub 仓库配置 3 个 Actions Secrets
进入 GitHub 仓库 → `Settings → Secrets and variables → Actions → New repository secret`：
- `SERVER_HOST`：服务器公网 IP（如 `49.234.197.7`）
- `SERVER_USER`：`ubuntu`
- `SERVER_SSH_KEY`：专用部署 SSH 私钥完整内容（`-----BEGIN OPENSSH PRIVATE KEY-----` 开头）

### 2. 在服务器创建生产 `.env`（仅存服务器，不入 Git）
```bash
mkdir -p /opt/zhijuan/secrets && chmod 700 /opt/zhijuan/secrets
# 将 deploy/.env.prod.example 复制为 /opt/zhijuan/.env 并填入强密码与真实密钥
chmod 600 /opt/zhijuan/.env
```

### 3. 配置每日凌晨数据库自动备份（可选，推荐）
```bash
# crontab -e 加入：
30 3 * * * /opt/zhijuan/deploy/backup-db.sh >> /opt/zhijuan/logs/backup.log 2>&1
```

## 日常自动发布
满足以下任意一种方式即自动触发 `.github/workflows/deploy.yml`：
1. **手动点击**：在 GitHub → `Actions` → `部署到生产服务器（Docker Compose）` → `Run workflow`
2. **打版本 Tag**：`git tag v1.4.1 && git push origin v1.4.1`

## ICP 备案通过后开启 HTTPS
确认 `zhijuan.vip` 与 `api.zhijuan.vip` 的 DNS A 记录指向服务器公网 IP 后：
```bash
sudo cp /opt/zhijuan/deploy/Caddyfile.example /etc/caddy/Caddyfile
sudo systemctl enable --now caddy
curl -fsS https://api.zhijuan.vip/v1/health
```

## 常用排查命令（在服务器执行）
```bash
cd /opt/zhijuan
docker compose --env-file .env -f deploy/docker-compose.prod.yaml ps
docker compose --env-file .env -f deploy/docker-compose.prod.yaml logs -f --tail=100 api worker
```
