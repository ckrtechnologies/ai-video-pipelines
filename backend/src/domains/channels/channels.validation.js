import { z } from 'zod';

const timeStr = z.string().regex(/^\d{2}:\d{2}(:\d{2})?$/);

export const createChannelSchema = z.object({
  name: z.string().min(2).max(120),
  youtube_channel_id: z.string().max(120).optional(),
  default_pipeline: z.string().min(2).default('canvas_evolution'),
  default_beat_provider: z.enum(['gemini', 'openai', 'claude', 'agy', 'manual']).default('gemini'),
  default_voice: z.string().default('en-US-AndrewNeural'),
  default_style_id: z.string().default('d02_vercel_blueprint_cobalt'),
  daily_post_time_ist: timeStr.default('18:00:00'),
  render_window_start_ist: timeStr.default('01:00:00'),
  render_window_end_ist: timeStr.default('05:30:00'),
  youtube_privacy: z.enum(['private', 'unlisted', 'public']).default('private'),
  auto_upload_enabled: z.boolean().default(true),
});

export const updateChannelSchema = createChannelSchema.partial();
