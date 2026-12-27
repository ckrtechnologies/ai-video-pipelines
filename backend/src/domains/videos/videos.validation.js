import { z } from 'zod';

export const createVideoSchema = z.object({
  channel_id: z.string().uuid(),
  topic: z.string().min(3).max(240),
  pipeline: z.string().min(2).default('canvas_evolution'),
  beat_provider: z.enum(['gemini', 'openai', 'claude', 'manual']).default('gemini'),
  target_duration_min: z.number().int().min(1).max(60).default(10),
  style_id: z.string().optional(),
  scheduled_post_at: z.string().datetime().optional(),
  beats_json: z.record(z.any()).optional(),
});

export const updateBeatsSchema = z.object({
  beats_json: z.record(z.any()),
});

export const listVideosQuerySchema = z.object({
  status: z.string().optional(),
  channel_id: z.string().uuid().optional(),
  limit: z.coerce.number().int().min(1).max(200).default(50),
});
