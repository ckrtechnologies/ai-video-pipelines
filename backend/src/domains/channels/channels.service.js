import { AppError } from '../../shared/errors.js';
import * as repo from './channels.repository.js';

export async function list() {
  return repo.listChannels();
}

export async function create(data) {
  return repo.createChannel(data);
}

export async function update(id, patch) {
  const updated = await repo.updateChannel(id, patch);
  if (!updated) throw new AppError(404, 'CHANNEL_NOT_FOUND', 'Channel not found');
  return updated;
}
