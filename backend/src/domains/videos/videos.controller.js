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

export async function postUploadYouTube(req, res) {
  return ok(res, await uploadVideoToYouTube(req.params.id));
}
