import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  useApproveVideoMutation,
  useGetVideoQuery,
  useRegenerateBeatsMutation,
  useRenderVideoNowMutation,
  useUpdateVideoBeatsMutation,
  useUploadYouTubeMutation,
} from '../../store/baseApi.js';

function toCdnUrl(filePath) {
  if (!filePath) return '';
  const idx = filePath.indexOf('video-studio/');
  if (idx !== -1) {
    return `/cdn/${filePath.slice(idx + 'video-studio/'.length)}`;
  }
  return '';
}

export function VideoDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [pollMs, setPollMs] = useState(0);
  const { data: video, isLoading } = useGetVideoQuery(id, { pollingInterval: pollMs });
  const [saveBeats, { isLoading: saving }] = useUpdateVideoBeatsMutation();
  const [regenBeats, { isLoading: regenerating }] = useRegenerateBeatsMutation();
  const [approve, { isLoading: approving }] = useApproveVideoMutation();
  const [renderNow, { isLoading: queuing }] = useRenderVideoNowMutation();
  const [uploadYt, { isLoading: uploadingYt }] = useUploadYouTubeMutation();

  const [beatsText, setBeatsText] = useState('');
  const [provider, setProvider] = useState('claude');
  const [msg, setMsg] = useState('');

  useEffect(() => {
    setPollMs(video?.status === 'rendering' ? 3000 : 0);
    if (video?.beats_json) {
      setBeatsText(JSON.stringify(video.beats_json, null, 2));
    }
    if (video?.beat_provider && video.beat_provider !== 'manual') {
      setProvider(video.beat_provider);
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

  async function handleRegenerate() {
    setMsg('');
    try {
      await regenBeats({ id, provider }).unwrap();
      setMsg(`Beats regenerated via ${provider}.`);
    } catch (e) {
      setMsg(e?.data?.error?.message || 'Beat regeneration failed.');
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

  async function handleUploadYouTube() {
    setMsg('');
    try {
      await uploadYt(id).unwrap();
      setMsg('Uploaded to YouTube (private/unlisted) with thumbnail & chapters!');
    } catch (e) {
      setMsg(e?.data?.error?.message || 'YouTube upload failed.');
    }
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
        <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
          <select className="input" style={{ width: 120 }} value={provider} onChange={(e) => setProvider(e.target.value)}>
            <option value="claude">Claude</option>
            <option value="gemini">Gemini</option>
            <option value="openai">OpenAI</option>
          </select>
          <button type="button" className="btn" onClick={handleRegenerate} disabled={regenerating}>
            {regenerating ? 'Generating...' : 'Regenerate Beats'}
          </button>
          <button type="button" className="btn" onClick={handleSaveBeats} disabled={saving}>
            {saving ? 'Validating...' : 'Save & Validate Beats'}
          </button>
          <button type="button" className="btn btn-success" onClick={handleApprove} disabled={approving || !video.beats_json}>
            Approve for Night Render
          </button>
          <button type="button" className="btn btn-warn" onClick={handleRenderNow} disabled={queuing || !video.beats_json}>
            Render Now (Override)
          </button>
          {video.video_path && (
            <button type="button" className="btn btn-primary" onClick={handleUploadYouTube} disabled={uploadingYt}>
              {uploadingYt ? 'Uploading...' : 'Upload to YouTube'}
            </button>
          )}
        </div>
      </div>

      {msg && <div className="card" style={{ background: '#eff6ff', borderColor: '#bfdbfe', padding: 12, fontSize: 13 }}>{msg}</div>}
      {video.error_message && <div className="card" style={{ background: '#fef2f2', borderColor: '#fecaca', padding: 12, fontSize: 13, color: '#991b1b' }}>{video.error_message}</div>}

      {video.status === 'rendering' && (
        <div className="card" style={{ borderColor: '#c4b5fd', background: '#f5f3ff' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13, fontWeight: 700, marginBottom: 8 }}>
            <span>Rendering in progress: {video.current_stage || 'starting worker...'}</span>
            <span>{video.progress_pct ?? 0}%</span>
          </div>
          <div style={{ height: 10, background: '#ddd6fe', borderRadius: 999, overflow: 'hidden' }}>
            <div style={{ width: `${video.progress_pct ?? 5}%`, height: '100%', background: '#7c3aed', transition: 'width .4s ease' }} />
          </div>
        </div>
      )}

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
                {toCdnUrl(video.video_path) && (
                  <video
                    src={toCdnUrl(video.video_path)}
                    poster={toCdnUrl(video.thumbnail_path)}
                    controls
                    style={{ width: '100%', borderRadius: 8, marginBottom: 12, background: '#000' }}
                  />
                )}
                <div><strong>Title:</strong> {video.yt_title}</div>
                <div><strong>Duration:</strong> {video.duration_sec}s · <strong>Size:</strong> {video.file_size_bytes ? `${(video.file_size_bytes / 1048576).toFixed(1)} MB` : '—'}</div>
                <div><strong>Video File:</strong> <code>{video.video_path}</code></div>
                <div><strong>Thumbnail:</strong> {toCdnUrl(video.thumbnail_path) ? <a href={toCdnUrl(video.thumbnail_path)} target="_blank" rel="noreferrer">View Thumbnail</a> : (video.thumbnail_path || '—')}</div>
                {video.qa_report_path && (
                  <div><strong>QA Report:</strong> <code>{video.qa_report_path}</code></div>
                )}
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
