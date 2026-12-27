# AI Video Automation Platform — Architecture & Implementation Plan

> **Stack & Rules:** Follows CKR Global Standards — **JavaScript only** (Express 5 ESM + React + Vite + RTK Query) and **Python 3.12+ (FastAPI + BullMQ `py-*` workers)**, **Supabase Cloud Postgres** (dedicated `video_studio` schema, parameterised `pg` SQL with SSL, no ORM), **Redis + BullMQ**, **PM2 + Nginx** on the **`pve-office` Proxmox VM (1 vCPU, 1 GB RAM)**.

---

## 1. High-Level Architecture

```
┌───────────────────────────┐
│   Admin Panel Cockpit     │  React + Vite (JS) · RTK Query
│   (/admin)                │  Pipeline Picker · Beat Gate · Schedule
└─────────────┬─────────────┘
              │ HTTPS (/api)
┌─────────────▼─────────────┐      BullMQ (py-render)      ┌──────────────────────────┐
│   Express 5 API           │ ───────────────────────────► │  Python Worker & API     │
│   (backend/)              │ ◄── HTTP (127.0.0.1:8001) ── │  (python/)               │
│   - Auth, Channels, Jobs  │      X-Internal-Key          │  - pipelines/faceless/   │
│   - Beat Approval Gate    │                              │  - pipelines/canvas/     │
│   - Night Render Cron     │                              │  - pipelines/hyperframe/ │
│   - YouTube Upload Cron   │                              │  - Beat Gen + QA Audit   │
└─────────────┬─────────────┘                              └────────────┬─────────────┘
              │                                                         │
              ▼                                                         ▼
┌───────────────────────────┐                              ┌──────────────────────────┐
│ Self-Hosted Postgres      │                              │ Shared Media Storage     │
│ Schema: video_studio      │                              │ /srv/cdn/video-studio/   │
│ Role:   video_studio_user │                              │ (MP4, Thumbnails, QA)    │
└───────────────────────────┘                              └──────────────────────────┘
```

---

## 2. Target Repository Layout

```text
.
├── backend/                          # Express 5 (ESM, JavaScript only)
│   ├── src/
│   │   ├── config/                   # secrets.js (ONLY place reading process.env), db.js, redis.js
│   │   ├── domains/
│   │   │   ├── auth/                 # Admin login + JWT refresh
│   │   │   ├── channels/             # YouTube channel config, OAuth tokens, daily schedule
│   │   │   ├── videos/               # Video lifecycle, Beat Gate approval, YouTube assets
│   │   │   ├── pipelines/            # Available pipelines & style presets metadata
│   │   │   └── scheduler/            # Nightly render dispatcher + daily YouTube uploader
│   │   ├── shared/                   # Error handler, zod OpenAPI generator, logger
│   │   └── server.js
│   └── package.json
│
├── python/                           # Internal Python service (localhost:8001 + BullMQ worker)
│   ├── app/
│   │   ├── config.py                 # Pydantic settings (internal key, DB URL, storage root)
│   │   ├── main.py                   # FastAPI: /health, /beats/generate, /beats/validate
│   │   ├── worker.py                 # BullMQ worker listening on `py-render` (concurrency=1)
│   │   └── services/
│   │       ├── beat_generator.py     # Topic + Pipeline -> beats.json + pre-render audit
│   │       ├── youtube_pack.py       # Builds title, chapter timestamps, description, tags, thumb
│   │       └── pipeline_runner.py    # Unified dispatcher for all 3 pipelines
│   └── pipelines/
│       ├── registry.py               # Scans */manifest.json for pluggable pipeline discovery
│       ├── faceless/                 # Migrated `faceless_pipeline/` + manifest.json + adapter.py
│       ├── canvas_evolution/         # Migrated `canvas_evolution_pipeline/` + manifest.json + adapter.py
│       └── hyperframe/               # Migrated `faceless-hyperframe/` + manifest.json + adapter.py
│
├── admin-panel/                      # React + Vite (JavaScript only, base: /admin/)
│   └── src/
│       ├── store/                    # Redux Toolkit + RTK Query baseApi
│       └── domains/
│           ├── overview/             # KPIs (Queued, Rendering Tonight, Ready, Published)
│           ├── videos/               # Video list, New Video wizard, Video Detail Beat Gate
│           ├── calendar/             # Daily 1-video/day upload calendar
│           ├── channels/             # YouTube OAuth & channel defaults
│           └── settings/             # Night render window (e.g. 01:00–05:30 IST), daily post time
│
└── docs/
    ├── IMPLEMENTATION_PLAN.md        # This document
    └── migrations/
        └── 001_baseline.sql          # Hand-run Postgres schema
```

