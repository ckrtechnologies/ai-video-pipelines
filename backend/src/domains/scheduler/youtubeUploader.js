import fs from 'node:fs';
import { google } from 'googleapis';
import { pool, query } from '../../config/db.js';
import { secrets } from '../../config/secrets.js';
import { AppError } from '../../shared/errors.js';

function getIstTimeString() {
  return new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Kolkata',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  }).format(new Date());
}

export async function uploadVideoToYouTube(videoId) {
  const { rows } = await query(
    `SELECT v.*, c.oauth_refresh_token_enc, c.youtube_privacy,
            a.video_path, a.thumbnail_path, a.yt_title, a.yt_description, a.yt_tags
     FROM public.videos v
     JOIN public.channels c ON c.id = v.channel_id
     LEFT JOIN public.video_assets a ON a.video_id = v.id
     WHERE v.id = $1`,
    [videoId],
  );
  const row = rows[0];
  if (!row) throw new AppError(404, 'VIDEO_NOT_FOUND', 'Video not found');
  if (!row.video_path || !fs.existsSync(row.video_path)) {
    throw new AppError(400, 'VIDEO_FILE_MISSING', 'Rendered MP4 file not found on disk');
  }
  if (!secrets.youtubeClientId || !secrets.youtubeClientSecret || !row.oauth_refresh_token_enc) {
    throw new AppError(400, 'YOUTUBE_NOT_CONFIGURED', 'Configure YouTube OAuth2 client & refresh token first');
  }

  const oauth2 = new google.auth.OAuth2(
    secrets.youtubeClientId,
    secrets.youtubeClientSecret,
    secrets.youtubeRedirectUri,
  );
  oauth2.setCredentials({ refresh_token: row.oauth_refresh_token_enc });
  const youtube = google.youtube({ version: 'v3', auth: oauth2 });

  await query("UPDATE public.videos SET status = 'uploading_youtube', updated_at = NOW() WHERE id = $1", [videoId]);

  try {
    const privacy = row.youtube_privacy === 'unlisted' ? 'unlisted' : 'private';
    const insertRes = await youtube.videos.insert({
      part: ['snippet', 'status'],
      requestBody: {
        snippet: {
          title: row.yt_title || row.topic,
          description: row.yt_description || row.topic,
          tags: Array.isArray(row.yt_tags) ? row.yt_tags : [],
          categoryId: '28',
        },
        status: {
          privacyStatus: privacy,
          selfDeclaredMadeForKids: false,
        },
      },
      media: { body: fs.createReadStream(row.video_path) },
    });

    const ytId = insertRes.data.id;
    const ytUrl = `https://studio.youtube.com/video/${ytId}/edit`;
    let thumbWarn = null;

    if (ytId && row.thumbnail_path && fs.existsSync(row.thumbnail_path)) {
      try {
        await youtube.thumbnails.set({
          videoId: ytId,
          media: { body: fs.createReadStream(row.thumbnail_path) },
        });
      } catch (thumbErr) {
        thumbWarn = `Video uploaded, but custom thumbnail was skipped (${thumbErr.message}). Verify phone in YouTube Studio -> Settings -> Channel -> Feature eligibility -> Intermediate features.`;
      }
    }

    const { rows: updated } = await query(
      `UPDATE public.videos
       SET status = 'uploaded_private', youtube_video_id = $2, youtube_url = $3, error_message = $4, updated_at = NOW()
       WHERE id = $1 RETURNING *`,
      [videoId, ytId, ytUrl, thumbWarn],
    );
    return updated[0];
  } catch (err) {
    await query(
      "UPDATE public.videos SET status = 'failed', error_message = $2, updated_at = NOW() WHERE id = $1",
      [videoId, `YouTube upload failed: ${err.message}`],
    );
    throw err;
  }
}

export async function runDailyUploadTick() {
  if (!pool) return;
  const nowIst = getIstTimeString();

  const { rows: ready } = await query(
    `SELECT v.id, v.scheduled_post_at, c.daily_post_time_ist::text AS post_time
     FROM public.videos v
     JOIN public.channels c ON c.id = v.channel_id
     WHERE v.status = 'rendered_ready'
       AND c.auto_upload_enabled = TRUE
       AND c.oauth_refresh_token_enc IS NOT NULL
       AND (
         (v.scheduled_post_at IS NOT NULL AND v.scheduled_post_at <= NOW())
         OR (v.scheduled_post_at IS NULL AND $1 >= c.daily_post_time_ist::text)
       )
     ORDER BY v.created_at ASC
     LIMIT 1`,
    [nowIst],
  );

  if (ready[0]) {
    await uploadVideoToYouTube(ready[0].id);
  }
}
