import { useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { SearchSelect } from '../../shared/SearchSelect.jsx';
import {
  useCreateVideoMutation,
  useGetChannelsQuery,
  useGetPipelinesQuery,
  useGetVideosQuery,
} from '../../store/baseApi.js';

const PROVIDERS = [
  { value: 'gemini', label: 'Gemini API', sub: 'gemini-2.5-flash JSON mode' },
  { value: 'openai', label: 'OpenAI API', sub: 'gpt-4o JSON mode' },
  { value: 'claude', label: 'Claude API', sub: 'claude-3.7-sonnet' },
  { value: 'manual', label: 'Manual Paste JSON', sub: 'Paste or upload your own beats.json' },
];

export function VideosPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const statusFilter = searchParams.get('status') || '';

  const { data: videos = [] } = useGetVideosQuery(statusFilter ? { status: statusFilter } : {});
  const { data: pipelines = [] } = useGetPipelinesQuery();
  const { data: channels = [] } = useGetChannelsQuery();
  const [createVideo, { isLoading }] = useCreateVideoMutation();

  const [showNew, setShowNew] = useState(false);
  const [topic, setTopic] = useState('');
  const [pipeline, setPipeline] = useState('canvas_evolution');
  const [provider, setProvider] = useState('gemini');
  const [channelId, setChannelId] = useState('');
  const [durationMin, setDurationMin] = useState(10);
  const [manualJson, setManualJson] = useState('');
  const [err, setErr] = useState('');

  const pipelineOpts = pipelines.map((p) => ({
    value: p.id,
    label: p.name,
    sub: p.supports_1gb_vm ? '1 GB VM Ready' : 'Needs 4 GB+ RAM (Chromium)',
  }));

  const channelOpts = channels.map((c) => ({ value: c.id, label: c.name, sub: c.youtube_privacy }));
  const effectiveChannelId = channelId || channels[0]?.id || '';

  async function onCreate(e) {
    e.preventDefault();
    setErr('');
    if (!effectiveChannelId) {
      setErr('Create a channel first under Channels.');
      return;
    }
    let parsedBeats;
    if (provider === 'manual') {
      try {
        parsedBeats = JSON.parse(manualJson);
      } catch {
        setErr('Invalid JSON in Manual beats.json');
        return;
      }
    }
    try {
      const res = await createVideo({
        channel_id: effectiveChannelId,
        topic,
        pipeline,
        beat_provider: provider,
        target_duration_min: Number(durationMin),
        ...(parsedBeats ? { beats_json: parsedBeats } : {}),
      }).unwrap();
      setShowNew(false);
      setTopic('');
      setManualJson('');
      navigate(`/videos/${res.data.id}`);
    } catch (e2) {
      setErr(e2?.data?.error?.message || 'Failed to create video');
    }
  }

  return (
    <div>
      <div className="card-header">
        <h1 className="h1">Videos {statusFilter ? `· ${statusFilter.replace(/_/g, ' ')}` : ''}</h1>
        <button type="button" className="btn btn-primary" onClick={() => setShowNew((v) => !v)}>
          {showNew ? 'Close' : '+ New Video'}
        </button>
      </div>

      {showNew && (
        <form className="card" onSubmit={onCreate}>
          <h2 className="h2" style={{ marginBottom: 14 }}>Create Video & Generate Beat Gate</h2>
          {err && <div style={{ color: '#b91c1c', fontSize: 13, marginBottom: 12 }}>{err}</div>}
          <div className="form-grid">
            <div className="field">
              <label>Topic</label>
              <input className="input" placeholder="e.g. How BGP Routing Actually Works" value={topic} onChange={(e) => setTopic(e.target.value)} required />
            </div>
            <SearchSelect label="Channel" options={channelOpts} value={effectiveChannelId} onChange={setChannelId} placeholder="Select channel..." />
            <SearchSelect label="Pipeline" options={pipelineOpts} value={pipeline} onChange={setPipeline} />
            <SearchSelect label="Beat Generator" options={PROVIDERS} value={provider} onChange={setProvider} />
            <div className="field">
              <label>Target Duration (Minutes)</label>
              <input className="input" type="number" min={1} max={60} value={durationMin} onChange={(e) => setDurationMin(e.target.value)} />
            </div>
          </div>
          {provider === 'manual' && (
            <div className="field" style={{ marginTop: 14 }}>
              <label>Paste beats.json</label>
              <textarea className="textarea" value={manualJson} onChange={(e) => setManualJson(e.target.value)} placeholder='{"title": "...", "beats": [...]}' required />
            </div>
          )}
          <div style={{ marginTop: 16 }}>
            <button type="submit" className="btn btn-primary" disabled={isLoading}>
              {isLoading ? 'Generating Beats...' : 'Create & Open Beat Gate'}
            </button>
          </div>
        </form>
      )}

      <div className="card" style={{ padding: 0, overflow: 'hidden' }}>
        <table className="ckr-table">
          <thead>
            <tr>
              <th>Topic</th>
              <th>Channel</th>
              <th>Pipeline</th>
              <th>Beat LLM</th>
              <th>Status</th>
              <th>Duration</th>
            </tr>
          </thead>
          <tbody>
            {videos.map((v) => (
              <tr key={v.id} onClick={() => navigate(`/videos/${v.id}`)}>
                <td>{v.topic}</td>
                <td>{v.channel_name}</td>
                <td>{v.pipeline}</td>
                <td>{v.beat_provider}</td>
                <td><span className={`badge ${v.status}`}>{v.status.replace(/_/g, ' ')}</span></td>
                <td>{v.duration_sec ? `${Math.round(v.duration_sec / 60)}m` : `~${v.target_duration_min}m`}</td>
              </tr>
            ))}
            {videos.length === 0 && (
              <tr><td colSpan={6} style={{ textAlign: 'center', color: '#64748b' }}>No videos found.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
