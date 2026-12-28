import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  useApproveVideoMutation,
  useDeleteVideoMutation,
  useGetPipelinesQuery,
  useGetVideoQuery,
  useRegenerateBeatsMutation,
  useRenderVideoNowMutation,
  useUpdateVideoBeatsMutation,
  useUpdateVideoMutation,
  useUpdateVideoScheduleMutation,
  useUploadYouTubeMutation,
} from '../../store/baseApi.js';

function toIstDateKey(isoStr) {
  if (!isoStr) return '';
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Kolkata',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date(isoStr));
}

function toIstTimeKey(isoStr) {
  if (!isoStr) return '18:00';
  return new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Kolkata',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(new Date(isoStr));
}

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
  const { data: pipelines = [] } = useGetPipelinesQuery();
  const [updateVideo, { isLoading: updating }] = useUpdateVideoMutation();
  const [updateSchedule] = useUpdateVideoScheduleMutation();
  const [deleteVideo, { isLoading: deleting }] = useDeleteVideoMutation();
  const [saveBeats, { isLoading: saving }] = useUpdateVideoBeatsMutation();
  const [regenBeats, { isLoading: regenerating }] = useRegenerateBeatsMutation();
  const [approve, { isLoading: approving }] = useApproveVideoMutation();
  const [renderNow, { isLoading: queuing }] = useRenderVideoNowMutation();
  const [uploadYt, { isLoading: uploadingYt }] = useUploadYouTubeMutation();

  const [beatsText, setBeatsText] = useState('');
  const [provider, setProvider] = useState('claude');
  const [editing, setEditing] = useState(false);
  const [editTopic, setEditTopic] = useState('');
  const [editPipeline, setEditPipeline] = useState('faceless');
  const [editDur, setEditDur] = useState(10);
  const [editDate, setEditDate] = useState('');
  const [editTime, setEditTime] = useState('18:00');
  const [msg, setMsg] = useState('');
  const [beatGenSec, setBeatGenSec] = useState(0);

  useEffect(() => {
    setPollMs(video?.status === 'rendering' || video?.status === 'beats_generating' ? 3000 : 0);
    if (video?.beats_json) {
      setBeatsText(JSON.stringify(video.beats_json, null, 2));
    }
    if (video?.beat_provider && video.beat_provider !== 'manual') {
      setProvider(video.beat_provider);
    }
    if (video) {
      setEditTopic(video.topic || '');
      setEditPipeline(video.pipeline || 'faceless');
      setEditDur(video.target_duration_min || 10);
      setEditDate(toIstDateKey(video.scheduled_post_at));
      setEditTime(toIstTimeKey(video.scheduled_post_at));
    }
  }, [video]);

  useEffect(() => {
    if (!regenerating && video?.status !== 'beats_generating') {
      setBeatGenSec(0);
      return;
    }
    const timer = setInterval(() => setBeatGenSec((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, [regenerating, video?.status]);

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

  async function handleSaveDetails(e) {
    e.preventDefault();
    setMsg('');
    await updateVideo({ id, topic: editTopic, pipeline: editPipeline, beat_provider: provider, target_duration_min: Number(editDur) }).unwrap();
    const schedIso = editDate ? new Date(`${editDate}T${(editTime || '18:00').slice(0, 5)}:00+05:30`).toISOString() : null;
    await updateSchedule({ id, scheduled_post_at: schedIso }).unwrap();
    setEditing(false);
    setMsg('Video details & IST schedule updated.');
  }

  async function handleDelete() {
    if (!window.confirm(`Delete "${video.topic}" and all its rendered disk assets?`)) return;
    await deleteVideo(id).unwrap();
    navigate('/videos');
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
            Publish (IST): <strong>{video.scheduled_post_at ? `${toIstDateKey(video.scheduled_post_at)} ${toIstTimeKey(video.scheduled_post_at)} IST` : 'Unscheduled'}</strong> ·{' '}
            <span className={`badge ${video.status}`}>{video.status.replace(/_/g, ' ')}</span>
          </div>
        </div>
        <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
          <select className="input" style={{ width: 120 }} value={provider} onChange={(e) => setProvider(e.target.value)}>
            <option value="claude">Claude</option>
            <option value="agy">Antigravity (agy)</option>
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
          <button type="button" className="btn" onClick={() => setEditing((v) => !v)}>
            {editing ? 'Cancel Edit' : 'Edit Details'}
          </button>
          <button type="button" className="btn" style={{ color: '#b91c1c', borderColor: '#fecaca' }} onClick={handleDelete} disabled={deleting}>
            {deleting ? 'Deleting...' : 'Delete'}
          </button>
        </div>
      </div>

      {editing && (
        <form className="card" onSubmit={handleSaveDetails}>
          <h2 className="h2" style={{ marginBottom: 12 }}>Edit Video Details</h2>
          <div className="form-grid">
            <div className="field">
              <label>Topic</label>
              <input className="input" value={editTopic} onChange={(e) => setEditTopic(e.target.value)} required />
            </div>
            <div className="field">
              <label>Pipeline</label>
              <select className="input" value={editPipeline} onChange={(e) => setEditPipeline(e.target.value)}>
                {pipelines.map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
              </select>
            </div>
            <div className="field">
              <label>Target Duration (Minutes)</label>
              <input className="input" type="number" min={1} max={60} value={editDur} onChange={(e) => setEditDur(e.target.value)} />
            </div>
            <div className="field">
              <label>Publish Date (IST)</label>
              <input className="input" type="date" value={editDate} onChange={(e) => setEditDate(e.target.value)} />
            </div>
            <div className="field">
              <label>Publish Time (IST)</label>
              <input className="input" type="time" value={editTime} disabled={!editDate} onChange={(e) => setEditTime(e.target.value)} />
            </div>
          </div>
          <button type="submit" className="btn btn-primary" style={{ marginTop: 12 }} disabled={updating}>
            {updating ? 'Saving...' : 'Save Details'}
          </button>
        </form>
      )}

      {msg && <div className="card" style={{ background: '#eff6ff', borderColor: '#bfdbfe', padding: 12, fontSize: 13 }}>{msg}</div>}
      {video.error_message && <div className="card" style={{ background: '#fef2f2', borderColor: '#fecaca', padding: 12, fontSize: 13, color: '#991b1b' }}>{video.error_message}</div>}

      {(regenerating || video.status === 'beats_generating') && (
        <div className="card" style={{ borderColor: '#93c5fd', background: '#eff6ff' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13, fontWeight: 700, marginBottom: 8, color: '#1e40af' }}>
            <span>Generating beats via {provider}... ({beatGenSec}s elapsed, typically 30–90s)</span>
            <span>{Math.min(92, Math.max(8, beatGenSec * 2))}%</span>
          </div>
          <div style={{ height: 10, background: '#dbeafe', borderRadius: 999, overflow: 'hidden' }}>
            <div style={{ width: `${Math.min(92, Math.max(8, beatGenSec * 2))}%`, height: '100%', background: '#2563eb', transition: 'width .8s ease' }} />
          </div>
        </div>
      )}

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
            <h2 className="h2" style={{ marginBottom: 12 }}>Final Video & YouTube Asset Pack</h2>
            {video.video_path ? (
              <div style={{ fontSize: 13, lineHeight: 1.65 }}>
                {toCdnUrl(video.video_path) && (
                  <video
                    src={toCdnUrl(video.video_path)}
                    poster={toCdnUrl(video.thumbnail_path)}
                    controls
                    style={{ width: '100%', aspectRatio: '16 / 9', borderRadius: 10, marginBottom: 14, background: '#0f172a', objectFit: 'cover' }}
                  />
                )}

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 10, marginBottom: 14, background: '#f8fafc', padding: 12, borderRadius: 8, border: '1px solid #e2e8f0' }}>
                  <div><div style={{ fontSize: 11, color: '#64748b', fontWeight: 700 }}>DURATION</div><div style={{ fontWeight: 700 }}>{video.duration_sec ? `${Math.floor(video.duration_sec / 60)}m ${Math.round(video.duration_sec % 60)}s` : '—'}</div></div>
                  <div><div style={{ fontSize: 11, color: '#64748b', fontWeight: 700 }}>FILE SIZE</div><div style={{ fontWeight: 700 }}>{video.file_size_bytes ? `${(video.file_size_bytes / 1048576).toFixed(1)} MB` : '—'}</div></div>
                  <div><div style={{ fontSize: 11, color: '#64748b', fontWeight: 700 }}>THUMBNAIL</div><div>{toCdnUrl(video.thumbnail_path) ? <a href={toCdnUrl(video.thumbnail_path)} target="_blank" rel="noreferrer" style={{ fontWeight: 700, color: '#2563eb' }}>Open PNG ↗</a> : '—'}</div></div>
                </div>

                <div style={{ marginBottom: 10 }}>
                  <div style={{ fontSize: 11, color: '#64748b', fontWeight: 700 }}>YOUTUBE TITLE</div>
                  <div style={{ fontWeight: 700, fontSize: 15 }}>{video.yt_title || video.topic}</div>
                </div>

                {video.yt_description && (
                  <div style={{ marginBottom: 12 }}>
                    <div style={{ fontSize: 11, color: '#64748b', fontWeight: 700, marginBottom: 4 }}>YOUTUBE DESCRIPTION & CHAPTERS</div>
                    <pre style={{ margin: 0, whiteSpace: 'pre-wrap', fontFamily: 'inherit', fontSize: 12, background: '#f8fafc', padding: 10, borderRadius: 8, border: '1px solid #e2e8f0', maxHeight: 160, overflow: 'auto' }}>
                      {video.yt_description}
                    </pre>
                  </div>
                )}

                {Array.isArray(video.yt_tags) && video.yt_tags.length > 0 && (
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 12 }}>
                    {video.yt_tags.map((t) => (
                      <span key={t} className="badge" style={{ textTransform: 'none' }}>#{t}</span>
                    ))}
                  </div>
                )}

                <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', alignItems: 'center' }}>
                  {video.youtube_url && (
                    <a className="btn btn-success" style={{ textDecoration: 'none' }} href={video.youtube_url} target="_blank" rel="noreferrer">
                      Open in YouTube Studio ↗
                    </a>
                  )}
                  {toCdnUrl(video.qa_report_path) && (
                    <a className="btn" style={{ textDecoration: 'none' }} href={toCdnUrl(video.qa_report_path)} target="_blank" rel="noreferrer">
                      View QA Report
                    </a>
                  )}
                </div>
              </div>
            ) : (
              <div style={{ fontSize: 13, color: '#64748b' }}>
                Assets will be generated and packaged here after night render completes.
              </div>
            )}
          </div>

          {Array.isArray(video.shorts_paths) && video.shorts_paths.length > 0 && (
            <div className="card">
              <h2 className="h2" style={{ marginBottom: 12 }}>Top {video.shorts_paths.length} YouTube Shorts (9:16)</h2>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 12 }}>
                {video.shorts_paths.map((sh, i) => {
                  const sPath = typeof sh === 'string' ? sh : sh.path;
                  const sUrl = toCdnUrl(sPath);
                  const sTitle = typeof sh === 'object' ? (sh.title || `Short #${i + 1}`) : `Short #${i + 1}`;
                  const sDur = typeof sh === 'object' && sh.duration_sec ? `${sh.duration_sec}s` : '';
                  const ytShortUrl = typeof sh === 'object' ? sh.youtube_url : null;
                  return (
                    <div key={sPath || i} style={{ border: '1px solid #e2e8f0', borderRadius: 10, padding: 8, background: '#f8fafc' }}>
                      {sUrl && (
                        <video src={sUrl} controls style={{ width: '100%', aspectRatio: '9 / 16', borderRadius: 8, background: '#000', objectFit: 'cover' }} />
                      )}
                      <div style={{ fontSize: 12, fontWeight: 700, marginTop: 6, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={sTitle}>
                        {sTitle}
                      </div>
                      <div style={{ fontSize: 11, color: '#64748b', display: 'flex', justifyContent: 'space-between', marginTop: 4 }}>
                        <span>{sDur}</span>
                        {ytShortUrl && (
                          <a href={ytShortUrl} target="_blank" rel="noreferrer" style={{ color: '#059669', fontWeight: 700 }}>
                            YouTube ↗
                          </a>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
