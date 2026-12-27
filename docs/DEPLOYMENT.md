# Deployment Guide — `pve-office` Proxmox VM + Supabase Cloud

## 1. Supabase Cloud Database
1. Open your **Supabase Cloud Dashboard → SQL Editor**.
2. Paste and run [001_baseline.sql](file:///Users/chandanmallik/projects/AI%20Video%20Edit%20-%20Assets/docs/migrations/001_baseline.sql).
3. Copy your **Direct Postgres Connection String** (`SUPABASE_DB_URL`).

## 2. Provision `pve-office` VM (Ubuntu/Debian)
```bash
git clone https://github.com/ckrtechnologies/ai-video-pipelines.git /opt/ai-video-pipelines
cd /opt/ai-video-pipelines
chmod +x deploy/setup_pve_vm.sh && ./deploy/setup_pve_vm.sh
```

## 3. Configure Environment & Build
```bash
# Backend (Express 5)
cp backend/.env.example backend/.env
# Fill SUPABASE_DB_URL, JWT_SECRET, INTERNAL_API_KEY, ADMIN_EMAIL, ADMIN_PASSWORD, YOUTUBE_CLIENT_ID/SECRET
cd backend && npm install --omit=dev && cd ..

# Python Service & Worker
cp python/.env.example python/.env
# Fill INTERNAL_API_KEY (matching backend/.env), SUPABASE_DB_URL, STORAGE_ROOT=/srv/cdn/video-studio, GEMINI/OPENAI/ANTHROPIC keys
python3 -m venv faceless_pipeline/.venv
faceless_pipeline/.venv/bin/pip install -r python/requirements.txt pillow edge-tts

# Admin Panel Cockpit
cd admin-panel && npm install && npm run build && cd ..
```

## 4. Start Services with PM2 & Nginx
```bash
sudo cp deploy/nginx.conf /etc/nginx/sites-available/video-studio
sudo ln -sf /etc/nginx/sites-available/video-studio /etc/nginx/sites-enabled/video-studio
sudo nginx -t && sudo systemctl reload nginx

pm2 start deploy/ecosystem.config.cjs
pm2 save && pm2 startup
```

## 5. First-Time Cockpit Setup
1. Open `http://<VM_IP>/admin/` and sign in with `ADMIN_EMAIL` / `ADMIN_PASSWORD`.
2. Go to **Channels** and create your YouTube channel.
3. Go to **Settings** and confirm:
   - **Night Render Window (IST):** `01:00:00` – `05:30:00`
   - **Daily YouTube Upload Time (IST):** e.g. `18:00:00`
   - **YouTube Privacy:** `private` or `unlisted`
4. Create a video under **Videos**, review/approve in the **Beat Gate**, and let the night scheduler render it automatically!
