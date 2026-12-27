import path from 'node:path';
import { fileURLToPath } from 'node:url';
import dotenv from 'dotenv';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
dotenv.config({ path: path.resolve(__dirname, '../../.env') });

/**
 * Only module permitted to read process.env across the Express backend.
 */
export const secrets = Object.freeze({
  port: Number(process.env.PORT || 4000),
  nodeEnv: process.env.NODE_ENV || 'development',
  corsOrigin: process.env.CORS_ORIGIN || 'http://localhost:5173',
  supabaseDbUrl: process.env.SUPABASE_DB_URL || '',
  redisUrl: process.env.REDIS_URL || 'redis://127.0.0.1:6379',
  pythonApiUrl: process.env.PYTHON_API_URL || 'http://127.0.0.1:8001',
  internalApiKey: process.env.INTERNAL_API_KEY || 'dev-internal-key',
  jwtSecret: process.env.JWT_SECRET || 'dev-jwt-secret-change-in-prod',
  adminEmail: process.env.ADMIN_EMAIL || 'admin@ckrtechnologies.com',
  adminPassword: process.env.ADMIN_PASSWORD || 'admin123456',
  youtubeClientId: process.env.YOUTUBE_CLIENT_ID || '',
  youtubeClientSecret: process.env.YOUTUBE_CLIENT_SECRET || '',
  youtubeRedirectUri: process.env.YOUTUBE_REDIRECT_URI || '',
  storageRoot: process.env.STORAGE_ROOT || path.resolve(__dirname, '../../../storage/video-studio'),
});
