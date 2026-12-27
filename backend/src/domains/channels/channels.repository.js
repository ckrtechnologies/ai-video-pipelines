import { query } from '../../config/db.js';

export async function listChannels() {
  const { rows } = await query(
    `SELECT id, name, youtube_channel_id,
            (oauth_refresh_token_enc IS NOT NULL AND oauth_refresh_token_enc <> '') AS youtube_connected,
            default_pipeline, default_beat_provider,
            default_voice, default_style_id, daily_post_time_ist,
            render_window_start_ist, render_window_end_ist,
            youtube_privacy, auto_upload_enabled, created_at, updated_at
     FROM public.channels
     ORDER BY created_at ASC`,
  );
  return rows;
}

export async function getChannelById(id) {
  const { rows } = await query(
    `SELECT id, name, youtube_channel_id, default_pipeline, default_beat_provider,
            default_voice, default_style_id, daily_post_time_ist,
            render_window_start_ist, render_window_end_ist,
            youtube_privacy, auto_upload_enabled, created_at, updated_at
     FROM public.channels WHERE id = $1`,
    [id],
  );
  return rows[0] || null;
}

export async function createChannel(data) {
  const { rows } = await query(
    `INSERT INTO public.channels (
       name, youtube_channel_id, default_pipeline, default_beat_provider,
       default_voice, default_style_id, daily_post_time_ist,
       render_window_start_ist, render_window_end_ist,
       youtube_privacy, auto_upload_enabled
     ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11)
     RETURNING id, name, youtube_channel_id, default_pipeline, default_beat_provider,
               default_voice, default_style_id, daily_post_time_ist,
               render_window_start_ist, render_window_end_ist,
               youtube_privacy, auto_upload_enabled, created_at, updated_at`,
    [
      data.name,
      data.youtube_channel_id || null,
      data.default_pipeline,
      data.default_beat_provider,
      data.default_voice,
      data.default_style_id,
      data.daily_post_time_ist,
      data.render_window_start_ist,
      data.render_window_end_ist,
      data.youtube_privacy,
      data.auto_upload_enabled,
    ],
  );
  return rows[0];
}

export async function updateChannel(id, patch) {
  const keys = Object.keys(patch);
  if (keys.length === 0) return getChannelById(id);

  const sets = keys.map((k, idx) => `${k} = $${idx + 2}`);
  sets.push('updated_at = NOW()');
  const values = [id, ...keys.map((k) => patch[k])];

  const { rows } = await query(
    `UPDATE public.channels SET ${sets.join(', ')}
     WHERE id = $1
     RETURNING id, name, youtube_channel_id, default_pipeline, default_beat_provider,
               default_voice, default_style_id, daily_post_time_ist,
               render_window_start_ist, render_window_end_ist,
               youtube_privacy, auto_upload_enabled, created_at, updated_at`,
    values,
  );
  return rows[0] || null;
}

export async function saveYouTubeRefreshToken(id, refreshToken) {
  const { rows } = await query(
    `UPDATE public.channels
     SET oauth_refresh_token_enc = $2, updated_at = NOW()
     WHERE id = $1
     RETURNING id, name, youtube_channel_id, TRUE AS youtube_connected`,
    [id, refreshToken],
  );
  return rows[0] || null;
}
