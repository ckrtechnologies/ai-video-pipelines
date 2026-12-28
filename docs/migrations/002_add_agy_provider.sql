-- 002_add_agy_provider.sql
-- Allow 'agy' (Antigravity CLI) as a beat_provider / default_beat_provider

ALTER TABLE public.channels
  DROP CONSTRAINT IF EXISTS channels_default_beat_provider_check;

ALTER TABLE public.channels
  ADD CONSTRAINT channels_default_beat_provider_check
  CHECK (default_beat_provider IN ('gemini', 'openai', 'claude', 'agy', 'manual'));

ALTER TABLE public.videos
  DROP CONSTRAINT IF EXISTS videos_beat_provider_check;

ALTER TABLE public.videos
  ADD CONSTRAINT videos_beat_provider_check
  CHECK (beat_provider IN ('gemini', 'openai', 'claude', 'agy', 'manual'));
