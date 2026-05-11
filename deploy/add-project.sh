#!/usr/bin/env bash
# =============================================================================
# add-project.sh — додає новий проект на VPS (nginx vhost + SSL)
#
# Використання:
#   bash add-project.sh <назва> <домен> <api_port> <шлях_до_проекту>
#
# Приклад:
#   bash add-project.sh driveai driveai.example.ua 8000 /srv/driveai
#   bash add-project.sh crm     crm.example.ua     8001 /srv/crm
#   bash add-project.sh landing landing.example.ua 8002 /srv/landing
# =============================================================================

set -euo pipefail

# --- Аргументи ---
PROJECT_NAME="${1:?Вкажіть назву проекту (напр. driveai)}"
DOMAIN="${2:?Вкажіть домен (напр. driveai.example.ua)}"
API_PORT="${3:?Вкажіть порт API (напр. 8000)}"
PROJECT_DIR="${4:?Вкажіть шлях до проекту (напр. /srv/driveai)}"

NGINX_AVAILABLE="/etc/nginx/sites-available"
NGINX_ENABLED="/etc/nginx/sites-enabled"
TEMPLATE_DIR="$(dirname "$0")"
VHOST_FILE="$NGINX_AVAILABLE/$PROJECT_NAME"
WEB_DIR="$PROJECT_DIR/web"

echo ""
echo "=============================="
echo " Додавання проекту: $PROJECT_NAME"
echo " Домен:    $DOMAIN"
echo " API порт: $API_PORT"
echo " Шлях:     $PROJECT_DIR"
echo "=============================="
echo ""

# --- Перевірка чи порт не зайнятий ---
if ss -tlnp | grep -q ":$API_PORT "; then
    echo "ПОМИЛКА: Порт $API_PORT вже використовується!"
    echo "Список зайнятих портів:"
    ss -tlnp | grep -E ':(80[0-9]{2}|90[0-9]{2}) '
    exit 1
fi

# --- Перевірка чи домен вже налаштований ---
if [ -f "$VHOST_FILE" ]; then
    echo "ПОМИЛКА: vhost для '$PROJECT_NAME' вже існує ($VHOST_FILE)"
    exit 1
fi

# --- Створення директорій ---
mkdir -p "$PROJECT_DIR"
mkdir -p "$WEB_DIR"
mkdir -p /var/www/certbot

# --- Генерація nginx vhost з шаблону ---
echo "[1/4] Генерація nginx конфігурації..."
sed \
    -e "s|{{DOMAIN}}|$DOMAIN|g" \
    -e "s|{{API_PORT}}|$API_PORT|g" \
    -e "s|{{PROJECT_DIR}}|$WEB_DIR|g" \
    "$TEMPLATE_DIR/nginx-vhost.conf.template" > "$VHOST_FILE"

# Спочатку активуємо тільки HTTP (для certbot challenge)
# Коментуємо SSL-блок поки нема сертифіката
sed -i '/listen 443/,/^}/{ /listen 443/!{ /^}/!d } }' "$VHOST_FILE" 2>/dev/null || true

# Простіший підхід — окремий тимчасовий vhost тільки для HTTP
cat > "$NGINX_AVAILABLE/${PROJECT_NAME}_http" <<HTTPVHOST
server {
    listen 80;
    server_name $DOMAIN;
    root $WEB_DIR;

    location /.well-known/acme-challenge/ {
        root /var/www/certbot;
    }

    location / {
        proxy_pass http://127.0.0.1:$API_PORT;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
    }
}
HTTPVHOST

ln -sf "$NGINX_AVAILABLE/${PROJECT_NAME}_http" "$NGINX_ENABLED/${PROJECT_NAME}_http"
nginx -t && systemctl reload nginx

echo "[2/4] Отримання SSL сертифіката Let's Encrypt..."
certbot certonly \
    --webroot \
    -w /var/www/certbot \
    -d "$DOMAIN" \
    --non-interactive \
    --agree-tos \
    --register-unsafely-without-email \
    --quiet

# --- Активація повного vhost з SSL ---
echo "[3/4] Активація HTTPS vhost..."
rm -f "$NGINX_ENABLED/${PROJECT_NAME}_http"
rm -f "$NGINX_AVAILABLE/${PROJECT_NAME}_http"

ln -sf "$VHOST_FILE" "$NGINX_ENABLED/$PROJECT_NAME"
nginx -t && systemctl reload nginx

# --- Автоновлення сертифікатів ---
echo "[4/4] Налаштування автоновлення сертифікатів..."
if ! crontab -l 2>/dev/null | grep -q "certbot renew"; then
    (crontab -l 2>/dev/null; echo "0 3 * * * certbot renew --quiet && systemctl reload nginx") | crontab -
fi

echo ""
echo "=============================="
echo " Готово!"
echo "=============================="
echo ""
echo " https://$DOMAIN  →  127.0.0.1:$API_PORT"
echo ""
echo " Наступні кроки для $PROJECT_NAME:"
echo "  cd $PROJECT_DIR"
echo "  cp .env.example .env && nano .env   # заповнити ключі"
echo "  echo 'API_PORT=$API_PORT' >> .env"
echo "  docker compose up -d"
echo "  docker compose exec api alembic upgrade head"
echo ""
echo " Список активних проектів:"
ls -1 "$NGINX_ENABLED/"
echo ""
