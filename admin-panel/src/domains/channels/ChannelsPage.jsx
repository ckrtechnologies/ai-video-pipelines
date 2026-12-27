import { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { SearchSelect } from '../../shared/SearchSelect.jsx';
import {
  useCreateChannelMutation,
  useGetChannelsQuery,
  useGetPipelinesQuery,
  useGetYouTubeConnectUrlMutation,
} from '../../store/baseApi.js';

export function ChannelsPage() {
  const [searchParams] = useSearchParams();
  const { data: channels = [] } = useGetChannelsQuery();
  const { data: pipelines = [] } = useGetPipelinesQuery();
  const [createChannel, { isLoading }] = useCreateChannelMutation();
  const [getYtUrl] = useGetYouTubeConnectUrlMutation();

  const [name, setName] = useState('');
  const [youtubeId, setYoutubeId] = useState('');
  const [pipeline, setPipeline] = useState('canvas_evolution');
  const [err, setErr] = useState('');

  async function onConnectYouTube(channelId) {
    setErr('');
    try {
      const res = await getYtUrl(channelId).unwrap();
      if (res?.data?.url) {
        window.location.href = res.data.url;
      }
    } catch (e) {
      setErr(e?.data?.error?.message || 'Configure YOUTUBE_CLIENT_ID & YOUTUBE_CLIENT_SECRET in backend/.env first.');
    }
  }

  async function onCreate(e) {
    e.preventDefault();
    await createChannel({ name, youtube_channel_id: youtubeId || undefined, default_pipeline: pipeline }).unwrap();
    setName('');
    setYoutubeId('');
  }

  return (
    <div>
      <div className="card-header"><h1 className="h1">Channels</h1></div>
      {searchParams.get('youtube') === 'connected' && (
        <div className="card" style={{ background: '#ecfdf5', borderColor: '#a7f3d0', color: '#065f46', padding: 12, fontSize: 13 }}>
          YouTube OAuth connected successfully! Automated uploads are now enabled.
        </div>
      )}
      {err && <div className="card" style={{ background: '#fef2f2', borderColor: '#fecaca', color: '#991b1b', padding: 12, fontSize: 13 }}>{err}</div>}
      <form className="card" onSubmit={onCreate}>
        <h2 className="h2" style={{ marginBottom: 14 }}>Connect YouTube Channel</h2>
        <div className="form-grid">
          <div className="field">
            <label>Channel Name</label>
            <input className="input" placeholder="e.g. Tech Systems Explained" value={name} onChange={(e) => setName(e.target.value)} required />
          </div>
          <div className="field">
            <label>YouTube Channel ID</label>
            <input className="input" placeholder="UC..." value={youtubeId} onChange={(e) => setYoutubeId(e.target.value)} />
          </div>
          <SearchSelect
            label="Default Pipeline"
            options={pipelines.map((p) => ({ value: p.id, label: p.name }))}
            value={pipeline}
            onChange={setPipeline}
          />
        </div>
        <button type="submit" className="btn btn-primary" style={{ marginTop: 14 }} disabled={isLoading}>
          {isLoading ? 'Saving...' : 'Add Channel'}
        </button>
      </form>

      <div className="card" style={{ padding: 0, overflow: 'hidden' }}>
        <table className="ckr-table">
          <thead>
            <tr>
              <th>Name</th>
              <th>Default Pipeline</th>
              <th>Beat LLM</th>
              <th>Night Window (IST)</th>
              <th>Daily Post (IST)</th>
              <th>YouTube Privacy</th>
              <th>OAuth</th>
            </tr>
          </thead>
          <tbody>
            {channels.map((c) => (
              <tr key={c.id}>
                <td>{c.name}</td>
                <td>{c.default_pipeline}</td>
                <td>{c.default_beat_provider}</td>
                <td>{c.render_window_start_ist} – {c.render_window_end_ist}</td>
                <td>{c.daily_post_time_ist}</td>
                <td>{c.youtube_privacy}</td>
                <td>
                  {c.youtube_connected ? (
                    <span className="badge rendered_ready">Connected</span>
                  ) : (
                    <button type="button" className="btn" onClick={() => onConnectYouTube(c.id)}>
                      Connect YouTube
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