---

## 3. Database Schema (Supabase Cloud Postgres — `video_studio` schema)

* Connected via `pg` Pool (`max: 5`, `ssl: { rejectUnauthorized: false }`) using `SUPABASE_DB_URL` in `backend/src/config/secrets.js`.
* Note: `pipeline` is stored as `TEXT` (not a rigid SQL `ENUM`) so new pipelines added to `python/pipelines/` work without DB migrations.

1. **`channels`** — `id (uuid)`, `name`, `youtube_channel_id`, `oauth_refresh_token_enc`, `default_pipeline`, `default_voice`, `daily_post_time_ist` (e.g. `18:00`), `render_window_start_ist` (`01:00`), `render_window_end_ist` (`05:30`), `auto_publish (bool)`, `created_at`.
2. **`videos`** — `id (uuid)`, `channel_id (fk)`, `topic`, `pipeline` (`faceless` | `canvas_evolution` | `hyperframe`), `target_duration_min`, `style_id`, `status` (`draft` | `beats_generating` | `awaiting_approval` | `approved_for_night` | `rendering` | `rendered_ready` | `scheduled_youtube` | `published` | `failed`), `beats_json (jsonb)`, `audit_summary (jsonb)`, `scheduled_post_at (timestamptz)`, `youtube_video_id`, `error_message`, `created_at`, `updated_at`.
3. **`video_assets`** — `id (uuid)`, `video_id (fk)`, `video_path`, `thumbnail_path`, `shorts_paths (jsonb)`, `qa_report_path`, `yt_title`, `yt_description`, `yt_tags (jsonb)`, `yt_chapters (jsonb)`, `duration_sec`, `file_size_bytes`.
4. **`render_jobs`** — `id (uuid)`, `video_id (fk)`, `bullmq_job_id`, `progress_pct`, `current_stage`, `started_at`, `finished_at`, `logs_tail`.

---

## 4. Core Workflow & Beat Approval Gate

### Step 1: Create Video & Choose Pipeline (Anytime)
* In **Admin Panel → Videos → New Video**, pick:
  * **Topic** (e.g., *"How BGP Routing Actually Works"*)
  * **Pipeline**: dynamically loaded from `python/pipelines/*/manifest.json` (`faceless`, `canvas_evolution`, `hyperframe`, or any future plugin)
  * **Beat Generator Mode**: **Gemini**, **OpenAI**, **Claude** (API keys configured in Settings/env), or **Manual `beats.json` Paste/Upload**
  * **Target Length**: e.g., `10–12 min`
  * **Target Publish Date/Time** (defaults to next open daily slot at configured `daily_post_time_ist`)
* Express inserts `videos` row (`status = 'beats_generating'`) and calls Python FastAPI `POST /beats/generate` (or validates directly if manual JSON was pasted).

### Step 2: Beat Gate (Human Approval Required)
* Python generates `beats.json` + runs `audit_beats.py` / `state_engine.validate_canvas_beats()` and returns:
  * Scene-by-scene breakdown (`scene`, `type`, `narration`, `headline`/`broll_query`/`url`)
  * Visual mix % (`Data/Diagrams`, `Photos`, `B-Roll`, `Web Scroll`) & estimated duration
* Video moves to `status = 'awaiting_approval'`.
* **In Admin Panel (Video Detail Cockpit):**
  * You inspect the scenes, edit any narration/query inline or click **Regenerate Beats**.
  * Only when you click **"Approve & Queue for Night Render"** does status change to `approved_for_night`.

### Step 3: Nighttime Resource-Safe Rendering (Automatic)
* **Shared-Server Protection:** A BullMQ cron/repeatable scheduler in Express checks every 5 minutes **only during `render_window_start_ist` → `render_window_end_ist`** (e.g. `01:00 AM – 05:30 AM IST`).
* It dispatches **one job at a time** (`concurrency = 1`) to the Python BullMQ worker (`py-render`) so daytime server workloads are never starved.
* Also supports an explicit **"Render Now (Override)"** button in the Admin Panel for manual testing.
* On completion, Python saves the full **YouTube Asset Pack** into `/srv/cdn/video-studio/<video_id>/`:
  * `final_video_16x9.mp4`
  * `thumbnail.png`
  * `yt_metadata.json` (`title`, `description` with auto-generated `00:00` chapter timestamps from `synced_beats.json`, `tags`, `categoryId: 28` Science & Tech)
  * `qa_audit_report.md` + `sync_audit_report.md`
  * Optional `shorts/` (`9:16` clips)

