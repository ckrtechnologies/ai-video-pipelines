-- Provision dedicated least-privilege role & schema for AI Video Pipelines
-- Run this FIRST in Supabase Cloud SQL Editor (logged in as `postgres`).
-- Replace 'CHANGE_ME_STRONG_PASSWORD' before running.

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'video_studio_user') THEN
    CREATE ROLE video_studio_user WITH LOGIN PASSWORD 'CHANGE_ME_STRONG_PASSWORD';
  END IF;
END
$$;

CREATE SCHEMA IF NOT EXISTS video_studio AUTHORIZATION video_studio_user;

GRANT USAGE, CREATE ON SCHEMA video_studio TO video_studio_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA video_studio
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO video_studio_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA video_studio
  GRANT USAGE, SELECT ON SEQUENCES TO video_studio_user;
