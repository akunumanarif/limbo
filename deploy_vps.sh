#!/usr/bin/env bash
set -euo pipefail

APP_NAME="limbo"
DOMAIN="${DOMAIN:-limbo.numanarif.dev}"
APP_PORT="${APP_PORT:-8001}"
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "Installing OS packages..."
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg nginx ffmpeg python3 python3-venv python3-pip certbot python3-certbot-nginx

if ! command -v docker >/dev/null 2>&1; then
  echo "Installing Docker..."
  sudo install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
  sudo chmod a+r /etc/apt/keyrings/docker.gpg
  . /etc/os-release
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu ${VERSION_CODENAME} stable" | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
  sudo apt-get update
  sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi

mkdir -p "$PROJECT_DIR/data" "$PROJECT_DIR/storage" "$PROJECT_DIR/secrets"

if [ ! -f "$PROJECT_DIR/.env" ]; then
  cp "$PROJECT_DIR/.env.example" "$PROJECT_DIR/.env"
fi

python3 - <<PY
from pathlib import Path
path = Path("$PROJECT_DIR/.env")
data = path.read_text(encoding="utf-8")
updates = {
    "APP_ENV": "production",
    "DATABASE_URL": "sqlite:////app/data/soundscape.db",
    "STORAGE_DIR": "/app/storage",
    "PUBLIC_BASE_URL": "https://$DOMAIN",
    "YOUTUBE_CLIENT_SECRETS_FILE": "/app/secrets/youtube_client_secret.json",
    "YOUTUBE_TOKEN_FILE": "/app/data/youtube_token.json",
    "YOUTUBE_UPLOAD_PRIVACY_STATUS": "private",
    "YOUTUBE_UPLOAD_RETRY_INTERVAL_MINUTES": "15",
    "OUTPUT_RETENTION_MINUTES": "60",
}
lines = data.splitlines()
seen = set()
next_lines = []
for line in lines:
    if not line or line.startswith("#") or "=" not in line:
        next_lines.append(line)
        continue
    key, _ = line.split("=", 1)
    if key in updates:
        next_lines.append(f"{key}={updates[key]}")
        seen.add(key)
    else:
        next_lines.append(line)
for key, value in updates.items():
    if key not in seen:
        next_lines.append(f"{key}={value}")
path.write_text("\\n".join(next_lines) + "\\n", encoding="utf-8")
PY

if ! id -nG "$USER" | grep -qw docker; then
  sudo usermod -aG docker "$USER" || true
fi

echo "Building and starting Docker service..."
sudo docker compose -f "$PROJECT_DIR/docker-compose.yml" up -d --build

echo "Configuring nginx for $DOMAIN..."
sudo tee "/etc/nginx/sites-available/$APP_NAME" >/dev/null <<NGINX
server {
    listen 80;
    server_name $DOMAIN;

    client_max_body_size 500m;

    location / {
        proxy_pass http://127.0.0.1:$APP_PORT;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_read_timeout 3600;
        proxy_send_timeout 3600;
    }
}
NGINX

sudo ln -sf "/etc/nginx/sites-available/$APP_NAME" "/etc/nginx/sites-enabled/$APP_NAME"
sudo nginx -t
sudo systemctl reload nginx

if [ "${ENABLE_SSL:-0}" = "1" ]; then
  if [ -z "${LETSENCRYPT_EMAIL:-}" ]; then
    echo "Set LETSENCRYPT_EMAIL before running with ENABLE_SSL=1."
    exit 1
  fi
  sudo certbot --nginx -d "$DOMAIN" --non-interactive --agree-tos -m "$LETSENCRYPT_EMAIL" --redirect
fi

echo "Done. App should be reachable at http://$DOMAIN or https://$DOMAIN after SSL."
echo "Place youtube_client_secret.json in $PROJECT_DIR/secrets and generate youtube_token.json at $PROJECT_DIR/data/youtube_token.json before enabling uploads."
