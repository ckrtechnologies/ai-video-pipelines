import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  useApproveVideoMutation,
  useGetVideoQuery,
  useRenderVideoNowMutation,
  useUpdateVideoBeatsMutation,
} from '../../store/baseApi.js';

export function VideoDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { data: video, isLoading } = useGetVideoQuery(id);
  const [saveBeats, { isLoading: saving }] = useUpdateVideoBeatsMutation();
  const [approve, { isLoading: approving }] = useApproveVideoMutation();
  const [renderNow, { isLoading: queuing }] = useRenderVideoNowMutation();

  const [beatsText, setBeatsText] = useState('');
  const [msg, setMsg] = useState('');

  useEffect(() => {
    if (video?.beats_json) {
      setBeatsText(JSON.stringify(video.beats_json, null, 2));
    }
  }, [video]);

  if (isLoading || !video) return <div className="card">Loading video cockpit...</div>;

  async function handleSaveBeats() {
    setMsg('');
    try {
      const parsed = JSON.parse(beatsText);
      await saveBeats({ id, beats_json: parsed }).unwrap();
      setMsg('Beats validated & saved.');
    } catch (e) {
      setMsg(e?.data?.error?.message || 'Invalid JSON syntax.');
    }
  }

  async function handleApprove() {
    setMsg('');
    await approve(id).unwrap();
    setMsg('Approved! Queued for next Night Render Window.');
  }

  async function handleRenderNow() {
    setMsg('');
    await renderNow(id).unwrap();
    setMsg('Dispatched to py-render worker immediately.');
  }

  return (
    <div>
      <div className="card-header">
        <div>
          <button type="button" className="btn" onClick={() => navigate('/videos')} style={{ marginBottom: 8 }}>← Back to Videos</button>
          <h1 className="h1">{video.topic}</h1>
          <div style={{ fontSize: 13, color: '#64748b', marginTop: 4 }}>
            Pipeline: <strong>{video.pipeline}</strong> · Provider: <strong>{video.beat_provider}</strong> ·{' '}
            <span className={`badge ${video.status}`}>{video.status.replace(/_/g, ' ')}</span>
          </div>
        </div>
        <div style={{ display: 'flex', gap: 10 }}>
          <button type="button" className="btn" onClick={handleSaveBeats} disabled={saving}>
            {saving ? 'Validating...' : 'Save & Validate Beats'}
          </button>
          <button type="button" className="btn btn-success" onClick={handleApprove} disabled={approving || !video.beats_json}>
            Approve for Night Render
          </button>
          <button type="button" className="btn btn-warn" onClick={handleRenderNow} disabled={queuing || !video.beats_json}>
            Render Now (Override)
          </button>
        </div>
      </div>

      {msg && <div className="card" style={{ background: '#eff6ff', borderColor: '#bfdbfe', padding: 12, fontSize: 13 }}>{msg}</div>}
      {video.error_message && <div className="card" style={{ background: '#fef2f2', borderColor: '#fecaca', padding: 12, fontSize: 13, color: '#991b1b' }}>{video.error_message}</div>}

      <div className="form-grid">
        <div className="card">
          <h2 className="h2" style={{ marginBottom: 10 }}>Beat Approval Gate (`beats.json`)</h2>
          <textarea
            className="textarea"
            style={{ minHeight: 420 }}
            value={beatsText}
            onChange={(e) => setBeatsText(e.target.value)}
            placeholder="Paste or edit beats.json here..."
          />
        </div>

        <div>
          <div className="card">
            <h2 className="h2" style={{ marginBottom: 10 }}>Pre-Render Audit Summary</h2>
            <pre style={{ fontSize: 12, background: '#f8fafc', padding: 12, borderRadius: 8, overflow: 'auto', maxHeight: 210 }}>
              {JSON.stringify(video.audit_summary || { note: 'No audit yet' }, null, 2)}
            </pre>
          </div>

          <div className="card">
            <h2 className="h2" style={{ marginBottom: 10 }}>YouTube Upload Asset Pack</h2>
            {video.video_path ? (
              <div style={{ fontSize: 13, lineHeight: 1.7 }}>
                <div><strong>Title:</strong> {video.yt_title}</div>
                <div><strong>Video File:</strong> <code>{video.video_path}</code></div>
                <div><strong>Thumbnail:</strong> <code>{video.thumbnail_path || '—'}</code></div>
                <div><strong>Duration:</strong> {video.duration_sec}s</div>
                {video.youtube_url && (
                  <div><strong>YouTube:</strong> <a href={video.youtube_url} target="_blank" rel="noreferrer">{video.youtube_url}</a></div>
                )}
              </div>
            ) : (
              <div style={{ fontSize: 13, color: '#64748b' }}>
                Assets will be generated and packaged here after night render completes.
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
