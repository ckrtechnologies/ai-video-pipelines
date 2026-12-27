import { created, ok } from '../../shared/http.js';
import * as service from './channels.service.js';

export async function getChannels(_req, res) {
  return ok(res, await service.list());
}

export async function postChannel(req, res) {
  return created(res, await service.create(req.validatedBody));
}

export async function patchChannel(req, res) {
  return ok(res, await service.update(req.params.id, req.validatedBody));
}
