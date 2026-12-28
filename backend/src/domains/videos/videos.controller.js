import { created, ok } from '../../shared/http.js';
import { uploadVideoToYouTube } from '../scheduler/youtubeUploader.js';
import * as service from './videos.service.js';

export async function getVideos(req, res) {
  return ok(res, await service.list(req.validatedQuery));
}

export async function getVideo(req, res) {
  return ok(res, await service.getById(req.params.id));
}

export async function postVideo(req, res) {
  return created(res, await service.create(req.validatedBody));
}

export async function patchVideoBeats(req, res) {
  return ok(res, await service.saveBeats(req.params.id, req.validatedBody.beats_json));
}

export async function postRegenerateBeats(req, res) {
  return ok(res, await service.regenerateBeats(req.params.id, req.body?.provider));
}

export async function postApproveVideo(req, res) {
  return ok(res, await service.approveForNight(req.params.id));
}

export async function postRenderNow(req, res) {
  return ok(res, await service.renderNow(req.params.id));
}

export async function patchVideoDetails(req, res) {
  return ok(res, await service.updateDetails(req.params.id, req.validatedBody));
}

export async function deleteVideo(req, res) {
  return ok(res, await service.remove(req.params.id));
}

export async function postCleanupOrphans(_req, res) {
  return ok(res, await service.cleanupOrphans());
}

export async function postBulkVideos(req, res) {
  return ok(res, await service.bulkAction(req.validatedBody));
}

export async function postPlanTopics(req, res) {
  return ok(res, await service.generateTopicIdeas(req.validatedBody));
}

export async function postPlanBatch(req, res) {
  return created(res, await service.createPlannedBatch(req.validatedBody));
}

export async function patchVideoSchedule(req, res) {
  const updated = await service.setSchedule(req.params.id, req.validatedBody.scheduled_post_at);
  return ok(res, updated);
}

export async function postUploadYouTube(req, res) {
  return ok(res, await uploadVideoToYouTube(req.params.id));
}

export async function postStopQueue(_req, res) {
  return ok(res, await service.stopRunningQueue());
}
