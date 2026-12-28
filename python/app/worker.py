from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import psycopg
from bullmq import Worker

from app.config import settings
from app.services.registry import load_pipeline_adapter


def _db_connect() -> psycopg.Connection:
    if not settings.supabase_db_url:
        raise RuntimeError("SUPABASE_DB_URL is not configured in python/.env")
    return psycopg.connect(settings.supabase_db_url)


async def process_render_job(job: Any, _token: str) -> dict[str, Any]:
    data = job.data or {}
    video_id = str(data["video_id"])

    with _db_connect() as conn:
        row = conn.execute(
            "SELECT id, topic, pipeline, beats_json FROM public.videos WHERE id = %s",
            (video_id,),
        ).fetchone()
        if not row:
            raise RuntimeError(f"Video {video_id} not found in DB")
        _, topic, pipeline_id, beats_json = row
        if not beats_json:
            raise RuntimeError(f"Video {video_id} has no beats_json")

        jrow = conn.execute(
            "SELECT current_stage FROM public.render_jobs WHERE video_id = %s AND bullmq_job_id = %s",
            (video_id, str(job.id)),
        ).fetchone()
        if jrow and jrow[0] == "cancelled_by_user":
            return {"status": "cancelled", "video_id": video_id}

        conn.execute(
            "UPDATE public.render_jobs SET status = 'running', started_at = NOW(), current_stage = 'rendering' WHERE video_id = %s AND bullmq_job_id = %s",
            (video_id, str(job.id)),
        )
        conn.commit()

    work_dir = Path(settings.storage_root) / video_id
    progress_file = work_dir / "build" / "progress.json"
    stop_poll = asyncio.Event()

    async def _poll_progress() -> None:
        last_pct = -1
        while not stop_poll.is_set():
            try:
                if progress_file.exists():
                    pdata = json.loads(progress_file.read_text(encoding="utf-8"))
                    pct = int(min(99, max(0, round(float(pdata.get("pct", 0))))))
                    stage = str(pdata.get("stage", "rendering"))
                    detail = str(pdata.get("detail", ""))
                    label = f"{stage}: {detail}" if detail else stage
                    if pct != last_pct:
                        last_pct = pct
                        with _db_connect() as conn:
                            conn.execute(
                                "UPDATE public.render_jobs SET progress_pct = %s, current_stage = %s WHERE video_id = %s AND bullmq_job_id = %s",
                                (pct, label[:180], video_id, str(job.id)),
                            )
                            conn.commit()
            except Exception:
                pass
            await asyncio.sleep(2.5)

    poll_task = asyncio.create_task(_poll_progress())
    try:
        _, adapter = load_pipeline_adapter(pipeline_id)
        pack = await asyncio.to_thread(adapter.render, beats_json, work_dir, 30)
        stop_poll.set()
        await poll_task

        with _db_connect() as conn:
            jrow = conn.execute(
                "SELECT current_stage FROM public.render_jobs WHERE video_id = %s AND bullmq_job_id = %s",
                (video_id, str(job.id)),
            ).fetchone()
            if jrow and jrow[0] == "cancelled_by_user":
                return {"status": "cancelled", "video_id": video_id}
            conn.execute(
                """
                INSERT INTO public.video_assets (
                  video_id, video_path, thumbnail_path, shorts_paths, qa_report_path, sync_report_path,
                  yt_title, yt_description, yt_tags, yt_chapters, duration_sec, file_size_bytes
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (video_id) DO UPDATE SET
                  video_path = EXCLUDED.video_path,
                  thumbnail_path = EXCLUDED.thumbnail_path,
                  shorts_paths = EXCLUDED.shorts_paths,
                  qa_report_path = EXCLUDED.qa_report_path,
                  sync_report_path = EXCLUDED.sync_report_path,
                  yt_title = EXCLUDED.yt_title,
                  yt_description = EXCLUDED.yt_description,
                  yt_tags = EXCLUDED.yt_tags,
                  yt_chapters = EXCLUDED.yt_chapters,
                  duration_sec = EXCLUDED.duration_sec,
                  file_size_bytes = EXCLUDED.file_size_bytes,
                  updated_at = NOW()
                """,
                (
                    video_id,
                    pack.get("video_path"),
                    pack.get("thumbnail_path"),
                    json.dumps(pack.get("shorts_paths", [])),
                    pack.get("qa_report_path"),
                    pack.get("sync_report_path"),
                    pack.get("yt_title"),
                    pack.get("yt_description"),
                    json.dumps(pack.get("yt_tags", [])),
                    json.dumps(pack.get("yt_chapters", [])),
                    pack.get("duration_sec", 0),
                    pack.get("file_size_bytes", 0),
                ),
            )
            conn.execute(
                "UPDATE public.videos SET status = 'rendered_ready', error_message = NULL, updated_at = NOW() WHERE id = %s",
                (video_id,),
            )
            conn.execute(
                "UPDATE public.render_jobs SET status = 'completed', progress_pct = 100, current_stage = 'done', finished_at = NOW() WHERE video_id = %s AND bullmq_job_id = %s",
                (video_id, str(job.id)),
            )
            conn.commit()
        return {"video_id": video_id, "video_path": pack.get("video_path")}

    except Exception as exc:
        stop_poll.set()
        await poll_task
        with _db_connect() as conn:
            jrow = conn.execute(
                "SELECT current_stage FROM public.render_jobs WHERE video_id = %s AND bullmq_job_id = %s",
                (video_id, str(job.id)),
            ).fetchone()
            if jrow and jrow[0] == "cancelled_by_user":
                return {"status": "cancelled", "video_id": video_id}
            conn.execute(
                "UPDATE public.videos SET status = 'failed', error_message = %s, updated_at = NOW() WHERE id = %s",
                (str(exc)[:1000], video_id),
            )
            conn.execute(
                "UPDATE public.render_jobs SET status = 'failed', current_stage = 'failed', logs_tail = %s, finished_at = NOW() WHERE video_id = %s AND bullmq_job_id = %s",
                (str(exc)[-2000:], video_id, str(job.id)),
            )
            conn.commit()
        raise


async def main() -> None:
    worker = Worker(
        "py-render",
        process_render_job,
        {"connection": settings.redis_url, "concurrency": max(1, settings.render_concurrency)},
    )
    print(f"[python-worker] Listening on BullMQ queue 'py-render' (concurrency={max(1, settings.render_concurrency)})...")
    try:
        while True:
            await asyncio.sleep(3600)
    finally:
        await worker.close()


if __name__ == "__main__":
    asyncio.run(main())
