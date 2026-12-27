import IORedis from 'ioredis';
import { Queue } from 'bullmq';
import { secrets } from './secrets.js';

let connection = null;
let renderQueue = null;

export function getRedisConnection() {
  if (!connection) {
    connection = new IORedis(secrets.redisUrl, {
      maxRetriesPerRequest: null,
      lazyConnect: true,
    });
  }
  return connection;
}

export function getRenderQueue() {
  if (!renderQueue) {
    renderQueue = new Queue('py-render', { connection: getRedisConnection() });
  }
  return renderQueue;
}
