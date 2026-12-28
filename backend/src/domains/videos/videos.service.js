import fs from 'node:fs';
import path from 'node:path';
import { getRenderQueue } from '../../config/redis.js';
import { secrets } from '../../config/secrets.js';
import { AppError } from '../../shared/errors.js';
import * as repo from './videos.repository.js';

async function callPython(path, body) {
  const resp = await fetch(`${secrets.pythonApiUrl}${path}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Internal-Key': secrets.internalApiKey,
    },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(300_000),
  });
  const json = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new AppError(502, 'PYTHON_SERVICE_ERROR', json.detail || 'Python service call failed');
  }
  return json;
}

export async function list(filters) {
  return repo.listVideos(filters);
}

export async function getById(id) {
  const video = await repo.getVideoById(id);
  if (!video) throw new AppError(404, 'VIDEO_NOT_FOUND', 'Video not found');
  return video;
}

export async function create(payload) {
  const hasManualBeats = Boolean(payload.beats_json);
  const initialStatus = hasManualBeats ? 'awaiting_approval' : 'beats_generating';
  const video = await repo.createVideo({ ...payload, status: initialStatus });

  if (hasManualBeats) {
    try {
      const audit = await callPython('/beats/validate', {
        pipeline: video.pipeline,
        beats_json: payload.beats_json,
      });
      return repo.updateVideoBeats(video.id, {
        beats_json: payload.beats_json,
        audit_summary: audit,
        status: 'awaiting_approval',
      });
    } catch {
      return video;
    }
  }

  try {
    const generated = await callPython('/beats/generate', {
      topic: video.topic,
      pipeline: video.pipeline,
      provider: video.beat_provider,
      target_duration_min: video.target_duration_min,
      style_id: video.style_id,
    });
    return repo.updateVideoBeats(video.id, {
      beats_json: generated.beats_json,
      audit_summary: generated.audit_summary || null,
      status: 'awaiting_approval',
    });
  } catch (err) {
    return repo.updateVideoStatus(video.id, 'draft', { error_message: `Beat generation pending: ${err.message}` });
  }
}

export async function regenerateBeats(id, providerOverride = null) {
  const video = await getById(id);
  const provider = providerOverride || video.beat_provider;
  const generated = await callPython('/beats/generate', {
    topic: video.topic,
    pipeline: video.pipeline,
    provider,
    target_duration_min: video.target_duration_min,
    style_id: video.style_id,
  });
  return repo.updateVideoBeats(id, {
    beats_json: generated.beats_json,
    audit_summary: generated.audit_summary || null,
    status: 'awaiting_approval',
  });
}

export async function saveBeats(id, beats_json) {
  const video = await getById(id);
  let audit_summary = null;
  try {
    audit_summary = await callPython('/beats/validate', {
      pipeline: video.pipeline,
      beats_json,
    });
  } catch {
    audit_summary = { note: 'Python validator offline; saved raw beats' };
  }
  return repo.updateVideoBeats(id, {
    beats_json,
    audit_summary,
    status: 'awaiting_approval',
  });
}

export async function setSchedule(id, scheduledPostAt) {
  await getById(id);
  return repo.updateVideoSchedule(id, scheduledPostAt);
}

export async function generateTopicIdeas({ niche, count, provider }) {
  return callPython('/topics/generate', { niche, count, provider });
}

export async function createPlannedBatch({ channel_id, pipeline, beat_provider, target_duration_min, items }) {
  const createdVideos = [];
  for (const it of items) {
    const row = await repo.createVideo({
      channel_id,
      topic: it.topic,
      pipeline,
      beat_provider,
      target_duration_min,
      status: 'draft',
      scheduled_post_at: it.scheduled_post_at,
    });
    createdVideos.push(row);
  }
  return createdVideos;
}

export async function updateDetails(id, patch) {
  await getById(id);
  return repo.updateVideoDetails(id, patch);
}

function getDirSizeBytes(dirPath) {
  let total = 0;
  for (const entry of fs.readdirSync(dirPath, { withFileTypes: true })) {
    const full = path.join(dirPath, entry.name);
    if (entry.isDirectory()) total += getDirSizeBytes(full);
    else if (entry.isFile()) total += fs.statSync(full).size;
  }
  return total;
}

export async function remove(id) {
  await getById(id);
  await repo.deleteVideo(id);
  const dirPath = path.join(secrets.storageRoot, id);
  let freedBytes = 0;
  if (fs.existsSync(dirPath)) {
    freedBytes = getDirSizeBytes(dirPath);
    fs.rmSync(dirPath, { recursive: true, force: true });
  }
  return { deleted: id, freed_mb: Number((freedBytes / 1048576).toFixed(2)) };
}

export async function cleanupOrphans() {
  if (!fs.existsSync(secrets.storageRoot)) {
    return { removed: [], freed_mb: 0 };
  }
  const activeIds = new Set(await repo.listAllVideoIds());
  const removed = [];
  let freedBytes = 0;

  for (const entry of fs.readdirSync(secrets.storageRoot, { withFileTypes: true })) {
    if (!entry.isDirectory()) continue;
    if (!activeIds.has(entry.name)) {
      const full = path.join(secrets.storageRoot, entry.name);
      freedBytes += getDirSizeBytes(full);
      fs.rmSync(full, { recursive: true, force: true });
      removed.push(entry.name);
    }
  }
  return { removed, freed_mb: Number((freedBytes / 1048576).toFixed(2)) };
}

let stopBulkBeatsRequested = false;

export async function bulkAction({ ids, action, patch = {} }) {
  if (action === 'delete') {
    let totalFreed = 0;
    for (const id of ids) {
      const res = await remove(id).catch(() => null);
      if (res) totalFreed += res.freed_mb;
    }
    return { count: ids.length, action: 'delete', freed_mb: Number(totalFreed.toFixed(2)) };
  }

  if (action === 'generate_beats') {
    stopBulkBeatsRequested = false;
    // Run sequentially in background so HTTP responds immediately and LLM rate limits are respected
    setImmediate(async () => {
      for (const id of ids) {
        if (stopBulkBeatsRequested) break;
        try {
          await repo.updateVideoStatus(id, 'beats_generating');
          await regenerateBeats(id);
        } catch (err) {
          await repo.updateVideoStatus(id, 'draft', { error_message: `Bulk beat generation failed: ${err.message}` }).catch(() => {});
        }
      }
    });
    return { count: ids.length, action: 'generate_beats', queued_in_background: true };
  }

  if (action === 'approve') {
    let approvedCount = 0;
    for (const id of ids) {
      try {
        await approveForNight(id);
        approvedCount += 1;
      } catch {
        // Skip videos without beats_json
      }
    }
    return { count: approvedCount, action: 'approve' };
  }

  if (action === 'render_now') {
    let queuedCount = 0;
    for (const id of ids) {
      try {
        await renderNow(id);
        queuedCount += 1;
      } catch {
        // Skip videos without beats_json
      }
    }
    return { count: queuedCount, action: 'render_now' };
  }

  const { publish_time_ist, ...fieldPatch } = patch;
  for (const id of ids) {
    if (Object.keys(fieldPatch).length > 0) {
      await repo.updateVideoDetails(id, fieldPatch);
    }
    if (publish_time_ist) {
      const v = await repo.getVideoById(id);
      if (v?.scheduled_post_at) {
        const dKey = new Intl.DateTimeFormat('en-CA', {
          timeZone: 'Asia/Kolkata',
          year: 'numeric',
          month: '2-digit',
          day: '2-digit',
        }).format(new Date(v.scheduled_post_at));
        const nextIso = new Date(`${dKey}T${publish_time_ist}:00+05:30`).toISOString();
        await repo.updateVideoSchedule(id, nextIso);
      }
    }
  }
  return { count: ids.length, action: 'update' };
}

export async function approveForNight(id) {
  const video = await getById(id);
  if (!video.beats_json) {
    throw new AppError(400, 'NO_BEATS', 'Cannot approve a video without beats_json');
  }
  return repo.updateVideoStatus(id, 'approved_for_night', { approved: true });
}

export async function renderNow(id) {
  const video = await getById(id);
  if (!video.beats_json) {
    throw new AppError(400, 'NO_BEATS', 'Cannot render a video without beats_json');
  }
  const queue = getRenderQueue();
  const job = await queue.add(
    'render-video',
    { video_id: video.id, pipeline: video.pipeline, trigger_type: 'manual_override' },
    { attempts: 1, removeOnComplete: 50, removeOnFail: 50 },
  );
  await repo.createRenderJob({ video_id: video.id, bullmq_job_id: String(job.id), trigger_type: 'manual_override' });
  return repo.updateVideoStatus(id, 'rendering', { approved: true });
}

export async function stopRunningQueue() {
  stopBulkBeatsRequested = true;
  const queue = getRenderQueue();
  const counts = await queue.getJobCounts('wait', 'delayed', 'active');
  await queue.drain(true);
  const dbRes = await repo.stopRunningJobs();
  return {
    drained_waiting: counts.wait || 0,
    drained_delayed: counts.delayed || 0,
    active_workers: counts.active || 0,
    ...dbRes,
  };
}
