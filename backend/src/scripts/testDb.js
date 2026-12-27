import { dbHealthCheck, query } from '../config/db.js';
import { secrets } from '../config/secrets.js';

if (!secrets.supabaseDbUrl) {
  process.stderr.write(
    'SUPABASE_DB_URL is missing in backend/.env.\n'
    + 'Open backend/.env and set SUPABASE_DB_URL to your Supabase Session Pooler URI (with your DB password).\n',
  );
  process.exit(1);
}

const health = await dbHealthCheck();
process.stdout.write(`Health: ${JSON.stringify(health)}\n`);
if (!health.ok) {
  process.exit(1);
}

const { rows } = await query(
  `SELECT table_name
   FROM information_schema.tables
   WHERE table_schema = 'public'
     AND table_name IN ('users', 'channels', 'videos', 'video_assets', 'render_jobs')
   ORDER BY table_name`,
);
process.stdout.write(`Tables: ${JSON.stringify(rows.map((r) => r.table_name))}\n`);
process.exit(0);
