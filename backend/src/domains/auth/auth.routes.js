import { Router } from 'express';
import { requireAuth } from '../../shared/authMiddleware.js';
import { validateBody } from '../../shared/validate.js';
import { registry } from '../../shared/openapi.js';
import * as controller from './auth.controller.js';
import { loginSchema } from './auth.validation.js';

registry.registerPath({
  method: 'post',
  path: '/auth/login',
  tags: ['Auth'],
  request: { body: { content: { 'application/json': { schema: loginSchema } } } },
  responses: { 200: { description: 'JWT token and admin user' } },
});

const router = Router();
router.post('/login', validateBody(loginSchema), controller.postLogin);
router.get('/me', requireAuth, controller.getMe);

export default router;
