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
    signal: AbortSignal.timeout(180_000),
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
