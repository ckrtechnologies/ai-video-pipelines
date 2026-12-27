import { google } from 'googleapis';
import { secrets } from '../../config/secrets.js';
import { AppError } from '../../shared/errors.js';
import { created, ok } from '../../shared/http.js';
import * as repo from './channels.repository.js';
import * as service from './channels.service.js';

function createOAuthClient() {
  if (!secrets.youtubeClientId || !secrets.youtubeClientSecret) {
    throw new AppError(400, 'YOUTUBE_OAUTH_MISSING', 'Set YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET in backend/.env');
  }
  return new google.auth.OAuth2(
    secrets.youtubeClientId,
    secrets.youtubeClientSecret,
    secrets.youtubeRedirectUri || 'http://localhost:4000/api/channels/youtube/callback',
  );
}

export async function getChannels(_req, res) {
  return ok(res, await service.list());
}

export async function postChannel(req, res) {
  return created(res, await service.create(req.validatedBody));
}

export async function patchChannel(req, res) {
  return ok(res, await service.update(req.params.id, req.validatedBody));
}

export async function getYouTubeAuthUrl(req, res) {
  const oauth2 = createOAuthClient();
  const url = oauth2.generateAuthUrl({
    access_type: 'offline',
    prompt: 'consent',
    scope: [
      'https://www.googleapis.com/auth/youtube.upload',
      'https://www.googleapis.com/auth/youtube.readonly',
    ],
    state: req.params.id,
  });
  return ok(res, { url });
}

export async function getYouTubeCallback(req, res) {
  const code = String(req.query.code || '');
  const channelId = String(req.query.state || '');
  if (!code || !channelId) {
    throw new AppError(400, 'OAUTH_CALLBACK_INVALID', 'Missing code or state parameter');
  }
  const oauth2 = createOAuthClient();
  const { tokens } = await oauth2.getToken(code);
  if (!tokens.refresh_token) {
    throw new AppError(400, 'NO_REFRESH_TOKEN', 'Google did not return a refresh_token; revoke app access and reconnect');
  }
  await repo.saveYouTubeRefreshToken(channelId, tokens.refresh_token);
  const baseOrigin = secrets.corsOrigin.replace(/\/$/, '');
  return res.redirect(`${baseOrigin}/admin/channels?youtube=connected`);
}
