import { useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { SearchSelect } from '../../shared/SearchSelect.jsx';
import {
  useBulkVideosMutation,
  useCleanupOrphansMutation,
  useCreateVideoMutation,
  useDeleteVideoMutation,
  useGetChannelsQuery,
  useGetPipelinesQuery,
  useGetVideosQuery,
  useStopRunningQueueMutation,
} from '../../store/baseApi.js';

const PROVIDERS = [
  { value: 'claude', label: 'Claude API', sub: 'claude-sonnet-4' },
  { value: 'agy', label: 'Antigravity CLI (agy)', sub: 'Uses local agy session' },
  { value: 'gemini', label: 'Gemini API', sub: 'gemini-2.5-flash JSON mode' },
  { value: 'openai', label: 'OpenAI API', sub: 'gpt-4o JSON mode' },
  { value: 'manual', label: 'Manual Paste JSON', sub: 'Paste or upload your own beats.json' },
];

const STATUSES = [
  'draft',
  'beats_generating',
  'awaiting_approval',
  'approved_for_night',
  'rendering',
  'rendered_ready',
  'uploading_youtube',
  'uploaded_private',
  'published',
  'failed',
];

export function VideosPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const { data: videos = [] } = useGetVideosQuery({ limit: 200 });
  const { data: pipelines = [] } = useGetPipelinesQuery();
  const { data: channels = [] } = useGetChannelsQuery();
  const [createVideo, { isLoading }] = useCreateVideoMutation();
  const [deleteVideo] = useDeleteVideoMutation();
  const [cleanupOrphans, { isLoading: cleaning }] = useCleanupOrphansMutation();
  const [stopRunningQueue, { isLoading: stoppingQueue }] = useStopRunningQueueMutation();
  const [bulkVideos, { isLoading: applyingBulk }] = useBulkVideosMutation();

  // Filter Panel state
  const [searchText, setSearchText] = useState('');
  const [statusFilter, setStatusFilter] = useState(searchParams.get('status') || '');
  const [pipelineFilter, setPipelineFilter] = useState('');
  const [providerFilter, setProviderFilter] = useState('');

  // Multi-select + Multiple Edit Panel state
  const [selectedIds, setSelectedIds] = useState([]);
  const [bulkPipeline, setBulkPipeline] = useState('');
  const [bulkProvider, setBulkProvider] = useState('');
  const [bulkDuration, setBulkDuration] = useState('');
  const [bulkTimeIst, setBulkTimeIst] = useState('');
  const [bulkMsg, setBulkMsg] = useState('');

  // New Video state
  const [showNew, setShowNew] = useState(false);
  const [cleanMsg, setCleanMsg] = useState('');
  const [topic, setTopic] = useState('');
  const [pipeline, setPipeline] = useState('canvas_evolution');
  const [provider, setProvider] = useState('claude');
  const [channelId, setChannelId] = useState('');
  const [durationMin, setDurationMin] = useState(10);
  const [manualJson, setManualJson] = useState('');
  const [err, setErr] = useState('');

  const filteredVideos = useMemo(() => {
    const q = searchText.trim().toLowerCase();
    return videos.filter((v) => {
      if (q && !v.topic.toLowerCase().includes(q)) return false;
      if (statusFilter && v.status !== statusFilter) return false;
      if (pipelineFilter && v.pipeline !== pipelineFilter) return false;
      if (providerFilter && v.beat_provider !== providerFilter) return false;
      return true;
    });
  }, [videos, searchText, statusFilter, pipelineFilter, providerFilter]);

  const allVisibleSelected =
    filteredVideos.length > 0 && filteredVideos.every((v) => selectedIds.includes(v.id));

  function toggleSelectAll() {
    if (allVisibleSelected) {
      setSelectedIds([]);
    } else {
      setSelectedIds(filteredVideos.map((v) => v.id));
    }
  }

  function toggleOne(id) {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    );
  }

  async function onApplyBulkUpdate(e) {
    e.preventDefault();
    setBulkMsg('');
    const patch = {};
    if (bulkPipeline) patch.pipeline = bulkPipeline;
    if (bulkProvider) patch.beat_provider = bulkProvider;
    if (bulkDuration) patch.target_duration_min = Number(bulkDuration);
    if (bulkTimeIst) patch.publish_time_ist = bulkTimeIst;

    if (Object.keys(patch).length === 0) {
      setBulkMsg('Choose at least one field to update.');
      return;
    }
    const res = await bulkVideos({ ids: selectedIds, action: 'update', patch }).unwrap();
    setBulkMsg(`Updated ${res?.data?.count ?? selectedIds.length} video(s).`);
    setBulkPipeline('');
    setBulkProvider('');
    setBulkDuration('');
    setBulkTimeIst('');
  }

  async function onBulkAction(action) {
    setBulkMsg('');
    const res = await bulkVideos({ ids: selectedIds, action }).unwrap();
    if (action === 'generate_beats') {
      setBulkMsg(`Started generating beats in background for ${selectedIds.length} video(s). Refresh in a moment to review.`);
    } else if (action === 'approve') {
      setBulkMsg(`Approved ${res?.data?.count ?? 0} video(s) for the Night Render Window (videos without beats were skipped).`);
    } else if (action === 'render_now') {
      setBulkMsg(`Queued ${res?.data?.count ?? 0} video(s) onto py-render worker (videos without beats were skipped).`);
    }
  }

  async function onBulkDelete() {
    if (!window.confirm(`Delete ${selectedIds.length} selected video(s) and all their rendered disk assets?`)) return;
    setBulkMsg('');
    const res = await bulkVideos({ ids: selectedIds, action: 'delete' }).unwrap();
    setBulkMsg(`Deleted ${selectedIds.length} video(s) (freed ${res?.data?.freed_mb ?? 0} MB).`);
    setSelectedIds([]);
  }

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

  async function onDeleteRow(e, v) {
    e.stopPropagation();
    if (!window.confirm(`Delete "${v.topic}" and all its rendered disk assets?`)) return;
    await deleteVideo(v.id).unwrap();
    setSelectedIds((prev) => prev.filter((x) => x !== v.id));
  }

  async function onCleanupOrphans() {
    setCleanMsg('');
    const res = await cleanupOrphans().unwrap();
    const removed = res?.data?.removed || [];
    const freed = res?.data?.freed_mb ?? 0;
    setCleanMsg(
      removed.length
        ? `Removed ${removed.length} orphan asset folder(s), freed ${freed} MB.`
        : 'No orphan asset folders found.',
    );
  }

  async function onStopQueue() {
    if (!window.confirm('Stop all queued/running renders and background beat generation?')) return;
    setBulkMsg('');
    const res = await stopRunningQueue().unwrap();
    const d = res?.data || {};
    setBulkMsg(
      `Stopped queue: drained ${d.drained_waiting ?? 0} waiting job(s), reset ${d.stopped_rendering_videos ?? 0} rendering + ${d.stopped_beats_videos ?? 0} beat-generating video(s).`,
    );
  }

  const runningCount = videos.filter((v) => v.status === 'rendering' || v.status === 'beats_generating').length;

  return (
    <div>
      <div className="card-header">
        <h1 className="h1">Videos ({filteredVideos.length}{filteredVideos.length !== videos.length ? ` of ${videos.length}` : ''})</h1>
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
          <button type="button" className="btn" onClick={onCleanupOrphans} disabled={cleaning}>
            {cleaning ? 'Cleaning...' : 'Clean Orphan Assets'}
          </button>
          <button type="button" className="btn btn-primary" onClick={() => setShowNew((v) => !v)}>
            {showNew ? 'Close' : '+ New Video'}
          </button>
        </div>
      </div>

      {/* Filter Panel */}
      <div className="card" style={{ padding: 14, marginBottom: 14 }}>
        <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 1fr 1fr auto', gap: 10, alignItems: 'end' }}>
          <div className="field">
            <label>Search Topic</label>
            <input
              className="input"
              placeholder="Filter by topic..."
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
            />
          </div>
          <div className="field">
            <label>Status</label>
            <select className="input" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="">All Statuses</option>
              {STATUSES.map((s) => (
                <option key={s} value={s}>{s.replace(/_/g, ' ')}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>Pipeline</label>
            <select className="input" value={pipelineFilter} onChange={(e) => setPipelineFilter(e.target.value)}>
              <option value="">All Pipelines</option>
              {pipelines.map((p) => (
                <option key={p.id} value={p.id}>{p.id}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>Beat LLM</label>
            <select className="input" value={providerFilter} onChange={(e) => setProviderFilter(e.target.value)}>
              <option value="">All Providers</option>
              <option value="claude">claude</option>
              <option value="agy">agy</option>
              <option value="gemini">gemini</option>
              <option value="openai">openai</option>
              <option value="manual">manual</option>
            </select>
          </div>
          <button
            type="button"
            className="btn"
            onClick={() => {
              setSearchText('');
              setStatusFilter('');
              setPipelineFilter('');
              setProviderFilter('');
            }}
          >
            Reset
          </button>
        </div>
      </div>

      {/* Multiple Edit Panel (shown when >= 1 rows checked) */}
      {selectedIds.length > 0 && (
        <form className="card" style={{ borderColor: '#93c5fd', background: '#eff6ff', padding: 14, marginBottom: 14 }} onSubmit={onApplyBulkUpdate}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
            <strong style={{ fontSize: 13 }}>{selectedIds.length} video(s) selected — Bulk Edit</strong>
            <button type="button" className="btn" style={{ padding: '4px 10px', fontSize: 12 }} onClick={() => setSelectedIds([])}>
              Clear Selection
            </button>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0, 1fr)) auto auto', gap: 10, alignItems: 'end' }}>
            <div className="field">
              <label>Set Pipeline</label>
              <select className="input" value={bulkPipeline} onChange={(e) => setBulkPipeline(e.target.value)}>
                <option value="">Keep Existing</option>
                {pipelines.map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
              </select>
            </div>
            <div className="field">
              <label>Set Beat LLM</label>
              <select className="input" value={bulkProvider} onChange={(e) => setBulkProvider(e.target.value)}>
                <option value="">Keep Existing</option>
                <option value="claude">Claude</option>
                <option value="agy">Antigravity CLI (agy)</option>
                <option value="gemini">Gemini</option>
                <option value="openai">OpenAI</option>
                <option value="manual">Manual JSON</option>
              </select>
            </div>
            <div className="field">
              <label>Set Duration (min)</label>
              <input className="input" type="number" min={1} max={60} placeholder="Keep" value={bulkDuration} onChange={(e) => setBulkDuration(e.target.value)} />
            </div>
            <div className="field">
              <label>Set Time (IST)</label>
              <input className="input" type="time" value={bulkTimeIst} onChange={(e) => setBulkTimeIst(e.target.value)} />
            </div>
            <button type="submit" className="btn btn-primary" disabled={applyingBulk}>
              {applyingBulk ? 'Updating...' : 'Apply Changes'}
            </button>
            <button type="button" className="btn" style={{ color: '#b91c1c', borderColor: '#fecaca' }} onClick={onBulkDelete} disabled={applyingBulk}>
              Delete Selected
            </button>
          </div>
          <div style={{ display: 'flex', gap: 10, marginTop: 12, paddingTop: 10, borderTop: '1px solid #bfdbfe', flexWrap: 'wrap' }}>
            <button type="button" className="btn" onClick={() => onBulkAction('generate_beats')} disabled={applyingBulk}>
              1. Generate Beats (Selected)
            </button>
            <button type="button" className="btn btn-success" onClick={() => onBulkAction('approve')} disabled={applyingBulk}>
              2. Approve for Night Render
            </button>
            <button type="button" className="btn btn-warn" onClick={() => onBulkAction('render_now')} disabled={applyingBulk}>
              3. Render Now (Queue All)
            </button>
          </div>
        </form>
      )}

      {(cleanMsg || bulkMsg) && (
        <div className="card" style={{ background: '#eff6ff', borderColor: '#bfdbfe', padding: 12, fontSize: 13 }}>
          {bulkMsg || cleanMsg}
        </div>
      )}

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
              <th style={{ width: 38 }}>
                <input type="checkbox" checked={allVisibleSelected} onChange={toggleSelectAll} />
              </th>
              <th style={{ width: 54 }}>S.No</th>
              <th>Publish (IST)</th>
              <th>Topic</th>
              <th>Channel</th>
              <th>Pipeline</th>
              <th>Beat LLM</th>
              <th>Status</th>
              <th>Duration</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {filteredVideos.map((v, idx) => (
              <tr key={v.id} onClick={() => navigate(`/videos/${v.id}`)}>
                <td onClick={(e) => e.stopPropagation()}>
                  <input type="checkbox" checked={selectedIds.includes(v.id)} onChange={() => toggleOne(v.id)} />
                </td>
                <td style={{ fontWeight: 700, color: '#64748b' }}>{idx + 1}</td>
                <td>{v.scheduled_post_at ? new Date(v.scheduled_post_at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', hour12: true }) : '—'}</td>
                <td>{v.topic}</td>
                <td>{v.channel_name}</td>
                <td>{v.pipeline}</td>
                <td>{v.beat_provider}</td>
                <td><span className={`badge ${v.status}`}>{v.status.replace(/_/g, ' ')}</span></td>
                <td>{v.duration_sec ? `${Math.round(v.duration_sec / 60)}m` : `~${v.target_duration_min}m`}</td>
                <td onClick={(e) => e.stopPropagation()}>
                  <button
                    type="button"
                    className="btn"
                    style={{ padding: '4px 10px', fontSize: 12, color: '#b91c1c', borderColor: '#fecaca' }}
                    onClick={(e) => onDeleteRow(e, v)}
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
            {filteredVideos.length === 0 && (
              <tr><td colSpan={10} style={{ textAlign: 'center', color: '#64748b' }}>No videos match your filters.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
