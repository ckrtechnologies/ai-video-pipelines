import { query } from '../../config/db.js';

export async function findUserByEmail(email) {
  const { rows } = await query(
    'SELECT id, email, password_hash, name, role, created_at FROM video_studio.users WHERE email = $1 LIMIT 1',
    [email],
  );
  return rows[0] || null;
}

export async function countUsers() {
  const { rows } = await query('SELECT COUNT(*)::int AS total FROM video_studio.users');
  return rows[0]?.total || 0;
}

export async function createUser({ email, passwordHash, name, role = 'admin' }) {
  const { rows } = await query(
    `INSERT INTO video_studio.users (email, password_hash, name, role)
     VALUES ($1, $2, $3, $4)
     RETURNING id, email, name, role, created_at`,
    [email, passwordHash, name, role],
  );
  return rows[0];
}
