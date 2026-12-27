import { useState } from 'react';
import { SearchSelect } from '../../shared/SearchSelect.jsx';
import {
  useCreateChannelMutation,
  useGetChannelsQuery,
  useGetPipelinesQuery,
} from '../../store/baseApi.js';

export function ChannelsPage() {
  const { data: channels = [] } = useGetChannelsQuery();
  const { data: pipelines = [] } = useGetPipelinesQuery();
  const [createChannel, { isLoading }] = useCreateChannelMutation();

  const [name, setName] = useState('');
  const [youtubeId, setYoutubeId] = useState('');
  const [pipeline, setPipeline] = useState('canvas_evolution');

  async function onCreate(e) {
    e.preventDefault();
    await createChannel({ name, youtube_channel_id: youtubeId || undefined, default_pipeline: pipeline }).unwrap();
    setName('');
    setYoutubeId('');
  }

  return (
    <div>
      <div className="card-header"><h1 className="h1">Channels</h1></div>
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
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
