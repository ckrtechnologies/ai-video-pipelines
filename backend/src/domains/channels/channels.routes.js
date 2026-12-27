import { Router } from 'express';
import { requireAuth } from '../../shared/authMiddleware.js';
import { validateBody } from '../../shared/validate.js';
import { registry } from '../../shared/openapi.js';
import * as controller from './channels.controller.js';
import { createChannelSchema, updateChannelSchema } from './channels.validation.js';

registry.registerPath({
  method: 'get',
  path: '/channels',
  tags: ['Channels'],
  security: [{ BearerAuth: [] }],
  responses: { 200: { description: 'List channels and night/daily schedule settings' } },
});

registry.registerPath({
  method: 'post',
  path: '/channels',
  tags: ['Channels'],
  security: [{ BearerAuth: [] }],
  request: { body: { content: { 'application/json': { schema: createChannelSchema } } } },
  responses: { 201: { description: 'Created channel' } },
});

const router = Router();
router.get('/youtube/callback', controller.getYouTubeCallback);
router.use(requireAuth);
router.get('/', controller.getChannels);
router.post('/', validateBody(createChannelSchema), controller.postChannel);
router.patch('/:id', validateBody(updateChannelSchema), controller.patchChannel);
router.get('/:id/youtube/connect', controller.getYouTubeAuthUrl);

export default router;
