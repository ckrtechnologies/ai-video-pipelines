import { pool, query } from '../../config/db.js';
import { getRenderQueue } from '../../config/redis.js';
import * as videosRepo from '../videos/videos.repository.js';

function getIstTimeString() {
  return new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Kolkata',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  }).format(new Date());
}

export function isTimeInWindow(nowStr, startStr, endStr) {
  if (startStr <= endStr) {
    return nowStr >= startStr && nowStr <= endStr;
  }
  // Handles overnight windows like 23:00:00 -> 05:30:00
  return nowStr >= startStr || nowStr <= endStr;
}

export async function runNightRenderTick() {
  if (!pool) return;
  const nowIst = getIstTimeString();

  // Never overlap renders on 1 GB RAM / 1 vCPU VM
  const { rows: active } = await query(
    "SELECT COUNT(*)::int AS cnt FROM video_studio.videos WHERE status = 'rendering'",
  );
  if ((active[0]?.cnt || 0) > 0) return;

  const { rows: candidates } = await query(
    `SELECT v.id, v.pipeline, c.render_window_start_ist::text AS win_start, c.render_window_end_ist::text AS win_end
     FROM video_studio.videos v
     JOIN video_studio.channels c ON c.id = v.channel_id
     WHERE v.status = 'approved_for_night'
     ORDER BY v.approved_at ASC NULLS LAST, v.created_at ASC
     LIMIT 10`,
  );

  for (const cand of candidates) {
    if (!isTimeInWindow(nowIst, cand.win_start, cand.win_end)) continue;

    const queue = getRenderQueue();
    const job = await queue.add(
      'render-video',
      { video_id: cand.id, pipeline: cand.pipeline, trigger_type: 'night_cron' },
      { attempts: 1, removeOnComplete: 50, removeOnFail: 50 },
    );
    await videosRepo.createRenderJob({
      video_id: cand.id,
      bullmq_job_id: String(job.id),
      trigger_type: 'night_cron',
    });
    await videosRepo.updateVideoStatus(cand.id, 'rendering');
    process.stdout.write(`[night-scheduler] Dispatched ${cand.id} at ${nowIst} IST\n`);
    break; // Dispatch strictly 1 video per tick
  }
}
