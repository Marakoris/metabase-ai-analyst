#!/bin/bash
set -e

INSTALL_DIR="/opt/metabase-ai-analyst"
STATIC_DIR="/var/www/analytics-static"

echo "=== Metabase AI Analyst — Install ==="

# 1. Copy files
echo "[1/6] Copying files to $INSTALL_DIR..."
mkdir -p "$INSTALL_DIR"
cp metabase_ai_api.py "$INSTALL_DIR/"
cp requirements.txt "$INSTALL_DIR/"
if [ -f prompts.json ]; then
    cp prompts.json "$INSTALL_DIR/"
fi

# 2. Create .env if not exists
if [ ! -f "$INSTALL_DIR/.env" ]; then
    cp .env.example "$INSTALL_DIR/.env"
    echo "[!] Created $INSTALL_DIR/.env — EDIT IT with your credentials!"
else
    echo "[ok] $INSTALL_DIR/.env already exists, skipping"
fi

# 3. Install Python deps
echo "[2/6] Installing Python dependencies..."
pip3 install -r requirements.txt -q

# 4. Copy static JS
echo "[3/6] Deploying JS plugin to $STATIC_DIR..."
mkdir -p "$STATIC_DIR"
cp static/ai-analyst.js "$STATIC_DIR/"

# 5. Install systemd service
echo "[4/6] Installing systemd service..."
cp systemd/metabase-ai.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable metabase-ai.service

# 6. Nginx config
echo "[5/6] Nginx config..."
if [ ! -f /etc/nginx/conf.d/metabase-ai.conf ]; then
    cp nginx/metabase-ai.conf.example /etc/nginx/conf.d/metabase-ai.conf
    echo "[!] Created /etc/nginx/conf.d/metabase-ai.conf — EDIT server_name and SSL paths!"
else
    echo "[ok] Nginx config already exists, skipping"
fi

# 7. Start
echo "[6/6] Starting service..."
systemctl restart metabase-ai.service
echo ""
echo "=== Done! ==="
echo ""
echo "Next steps:"
echo "  1. Edit $INSTALL_DIR/.env with your Metabase and OpenRouter credentials"
echo "  2. Edit /etc/nginx/conf.d/metabase-ai.conf with your domain and SSL"
echo "  3. nginx -t && systemctl reload nginx"
echo "  4. systemctl restart metabase-ai"
echo "  5. Open your Metabase — you should see the 'AI Анализ' button"
