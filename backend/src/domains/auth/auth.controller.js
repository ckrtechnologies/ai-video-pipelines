import { ok } from '../../shared/http.js';
import * as service from './auth.service.js';

export async function postLogin(req, res) {
  const result = await service.login(req.validatedBody);
  return ok(res, result);
}

export async function getMe(req, res) {
  return ok(res, { user: req.user });
}
