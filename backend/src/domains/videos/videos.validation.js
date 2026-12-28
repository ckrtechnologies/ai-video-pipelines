import { z } from 'zod';

export const createVideoSchema = z.object({
  channel_id: z.string().uuid(),
  topic: z.string().min(3).max(240),
  pipeline: z.string().min(2).default('canvas_evolution'),
  beat_provider: z.enum(['gemini', 'openai', 'claude', 'agy', 'manual']).default('gemini'),
  target_duration_min: z.number().int().min(1).max(60).default(10),
  style_id: z.string().optional(),
  scheduled_post_at: z.string().datetime().optional(),
  beats_json: z.record(z.any()).optional(),
});

export const updateVideoSchema = z.object({
  topic: z.string().min(3).max(240).optional(),
  pipeline: z.string().min(2).optional(),
  beat_provider: z.enum(['gemini', 'openai', 'claude', 'agy', 'manual']).optional(),
  target_duration_min: z.number().int().min(1).max(60).optional(),
  style_id: z.string().nullable().optional(),
});

export const updateBeatsSchema = z.object({
  beats_json: z.record(z.any()),
});

export const updateScheduleSchema = z.object({
  scheduled_post_at: z.string().datetime().nullable(),
});

export const planTopicsSchema = z.object({
  niche: z.string().min(3).max(240),
  count: z.number().int().min(1).max(31).default(30),
  provider: z.enum(['gemini', 'openai', 'claude', 'agy']).default('claude'),
});

export const planBatchSchema = z.object({
  channel_id: z.string().uuid(),
  pipeline: z.string().min(2).default('faceless'),
  beat_provider: z.enum(['gemini', 'openai', 'claude', 'agy', 'manual']).default('claude'),
  target_duration_min: z.number().int().min(1).max(60).default(10),
  items: z.array(z.object({
    topic: z.string().min(3).max(240),
    scheduled_post_at: z.string().datetime(),
  })).min(1).max(31),
});

export const bulkVideosSchema = z.object({
  ids: z.array(z.string().uuid()).min(1).max(200),
  action: z.enum(['update', 'delete', 'generate_beats', 'approve', 'render_now']),
  patch: z.object({
    pipeline: z.string().min(2).optional(),
    beat_provider: z.enum(['gemini', 'openai', 'claude', 'agy', 'manual']).optional(),
    target_duration_min: z.number().int().min(1).max(60).optional(),
    publish_time_ist: z.string().regex(/^\d{2}:\d{2}$/).optional(),
  }).optional(),
});

export const listVideosQuerySchema = z.object({
  status: z.string().optional(),
  channel_id: z.string().uuid().optional(),
  limit: z.coerce.number().int().min(1).max(200).default(50),
});
