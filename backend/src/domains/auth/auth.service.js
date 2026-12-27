import bcrypt from 'bcryptjs';
import { secrets } from '../../config/secrets.js';
import { AppError } from '../../shared/errors.js';
import { signToken } from '../../shared/authMiddleware.js';
import * as repo from './auth.repository.js';

export async function login({ email, password }) {
  const total = await repo.countUsers();
  if (total === 0 && email === secrets.adminEmail && password === secrets.adminPassword) {
    const hash = await bcrypt.hash(password, 10);
    const createdUser = await repo.createUser({
      email,
      passwordHash: hash,
      name: 'Channel Admin',
      role: 'admin',
    });
    return { token: signToken(createdUser), user: createdUser };
  }

  const user = await repo.findUserByEmail(email);
  if (!user) {
    throw new AppError(401, 'INVALID_CREDENTIALS', 'Invalid email or password');
  }
  const valid = await bcrypt.compare(password, user.password_hash);
  if (!valid) {
    throw new AppError(401, 'INVALID_CREDENTIALS', 'Invalid email or password');
  }

  const safeUser = { id: user.id, email: user.email, name: user.name, role: user.role };
  return { token: signToken(safeUser), user: safeUser };
}
