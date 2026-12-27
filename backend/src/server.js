import cors from 'cors';
import express from 'express';
import helmet from 'helmet';
import morgan from 'morgan';
import swaggerUi from 'swagger-ui-express';
import { dbHealthCheck } from './config/db.js';
import { secrets } from './config/secrets.js';
import authRoutes from './domains/auth/auth.routes.js';
import channelsRoutes from './domains/channels/channels.routes.js';
import pipelinesRoutes from './domains/pipelines/pipelines.routes.js';
import { startSchedulers } from './domains/scheduler/index.js';
import videosRoutes from './domains/videos/videos.routes.js';
import { errorHandler } from './shared/errors.js';
import { ok } from './shared/http.js';
import { buildOpenApiSpec } from './shared/openapi.js';

const app = express();

app.use(helmet({ crossOriginResourcePolicy: { policy: 'cross-origin' } }));
app.use(cors({ origin: secrets.corsOrigin, credentials: true }));
app.use(morgan(secrets.nodeEnv === 'production' ? 'combined' : 'dev'));
app.use(express.json({ limit: '5mb' }));
app.use('/cdn', express.static(secrets.storageRoot));

app.get('/api/health', async (_req, res) => {
  const db = await dbHealthCheck();
  return ok(res, { service: 'ai-video-pipelines-backend', env: secrets.nodeEnv, db });
});

app.use('/api/docs', swaggerUi.serve, swaggerUi.setup(buildOpenApiSpec()));
app.use('/api/auth', authRoutes);
app.use('/api/pipelines', pipelinesRoutes);
app.use('/api/channels', channelsRoutes);
app.use('/api/videos', videosRoutes);

app.use(errorHandler);

app.listen(secrets.port, () => {
  process.stdout.write(`[backend] Express 5 listening on :${secrets.port}\n`);
  startSchedulers();
});
