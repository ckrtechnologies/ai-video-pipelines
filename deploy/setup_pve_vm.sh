#!/usr/bin/env bash
set -euo pipefail

# Setup script for Ubuntu/Debian Proxmox VM (`pve-office`, 1 vCPU, 1 GB RAM)
# 1. Adds mandatory 4 GB swapfile so render bursts never OOM-kill services
if [ ! -f /swapfile ]; then
  sudo fallocate -l 4G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile
  sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
fi

# 2. System packages: ffmpeg, redis, nginx, python3-venv, nodejs
sudo apt-get update -y
sudo apt-get install -y ffmpeg redis-server nginx python3-venv python3-pip curl git

if ! command -v node >/dev/null 2>&1; then
  curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
  sudo apt-get install -y nodejs
fi

sudo npm install -g pm2

# 3. Cap Redis memory to 64 MB on 1 GB VM
sudo sed -i 's/^# maxmemory .*/maxmemory 64mb/' /etc/redis/redis.conf || true
sudo systemctl enable --now redis-server

# 4. Shared media output directory
sudo mkdir -p /srv/cdn/video-studio
sudo chown -R "$USER":"$USER" /srv/cdn/video-studio

echo "VM base setup complete. Next: configure backend/.env, python/.env, build admin-panel, and start PM2."
