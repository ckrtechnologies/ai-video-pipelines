import jwt from 'jsonwebtoken';
import { secrets } from '../config/secrets.js';
import { AppError } from './errors.js';

export function signToken(user) {
  return jwt.sign(
    { sub: user.id, email: user.email, role: user.role, name: user.name },
    secrets.jwtSecret,
    { expiresIn: '7d' },
  );
}

export function requireAuth(req, _res, next) {
  const header = req.headers.authorization || '';
  const token = header.startsWith('Bearer ') ? header.slice(7) : '';
  if (!token) {
    throw new AppError(401, 'UNAUTHORIZED', 'Missing bearer token');
  }
  try {
    req.user = jwt.verify(token, secrets.jwtSecret);
    next();
  } catch {
    throw new AppError(401, 'UNAUTHORIZED', 'Invalid or expired token');
  }
}
