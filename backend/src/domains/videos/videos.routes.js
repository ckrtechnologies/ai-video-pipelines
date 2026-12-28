import { Router } from 'express';
import { requireAuth } from '../../shared/authMiddleware.js';
import { validateBody, validateQuery } from '../../shared/validate.js';
import { registry } from '../../shared/openapi.js';
import * as controller from './videos.controller.js';
import {
  bulkVideosSchema,
  createVideoSchema,
  listVideosQuerySchema,
  planBatchSchema,
  planTopicsSchema,
  updateBeatsSchema,
  updateScheduleSchema,
  updateVideoSchema,
} from './videos.validation.js';

registry.registerPath({
  method: 'get',
  path: '/videos',
  tags: ['Videos'],
  security: [{ BearerAuth: [] }],
  responses: { 200: { description: 'List videos in Beat Gate, Queue, or Published' } },
});

registry.registerPath({
  method: 'post',
  path: '/videos',
  tags: ['Videos'],
  security: [{ BearerAuth: [] }],
  request: { body: { content: { 'application/json': { schema: createVideoSchema } } } },
  responses: { 201: { description: 'Created video & triggered beat generation' } },
});

const router = Router();
router.use(requireAuth);
router.get('/', validateQuery(listVideosQuerySchema), controller.getVideos);
router.post('/', validateBody(createVideoSchema), controller.postVideo);
router.post('/plan-topics', validateBody(planTopicsSchema), controller.postPlanTopics);
router.post('/plan-batch', validateBody(planBatchSchema), controller.postPlanBatch);
router.post('/bulk', validateBody(bulkVideosSchema), controller.postBulkVideos);
router.post('/cleanup-orphans', controller.postCleanupOrphans);
router.post('/queue/stop', controller.postStopQueue);
router.get('/:id', controller.getVideo);
router.patch('/:id', validateBody(updateVideoSchema), controller.patchVideoDetails);
router.delete('/:id', controller.deleteVideo);
router.patch('/:id/beats', validateBody(updateBeatsSchema), controller.patchVideoBeats);
router.patch('/:id/schedule', validateBody(updateScheduleSchema), controller.patchVideoSchedule);
router.post('/:id/regenerate-beats', controller.postRegenerateBeats);
router.post('/:id/approve', controller.postApproveVideo);
router.post('/:id/render-now', controller.postRenderNow);
router.post('/:id/upload-youtube', controller.postUploadYouTube);

export default router;
