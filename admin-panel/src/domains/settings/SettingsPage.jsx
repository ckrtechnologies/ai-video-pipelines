import { useEffect, useState } from 'react';
import { SearchSelect } from '../../shared/SearchSelect.jsx';
import {
  useGetChannelsQuery,
  useGetPipelinesQuery,
  useUpdateChannelMutation,
} from '../../store/baseApi.js';

export function SettingsPage() {
  const { data: channels = [] } = useGetChannelsQuery();
  const { data: pipelines = [] } = useGetPipelinesQuery();
  const [updateChannel, { isLoading }] = useUpdateChannelMutation();

  const ch = channels[0];
  const [form, setForm] = useState({
    default_pipeline: 'canvas_evolution',
    default_beat_provider: 'gemini',
    render_window_start_ist: '01:00:00',
    render_window_end_ist: '05:30:00',
    daily_post_time_ist: '18:00:00',
    youtube_privacy: 'private',
    auto_upload_enabled: true,
  });
  const [savedMsg, setSavedMsg] = useState('');

  useEffect(() => {
    if (ch) {
      setForm({
        default_pipeline: ch.default_pipeline,
        default_beat_provider: ch.default_beat_provider,
        render_window_start_ist: ch.render_window_start_ist,
        render_window_end_ist: ch.render_window_end_ist,
        daily_post_time_ist: ch.daily_post_time_ist,
        youtube_privacy: ch.youtube_privacy,
        auto_upload_enabled: ch.auto_upload_enabled,
      });
    }
  }, [ch]);

  async function onSave(e) {
    e.preventDefault();
    if (!ch) return;
    await updateChannel({ id: ch.id, ...form }).unwrap();
    setSavedMsg('Night render window & daily upload settings saved.');
  }

  return (
    <div>
      <div className="card-header"><h1 className="h1">Settings</h1></div>
      {!ch ? (
        <div className="card">Add a channel first under Channels to configure automation schedules.</div>
      ) : (
        <form className="card" onSubmit={onSave}>
          <h2 className="h2" style={{ marginBottom: 14 }}>Night Render Window & Daily YouTube Schedule ({ch.name})</h2>
          {savedMsg && <div style={{ color: '#047857', fontSize: 13, marginBottom: 12 }}>{savedMsg}</div>}
          <div className="form-grid">
            <SearchSelect
              label="Default Pipeline"
              options={pipelines.map((p) => ({ value: p.id, label: p.name }))}
              value={form.default_pipeline}
              onChange={(v) => setForm({ ...form, default_pipeline: v })}
            />
            <SearchSelect
              label="Default Beat LLM"
              options={[
                { value: 'gemini', label: 'Gemini' },
                { value: 'openai', label: 'OpenAI' },
                { value: 'claude', label: 'Claude' },
                { value: 'agy', label: 'Antigravity CLI (agy)' },
                { value: 'manual', label: 'Manual JSON' },
              ]}
              value={form.default_beat_provider}
              onChange={(v) => setForm({ ...form, default_beat_provider: v })}
            />
            <div className="field">
              <label>Night Render Window Start (IST)</label>
              <input className="input" value={form.render_window_start_ist} onChange={(e) => setForm({ ...form, render_window_start_ist: e.target.value })} />
            </div>
            <div className="field">
              <label>Night Render Window End (IST)</label>
              <input className="input" value={form.render_window_end_ist} onChange={(e) => setForm({ ...form, render_window_end_ist: e.target.value })} />
            </div>
            <div className="field">
              <label>Daily YouTube Upload Time (IST)</label>
              <input className="input" value={form.daily_post_time_ist} onChange={(e) => setForm({ ...form, daily_post_time_ist: e.target.value })} />
            </div>
            <SearchSelect
              label="YouTube Upload Privacy"
              options={[
                { value: 'private', label: 'Private (Review First)' },
                { value: 'unlisted', label: 'Unlisted (Shareable Review)' },
                { value: 'public', label: 'Public' },
              ]}
              value={form.youtube_privacy}
              onChange={(v) => setForm({ ...form, youtube_privacy: v })}
            />
          </div>
          <button type="submit" className="btn btn-primary" style={{ marginTop: 16 }} disabled={isLoading}>
            {isLoading ? 'Saving...' : 'Save Schedule Settings'}
          </button>
        </form>
      )}
    </div>
  );
}
