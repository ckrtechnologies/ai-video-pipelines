import { runNightRenderTick } from './nightScheduler.js';
import { runDailyUploadTick } from './youtubeUploader.js';

export function startSchedulers() {
  const FIVE_MIN = 5 * 60 * 1000;
  setInterval(() => {
    runNightRenderTick().catch((err) => {
      process.stderr.write(`[night-scheduler] error: ${err.message}\n`);
    });
    runDailyUploadTick().catch((err) => {
      process.stderr.write(`[youtube-uploader] error: ${err.message}\n`);
    });
  }, FIVE_MIN);
}
