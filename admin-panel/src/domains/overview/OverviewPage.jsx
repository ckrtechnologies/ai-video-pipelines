import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useGetVideosQuery, useStopRunningQueueMutation } from '../../store/baseApi.js';

export function OverviewPage() {
  const navigate = useNavigate();
  const { data: videos = [] } = useGetVideosQuery({ limit: 100 });
  const [stopRunningQueue, { isLoading: stoppingQueue }] = useStopRunningQueueMutation();
  const [queueMsg, setQueueMsg] = useState('');

  const runningCount = videos.filter((v) => v.status === 'rendering' || v.status === 'beats_generating').length;
  const awaiting = videos.filter((v) => v.status === 'awaiting_approval').length;
  const queuedNight = videos.filter((v) => v.status === 'approved_for_night' || v.status === 'rendering').length;
  const readyUpload = videos.filter((v) => v.status === 'rendered_ready').length;
  const uploaded = videos.filter((v) => ['uploaded_private', 'published'].includes(v.status)).length;

  async function onStopQueue() {
    if (!window.confirm('Stop all queued/running renders and background beat generation?')) return;
    const res = await stopRunningQueue().unwrap();
    const d = res?.data || {};
    setQueueMsg(
      `Stopped queue: drained ${d.drained_waiting ?? 0} waiting job(s), reset ${d.stopped_rendering_videos ?? 0} rendering + ${d.stopped_beats_videos ?? 0} beat-generating video(s).`,
    );
  }

  const kpis = [
    { label: 'Awaiting Beat Gate', val: awaiting, status: 'awaiting_approval' },
    { label: 'Queued Tonight', val: queuedNight, status: 'approved_for_night' },
    { label: 'Ready For YouTube', val: readyUpload, status: 'rendered_ready' },
    { label: 'Uploaded', val: uploaded, status: 'uploaded_private' },
  ];

  return (
    <div>
      <div className="card-header">
        <h1 className="h1">Overview</h1>
        <div style={{ display: 'flex', gap: 10 }}>
          {runningCount > 0 && (
            <button
              type="button"
              className="btn"
              style={{ color: '#b91c1c', borderColor: '#fca5a5', background: '#fef2f2' }}
              onClick={onStopQueue}
              disabled={stoppingQueue}
            >
              {stoppingQueue ? 'Stopping...' : `Stop Queue (${runningCount})`}
            </button>
          )}
          <button type="button" className="btn btn-primary" onClick={() => navigate('/videos')}>
            + New Video
          </button>
        </div>
      </div>

      {queueMsg && (
        <div className="card" style={{ background: '#eff6ff', borderColor: '#bfdbfe', padding: 12, fontSize: 13 }}>
          {queueMsg}
        </div>
      )}

      <div className="kpi-grid">
        {kpis.map((k) => (
          <button
            key={k.label}
            type="button"
            className="kpi-card"
            onClick={() => navigate(`/videos?status=${k.status}`)}
          >
            <div className="kpi-label">{k.label}</div>
            <div className="kpi-val">{k.val}</div>
          </button>
        ))}
      </div>

      <div className="card">
        <div className="card-header">
          <h2 className="h2">Recent Pipeline Activity</h2>
        </div>
        <table className="ckr-table">
          <thead>
            <tr>
              <th>Topic</th>
              <th>Pipeline</th>
              <th>Provider</th>
              <th>Status</th>
              <th>Scheduled Post</th>
            </tr>
          </thead>
          <tbody>
            {videos.slice(0, 12).map((v) => (
              <tr key={v.id} onClick={() => navigate(`/videos/${v.id}`)}>
                <td>{v.topic}</td>
                <td>{v.pipeline}</td>
                <td>{v.beat_provider}</td>
                <td><span className={`badge ${v.status}`}>{v.status.replace(/_/g, ' ')}</span></td>
                <td>{v.scheduled_post_at ? new Date(v.scheduled_post_at).toLocaleString() : '—'}</td>
              </tr>
            ))}
            {videos.length === 0 && (
              <tr><td colSpan={5} style={{ textAlign: 'center', color: '#64748b' }}>No videos yet. Create your first topic under Videos.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
