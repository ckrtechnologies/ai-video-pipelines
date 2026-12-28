#!/usr/bin/env bash
set -euo pipefail

APP_DIR="/var/www/agy-yt"

# Setup script for Ubuntu/Debian Proxmox VM (`pve-office`, 1 vCPU, 1 GB RAM)
# 1. Adds mandatory 4 GB swapfile so render bursts never OOM-kill services
if [ ! -f /swapfile ]; then
  sudo fallocate -l 4G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile
  sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
fi

# 2. System packages: ffmpeg, redis, nginx, python3-venv, fonts, nodejs
sudo apt-get update -y
sudo apt-get install -y ffmpeg redis-server nginx python3-venv python3-pip fonts-dejavu-core curl git

if ! command -v node >/dev/null 2>&1; then
  curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
  sudo apt-get install -y nodejs
fi

sudo npm install -g pm2

# 3. Cap Redis memory to 64 MB on 1 GB VM
sudo sed -i 's/^# maxmemory .*/maxmemory 64mb/' /etc/redis/redis.conf || true
sudo systemctl enable --now redis-server

# 4. App & shared media directories
sudo mkdir -p "$APP_DIR" /srv/cdn/video-studio
sudo chown -R "$USER":"$USER" "$APP_DIR" /srv/cdn/video-studio

# 5. Install Node & Python dependencies if code is already uploaded to /var/www/agy-yt
if [ -f "$APP_DIR/backend/package.json" ]; then
  cd "$APP_DIR/backend"
  npm install --omit=dev
fi

if [ -f "$APP_DIR/python/requirements.txt" ]; then
  cd "$APP_DIR/python"
  python3 -m venv venv
  ./venv/bin/pip install --upgrade pip
  ./venv/bin/pip install -r requirements.txt
fi

echo "VM setup complete for $APP_DIR."
echo "Next: add backend/.env and python/.env, then run:"
echo "  pm2 start $APP_DIR/deploy/ecosystem.config.cjs && pm2 save && pm2 startup"
