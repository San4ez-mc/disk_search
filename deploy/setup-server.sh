#!/usr/bin/env bash
# =============================================================================
# setup-server.sh — первісне налаштування VPS на ukraine.com.ua
# Запускати один раз від root або sudo-користувача
# Використання: bash setup-server.sh
# =============================================================================

set -euo pipefail

NGINX_SITES="/etc/nginx/sites-available"
NGINX_ENABLED="/etc/nginx/sites-enabled"
PROJECTS_ROOT="/srv"

echo "=============================="
echo " Drive AI — Server Setup"
echo "=============================="

# --- 1. Оновлення системи ---
echo "[1/6] Оновлення пакетів..."
apt-get update -qq
apt-get upgrade -y -qq

# --- 2. Встановлення залежностей ---
echo "[2/6] Встановлення nginx, certbot, git, curl..."
apt-get install -y -qq \
    nginx \
    certbot \
    python3-certbot-nginx \
    git \
    curl \
    ufw \
    htop \
    unzip

# --- 3. Встановлення Docker ---
echo "[3/6] Встановлення Docker..."
if ! command -v docker &>/dev/null; then
    curl -fsSL https://get.docker.com | sh
    systemctl enable docker
    systemctl start docker
else
    echo "  Docker вже встановлено, пропускаємо."
fi

# Docker Compose plugin
if ! docker compose version &>/dev/null; then
    apt-get install -y -qq docker-compose-plugin
fi

# --- 4. Налаштування UFW (firewall) ---
echo "[4/6] Налаштування firewall..."
ufw --force reset
ufw default deny incoming
ufw default allow outgoing
ufw allow OpenSSH
ufw allow 'Nginx Full'
ufw --force enable

# --- 5. Базова структура директорій ---
echo "[5/6] Створення структури директорій..."
mkdir -p "$PROJECTS_ROOT"
mkdir -p "$NGINX_SITES"
mkdir -p "$NGINX_ENABLED"

# Видалення дефолтного nginx сайту
rm -f "$NGINX_ENABLED/default"

# Головний nginx.conf — підключає всі vhost-и
cat > /etc/nginx/nginx.conf <<'NGINXMAIN'
user www-data;
worker_processes auto;
pid /run/nginx.pid;
include /etc/nginx/modules-enabled/*.conf;

events {
    worker_connections 1024;
}

http {
    sendfile on;
    tcp_nopush on;
    tcp_nodelay on;
    keepalive_timeout 65;
    types_hash_max_size 2048;
    server_tokens off;

    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    # Logging
    access_log /var/log/nginx/access.log;
    error_log /var/log/nginx/error.log;

    # Gzip
    gzip on;
    gzip_vary on;
    gzip_min_length 1024;
    gzip_types text/plain text/css application/json application/javascript text/xml;

    # Rate limiting
    limit_req_zone $binary_remote_addr zone=api:10m rate=30r/s;

    # Підключення всіх vhost-ів
    include /etc/nginx/sites-enabled/*;
}
NGINXMAIN

nginx -t
systemctl reload nginx

# --- 6. Готово ---
echo ""
echo "[6/6] =============================="
echo " Сервер налаштовано!"
echo "=============================="
echo ""
echo " Наступні кроки:"
echo "  1. Додати A-записи DNS для вашого домену"
echo "  2. Запустити: bash add-project.sh driveai your-domain.ua 8000 /srv/driveai"
echo "  3. Заповнити .env у папці проекту"
echo "  4. Запустити: cd /srv/driveai && docker compose up -d"
echo ""