### Step 4: Daily Scheduled YouTube Upload (Private / Unlisted First)
* At `scheduled_post_at` (or immediately after render if configured), Express uploads `final_video_16x9.mp4` + `thumbnail.png` + `yt_metadata.json` via YouTube Data API v3 (`videos.insert` + `thumbnails.set`) with `privacyStatus: "private"` (or `"unlisted"`, configurable in Channel Settings), marks `status = 'uploaded_unlisted'`, and logs the YouTube Studio link for your final review before flipping to Public.

---

## 5. Admin Panel Cockpit (`admin-panel/`)
* Follows `ckr-frontend-web` standards:
  * **Sidebar (strictly 1-word items):** `Overview` · `Videos` · `Calendar` · `Channels` · `Settings`
  * **Overview:** 4 clickable KPI tiles (`Awaiting Approval`, `Queued Tonight`, `Ready to Upload`, `Published This Week`) + live render progress bar.
  * **Videos & Beat Gate Detail:** Dedicated full-canvas detail view showing Beat Table, Visual Mix Audit, YouTube Metadata Editor (Title, Description, Chapters, Tags, Thumbnail preview), and Action Bar (`Approve for Night`, `Render Now`, `Upload to YouTube`).
  * **Settings:** Night render window (`start`/`end` in IST), daily publish time (`IST`), max concurrent renders (`1`), default pipeline & voice.

---

## 6. Phased Vertical-Slice Rollout

1. **Phase 1 — Database & Express Skeleton (`backend/`):** Provision `video_studio` Postgres schema (`001_baseline.sql`), Express 5 app, Auth, Channels & Settings CRUD, Swagger `/api/docs`.
2. **Phase 2 — Python Service & Pipeline Wrapper (`python/`):** FastAPI `/beats/generate` + `/beats/validate` + BullMQ `py-render` worker wrapping `faceless`, `canvas_evolution`, and `hyperframe` + `youtube_pack.py`.
3. **Phase 3 — Admin Panel Cockpit (`admin-panel/`):** React + Vite + RTK Query (`Overview`, `Videos` + `Beat Gate`, `Settings`).
4. **Phase 4 — Night Scheduler & YouTube Uploader:** Nightly render window dispatcher, YouTube OAuth2 + `videos.insert` + `thumbnails.set`, `Calendar` view.
5. **Phase 5 — VPS Deployment (`PM2` + `Nginx` + `Redis`):** PM2 ecosystem for `backend`, `python-api`, `python-worker`, Nginx routing `/admin` and `/api`, nightly `pg_dump` backup.

---

## 7. `pve-office` VM (1 vCPU, 1 GB RAM) Constraints & Tuning

Running Node + FastAPI + Redis + BullMQ + FFmpeg on **1 GB RAM / 1 vCPU** requires strict memory discipline:
1. **Mandatory 4 GB Swapfile** on the Proxmox VM (`/swapfile`) so bursts don't trigger Linux OOM killer.
2. **Process Memory Caps:**
   * Express: `NODE_OPTIONS="--max-old-space-size=192"`
   * Redis: `maxmemory 64mb`
   * BullMQ Worker: `concurrency = 1` (strictly serial renders, night window only)
   * FFmpeg: `-threads 1 -preset veryfast` (avoids multi-thread RAM spikes)
3. **Pipeline Compatibility Warning:**
   * `canvas_evolution` (pure-Python Pillow + FFmpeg) fits in ~350–450 MB RAM and will run reliably on 1 GB RAM + swap (expect ~25–40 min render time for a 10-min video on 1 vCPU).
   * `faceless` and `hyperframe` launch **headless Chromium** (~500–800 MB RAM per browser). On 1 GB RAM + 1 vCPU, Chromium + FFmpeg + Node/Python will heavily swap and may still OOM on 120-scene builds. **Recommendation:** Bump the `pve-office` VM to **4 GB RAM / 2 vCPUs** before running Playwright/HyperFrames jobs at night.
