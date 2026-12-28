import { query } from '../../config/db.js';

export async function listVideos({ status, channel_id, limit = 50 }) {
  const conds = [];
  const params = [];
  if (status) {
    params.push(status);
    conds.push(`v.status = $${params.length}`);
  }
  if (channel_id) {
    params.push(channel_id);
    conds.push(`v.channel_id = $${params.length}`);
  }
  params.push(limit);
  const where = conds.length ? `WHERE ${conds.join(' AND ')}` : '';

  const { rows } = await query(
    `SELECT v.id, v.channel_id, c.name AS channel_name, v.topic, v.pipeline,
            v.beat_provider, v.target_duration_min, v.style_id, v.status,
            v.audit_summary, v.scheduled_post_at, v.youtube_video_id, v.youtube_url,
            v.error_message, v.approved_at, v.created_at, v.updated_at,
            a.video_path, a.thumbnail_path, a.yt_title, a.duration_sec
     FROM public.videos v
     JOIN public.channels c ON c.id = v.channel_id
     LEFT JOIN public.video_assets a ON a.video_id = v.id
     ${where}
     ORDER BY v.created_at DESC
     LIMIT $${params.length}`,
    params,
  );
  return rows;
}

export async function getVideoById(id) {
  const { rows } = await query(
    `SELECT v.*, c.name AS channel_name,
            a.video_path, a.thumbnail_path, a.shorts_paths, a.qa_report_path,
            a.sync_report_path, a.yt_title, a.yt_description, a.yt_tags, a.yt_chapters,
            a.duration_sec, a.file_size_bytes,
            j.status AS job_status, j.progress_pct, j.current_stage,
            j.started_at AS job_started_at, j.finished_at AS job_finished_at, j.logs_tail
     FROM public.videos v
     JOIN public.channels c ON c.id = v.channel_id
     LEFT JOIN public.video_assets a ON a.video_id = v.id
     LEFT JOIN LATERAL (
       SELECT status, progress_pct, current_stage, started_at, finished_at, logs_tail
       FROM public.render_jobs
       WHERE video_id = v.id
       ORDER BY created_at DESC
       LIMIT 1
     ) j ON TRUE
     WHERE v.id = $1`,
    [id],
  );
  return rows[0] || null;
}

export async function createVideo(data) {
  const { rows } = await query(
    `INSERT INTO public.videos (
       channel_id, topic, pipeline, beat_provider, target_duration_min,
       style_id, status, beats_json, scheduled_post_at
     ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9)
     RETURNING *`,
    [
      data.channel_id,
      data.topic,
      data.pipeline,
      data.beat_provider,
      data.target_duration_min,
      data.style_id || null,
      data.status,
      data.beats_json ? JSON.stringify(data.beats_json) : null,
      data.scheduled_post_at || null,
    ],
  );
  return rows[0];
}

export async function updateVideoBeats(id, { beats_json, audit_summary, status }) {
  const { rows } = await query(
    `UPDATE public.videos
     SET beats_json = $2, audit_summary = $3, status = $4, error_message = NULL, updated_at = NOW()
     WHERE id = $1
     RETURNING *`,
    [id, JSON.stringify(beats_json), audit_summary ? JSON.stringify(audit_summary) : null, status],
  );
  return rows[0] || null;
}

export async function updateVideoStatus(id, status, { approved = false, error_message = null } = {}) {
  const { rows } = await query(
    `UPDATE public.videos
     SET status = $2,
         approved_at = CASE WHEN $3 THEN NOW() ELSE approved_at END,
         error_message = $4,
         updated_at = NOW()
     WHERE id = $1
     RETURNING *`,
    [id, status, approved, error_message],
  );
  return rows[0] || null;
}

export async function updateVideoDetails(id, patch) {
  const keys = Object.keys(patch).filter((k) => patch[k] !== undefined);
  if (keys.length === 0) return getVideoById(id);
  const sets = keys.map((k, idx) => `${k} = $${idx + 2}`);
  sets.push('updated_at = NOW()');
  const values = [id, ...keys.map((k) => patch[k])];
  const { rows } = await query(
    `UPDATE public.videos SET ${sets.join(', ')} WHERE id = $1 RETURNING *`,
    values,
  );
  return rows[0] || null;
}

export async function deleteVideo(id) {
  const { rows } = await query('DELETE FROM public.videos WHERE id = $1 RETURNING id', [id]);
  return rows[0] || null;
}

export async function listAllVideoIds() {
  const { rows } = await query('SELECT id FROM public.videos');
  return rows.map((r) => String(r.id));
}

export async function updateVideoSchedule(id, scheduledPostAt) {
  const { rows } = await query(
    `UPDATE public.videos SET scheduled_post_at = $2, updated_at = NOW() WHERE id = $1 RETURNING *`,
    [id, scheduledPostAt],
  );
  return rows[0] || null;
}

export async function createRenderJob({ video_id, bullmq_job_id, trigger_type }) {
  const { rows } = await query(
    `INSERT INTO public.render_jobs (video_id, bullmq_job_id, trigger_type, status, current_stage)
     VALUES ($1, $2, $3, 'queued', 'queued')
     RETURNING *`,
    [video_id, bullmq_job_id, trigger_type],
  );
  return rows[0];
}

export async function stopRunningJobs() {
  const jobsRes = await query(
    `UPDATE public.render_jobs
     SET status = 'failed', finished_at = NOW(), current_stage = 'cancelled_by_user'
     WHERE status IN ('queued', 'running')
     RETURNING id, video_id`,
  );
  const renderVidRes = await query(
    `UPDATE public.videos
     SET status = 'awaiting_approval', error_message = NULL, updated_at = NOW()
     WHERE status = 'rendering'
     RETURNING id`,
  );
  const beatVidRes = await query(
    `UPDATE public.videos
     SET status = 'draft', error_message = NULL, updated_at = NOW()
     WHERE status = 'beats_generating'
     RETURNING id`,
  );
  return {
    cancelled_jobs: jobsRes.rows.length,
    stopped_rendering_videos: renderVidRes.rows.length,
    stopped_beats_videos: beatVidRes.rows.length,
  };
}
