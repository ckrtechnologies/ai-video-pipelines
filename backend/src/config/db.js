import pg from 'pg';
import { secrets } from './secrets.js';

const { Pool } = pg;

export const pool = secrets.supabaseDbUrl
  ? new Pool({
      connectionString: secrets.supabaseDbUrl,
      max: 5,
      idleTimeoutMillis: 30_000,
      ssl: secrets.supabaseDbUrl.includes('localhost') || secrets.supabaseDbUrl.includes('127.0.0.1')
        ? false
        : { rejectUnauthorized: false },
    })
  : null;

if (pool) {
  pool.on('connect', (client) => {
    client.query('SET search_path TO video_studio, public').catch(() => {});
  });
}

export async function query(text, params = []) {
  if (!pool) {
    throw new Error('SUPABASE_DB_URL is not configured in backend/.env');
  }
  return pool.query(text, params);
}

export async function dbHealthCheck() {
  if (!pool) return { configured: false, ok: false };
  try {
    await pool.query('SELECT 1');
    return { configured: true, ok: true };
  } catch (err) {
    return { configured: true, ok: false, error: err.message };
  }
}
