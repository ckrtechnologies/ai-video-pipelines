-- Baseline Schema for AI Video Automation Platform (Supabase Cloud Postgres)
-- Run manually in Supabase SQL Editor or psql before starting backend/.

CREATE SCHEMA IF NOT EXISTS video_studio;
SET search_path TO video_studio, public;

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 1. Admin users (single or multi-operator cockpit access)
CREATE TABLE IF NOT EXISTS video_studio.users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  name TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'admin' CHECK (role IN ('admin', 'operator')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Channels & Nightly/Daily Automation Settings
CREATE TABLE IF NOT EXISTS video_studio.channels (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL,
  youtube_channel_id TEXT,
  oauth_refresh_token_enc TEXT,
  default_pipeline TEXT NOT NULL DEFAULT 'canvas_evolution',
  default_beat_provider TEXT NOT NULL DEFAULT 'gemini' CHECK (default_beat_provider IN ('gemini', 'openai', 'claude', 'manual')),
  default_voice TEXT NOT NULL DEFAULT 'en-US-AndrewNeural',
  default_style_id TEXT NOT NULL DEFAULT 'd02_vercel_blueprint_cobalt',
  daily_post_time_ist TIME NOT NULL DEFAULT '18:00:00',
  render_window_start_ist TIME NOT NULL DEFAULT '01:00:00',
  render_window_end_ist TIME NOT NULL DEFAULT '05:30:00',
  youtube_privacy TEXT NOT NULL DEFAULT 'private' CHECK (youtube_privacy IN ('private', 'unlisted', 'public')),
  auto_upload_enabled BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. Videos & Beat Approval Gate
CREATE TABLE IF NOT EXISTS video_studio.videos (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  channel_id UUID NOT NULL REFERENCES video_studio.channels(id) ON DELETE CASCADE,
  topic TEXT NOT NULL,
  pipeline TEXT NOT NULL,
  beat_provider TEXT NOT NULL DEFAULT 'gemini' CHECK (beat_provider IN ('gemini', 'openai', 'claude', 'manual')),
  target_duration_min INTEGER NOT NULL DEFAULT 10 CHECK (target_duration_min BETWEEN 1 AND 60),
  style_id TEXT,
  status TEXT NOT NULL DEFAULT 'draft' CHECK (
    status IN (
      'draft',
      'beats_generating',
      'awaiting_approval',
      'approved_for_night',
      'rendering',
      'rendered_ready',
      'uploading_youtube',
      'uploaded_private',
      'published',
      'failed'
    )
  ),
  beats_json JSONB,
  audit_summary JSONB,
  scheduled_post_at TIMESTAMPTZ,
  youtube_video_id TEXT,
  youtube_url TEXT,
  error_message TEXT,
  approved_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_videos_status_sched ON video_studio.videos(status, scheduled_post_at);
CREATE INDEX IF NOT EXISTS idx_videos_channel ON video_studio.videos(channel_id, created_at DESC);

-- 4. Generated Video & YouTube Upload Assets
CREATE TABLE IF NOT EXISTS video_studio.video_assets (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  video_id UUID NOT NULL UNIQUE REFERENCES video_studio.videos(id) ON DELETE CASCADE,
  video_path TEXT,
  thumbnail_path TEXT,
  shorts_paths JSONB NOT NULL DEFAULT '[]'::jsonb,
  qa_report_path TEXT,
  sync_report_path TEXT,
  yt_title TEXT,
  yt_description TEXT,
  yt_tags JSONB NOT NULL DEFAULT '[]'::jsonb,
  yt_chapters JSONB NOT NULL DEFAULT '[]'::jsonb,
  duration_sec NUMERIC(10, 2),
  file_size_bytes BIGINT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 5. Render Job Telemetry
CREATE TABLE IF NOT EXISTS video_studio.render_jobs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  video_id UUID NOT NULL REFERENCES video_studio.videos(id) ON DELETE CASCADE,
  bullmq_job_id TEXT,
  trigger_type TEXT NOT NULL DEFAULT 'night_cron' CHECK (trigger_type IN ('night_cron', 'manual_override')),
  status TEXT NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'running', 'completed', 'failed')),
  progress_pct INTEGER NOT NULL DEFAULT 0 CHECK (progress_pct BETWEEN 0 AND 100),
  current_stage TEXT,
  logs_tail TEXT,
  started_at TIMESTAMPTZ,
  finished_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_render_jobs_video ON video_studio.render_jobs(video_id, created_at DESC);
