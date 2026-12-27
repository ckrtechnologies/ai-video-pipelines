import { Router } from 'express';
import { requireAuth } from '../../shared/authMiddleware.js';
import { registry } from '../../shared/openapi.js';
import { listPipelines } from './pipelines.controller.js';

registry.registerPath({
  method: 'get',
  path: '/pipelines',
  tags: ['Pipelines'],
  security: [{ BearerAuth: [] }],
  responses: { 200: { description: 'Available rendering pipelines from Python registry' } },
});

const router = Router();
router.get('/', requireAuth, listPipelines);

export default router;
