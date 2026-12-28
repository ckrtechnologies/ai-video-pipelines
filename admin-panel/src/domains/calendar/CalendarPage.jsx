import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  useGetChannelsQuery,
  useGetPipelinesQuery,
  useGetVideosQuery,
  usePlanBatchMutation,
  usePlanTopicsMutation,
  useUpdateVideoScheduleMutation,
} from '../../store/baseApi.js';

const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

function toIstDateKey(isoStr) {
  if (!isoStr) return '';
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Kolkata',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date(isoStr));
}

function toIstTimeKey(isoStr, fallback = '18:00') {
  if (!isoStr) return fallback.slice(0, 5);
  return new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Kolkata',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(new Date(isoStr));
}

export function CalendarPage() {
  const navigate = useNavigate();
  const { data: videos = [] } = useGetVideosQuery({ limit: 200 });
  const { data: channels = [] } = useGetChannelsQuery();
  const { data: pipelines = [] } = useGetPipelinesQuery();
  const [updateSchedule] = useUpdateVideoScheduleMutation();
  const [planTopics, { isLoading: genTopics }] = usePlanTopicsMutation();
  const [planBatch, { isLoading: savingBatch }] = usePlanBatchMutation();

  const todayKey = toIstDateKey(new Date().toISOString());
  const [cursor, setCursor] = useState(() => {
    const now = new Date();
    return new Date(now.getFullYear(), now.getMonth(), 1);
  });

  const [showPlanner, setShowPlanner] = useState(false);
  const [niche, setNiche] = useState('Personal finance, investing & wealth systems');
  const [planPipeline, setPlanPipeline] = useState('faceless');
  const [planProvider, setPlanProvider] = useState('claude');
  const [planDuration, setPlanDuration] = useState(10);
  const [planStartDate, setPlanStartDate] = useState(() => {
    const tmr = new Date(Date.now() + 86400_000);
    return toIstDateKey(tmr.toISOString());
  });
  const [planTime, setPlanTime] = useState('18:00');
  const [topicsList, setTopicsList] = useState([]);
  const [bulkPaste, setBulkPaste] = useState('');
  const [showBulk, setShowBulk] = useState(false);
  const [planMsg, setPlanMsg] = useState('');

  const year = cursor.getFullYear();
  const month = cursor.getMonth();
  const monthLabel = cursor.toLocaleDateString('en-US', { month: 'long', year: 'numeric' });
  const firstDow = new Date(year, month, 1).getDay();
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const defaultPostTime = channels[0]?.daily_post_time_ist || '18:00:00';

  // Group videos by IST date (using scheduled_post_at, or created_at as unscheduled preview)
  const byDay = {};
  for (const v of videos) {
    const key = toIstDateKey(v.scheduled_post_at || v.created_at);
    if (!key) continue;
    byDay[key] = byDay[key] || [];
    byDay[key].push(v);
  }

  const cells = [];
  for (let i = 0; i < firstDow; i += 1) cells.push(null);
  for (let d = 1; d <= daysInMonth; d += 1) {
    const key = `${year}-${String(month + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
    cells.push({ day: d, key });
  }
  while (cells.length % 7 !== 0) cells.push(null);

  async function onDateTimePick(videoId, dateStr, timeStr) {
    if (!dateStr) {
      await updateSchedule({ id: videoId, scheduled_post_at: null }).unwrap();
      return;
    }
    const cleanTime = (timeStr || defaultPostTime).slice(0, 5);
    const isoIst = `${dateStr}T${cleanTime}:00+05:30`;
    await updateSchedule({ id: videoId, scheduled_post_at: new Date(isoIst).toISOString() }).unwrap();
  }

  // Compute next N open daily slots starting from planStartDate (skipping already-booked days)
  function computeOpenSlots(count) {
    const occupiedDates = new Set(
      videos.filter((v) => v.scheduled_post_at).map((v) => toIstDateKey(v.scheduled_post_at)),
    );
    const slots = [];
    let dayCursor = new Date(`${planStartDate}T12:00:00+05:30`);
    while (slots.length < count) {
      const dKey = toIstDateKey(dayCursor.toISOString());
      if (!occupiedDates.has(dKey)) {
        occupiedDates.add(dKey);
        slots.push({
          dateKey: dKey,
          label: dayCursor.toLocaleDateString('en-IN', {
            timeZone: 'Asia/Kolkata',
            weekday: 'short',
            day: '2-digit',
            month: 'short',
            year: 'numeric',
          }),
        });
      }
      dayCursor = new Date(dayCursor.getTime() + 86400_000);
    }
    return slots;
  }

  async function handleGenerate30Topics() {
    setPlanMsg('');
    try {
      const res = await planTopics({ niche, count: 30, provider: planProvider }).unwrap();
      const list = res?.data?.topics || [];
      setTopicsList(list);
      setShowBulk(false);
      setPlanMsg(`Generated ${list.length} topic ideas mapped across the next ${list.length} open days.`);
    } catch (e) {
      setPlanMsg(e?.data?.error?.message || 'Failed to generate 30 topics.');
    }
  }

  function handleApplyBulkPaste() {
    const lines = bulkPaste.split('\n').map((s) => s.trim()).filter(Boolean).slice(0, 31);
    setTopicsList(lines);
    setShowBulk(false);
  }

  function handleEditTopicRow(idx, val) {
    setTopicsList((prev) => prev.map((t, i) => (i === idx ? val : t)));
  }

  function handleRemoveTopicRow(idx) {
    setTopicsList((prev) => prev.filter((_, i) => i !== idx));
  }

  async function handleSave30DayPlan(e) {
    e.preventDefault();
    setPlanMsg('');
    const chId = channels[0]?.id;
    if (!chId) {
      setPlanMsg('Create a channel first under Channels.');
      return;
    }
    const cleanTopics = topicsList.map((s) => s.trim()).filter(Boolean).slice(0, 31);
    if (cleanTopics.length === 0) {
      setPlanMsg('Click "AI Suggest 30 Topics" or paste topics first.');
      return;
    }
    const slots = computeOpenSlots(cleanTopics.length);
    const items = cleanTopics.map((topic, idx) => ({
      topic,
      scheduled_post_at: new Date(`${slots[idx].dateKey}T${planTime.slice(0, 5)}:00+05:30`).toISOString(),
    }));
    try {
      await planBatch({
        channel_id: chId,
        pipeline: planPipeline,
        beat_provider: planProvider,
        target_duration_min: Number(planDuration),
        items,
      }).unwrap();
      setPlanMsg(`Scheduled ${items.length} daily videos onto your calendar!`);
      setTopicsList([]);
      setShowPlanner(false);
    } catch (err) {
      setPlanMsg(err?.data?.error?.message || 'Failed to save 30-day plan.');
    }
  }

  const previewSlots = computeOpenSlots(topicsList.length);

  return (
    <div>
      <div className="card-header">
        <h1 className="h1">Daily Upload Calendar · {monthLabel}</h1>
        <div style={{ display: 'flex', gap: 8 }}>
          <button type="button" className="btn btn-primary" onClick={() => setShowPlanner((v) => !v)}>
            {showPlanner ? 'Close Planner' : '+ Plan 30 Days'}
          </button>
          <button type="button" className="btn" onClick={() => setCursor(new Date(year, month - 1, 1))}>
            ← Prev
          </button>
          <button type="button" className="btn" onClick={() => setCursor(new Date(new Date().getFullYear(), new Date().getMonth(), 1))}>
            Today
          </button>
          <button type="button" className="btn" onClick={() => setCursor(new Date(year, month + 1, 1))}>
            Next →
          </button>
        </div>
      </div>

      {planMsg && (
        <div className="card" style={{ background: '#eff6ff', borderColor: '#bfdbfe', padding: 12, fontSize: 13 }}>
          {planMsg}
        </div>
      )}

      {showPlanner && (
        <form className="card" onSubmit={handleSave30DayPlan}>
          <div className="card-header">
            <h2 className="h2">30-Day Content Calendar Planner (Skips Already-Booked Days)</h2>
            <div style={{ display: 'flex', gap: 8 }}>
              <button type="button" className="btn" onClick={() => setShowBulk((v) => !v)}>
                {showBulk ? 'Back to Day List' : 'Paste Bulk Lines'}
              </button>
              <button type="button" className="btn btn-primary" onClick={handleGenerate30Topics} disabled={genTopics}>
                {genTopics ? 'Generating 30 Topics...' : 'AI Suggest 30 Topics'}
              </button>
            </div>
          </div>
          <div className="form-grid" style={{ marginBottom: 14 }}>
            <div className="field">
              <label>Channel Niche / Theme (for AI Topic Ideas)</label>
              <input className="input" value={niche} onChange={(e) => setNiche(e.target.value)} />
            </div>
            <div className="field">
              <label>Pipeline</label>
              <select className="input" value={planPipeline} onChange={(e) => setPlanPipeline(e.target.value)}>
                {pipelines.map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
              </select>
            </div>
            <div className="field">
              <label>AI Provider</label>
              <select className="input" value={planProvider} onChange={(e) => setPlanProvider(e.target.value)}>
                <option value="claude">Claude</option>
                <option value="agy">Antigravity CLI (agy)</option>
                <option value="gemini">Gemini</option>
                <option value="openai">OpenAI</option>
              </select>
            </div>
            <div className="field">
              <label>Target Duration (Minutes)</label>
              <input className="input" type="number" min={1} max={60} value={planDuration} onChange={(e) => setPlanDuration(e.target.value)} />
            </div>
            <div className="field">
              <label>Start Date (IST)</label>
              <input className="input" type="date" value={planStartDate} onChange={(e) => setPlanStartDate(e.target.value)} required />
            </div>
            <div className="field">
              <label>Daily Publish Time (IST)</label>
              <input className="input" type="time" value={planTime} onChange={(e) => setPlanTime(e.target.value)} required />
            </div>
          </div>
          {showBulk ? (
            <div className="field">
              <label>Paste Topics (1 per line — up to 30 days)</label>
              <textarea
                className="textarea"
                style={{ minHeight: 180 }}
                value={bulkPaste}
                onChange={(e) => setBulkPaste(e.target.value)}
                placeholder={'Why Your First $100K Is the Hardest\nHow Index Funds Actually Work\n...'}
              />
              <button type="button" className="btn" style={{ marginTop: 8 }} onClick={handleApplyBulkPaste}>
                Load Into Day-by-Day Table
              </button>
            </div>
          ) : (
            <div style={{ border: '1px solid #e2e8f0', borderRadius: 10, overflow: 'hidden' }}>
              <div style={{ maxHeight: 420, overflow: 'auto' }}>
                <table className="ckr-table">
                  <thead>
                    <tr>
                      <th style={{ width: 80 }}>Day</th>
                      <th style={{ width: 175 }}>Publish Date (IST)</th>
                      <th style={{ width: 110 }}>Time (IST)</th>
                      <th>Video Topic (Editable)</th>
                      <th style={{ width: 80 }}>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {topicsList.map((topic, idx) => (
                      <tr key={idx}>
                        <td style={{ fontWeight: 700, color: '#2563eb' }}>Day {idx + 1}</td>
                        <td style={{ fontWeight: 600 }}>{previewSlots[idx]?.label || '—'}</td>
                        <td>{planTime} IST</td>
                        <td style={{ maxWidth: 'none' }}>
                          <input
                            className="input"
                            style={{ padding: '4px 8px', height: 30 }}
                            value={topic}
                            onChange={(e) => handleEditTopicRow(idx, e.target.value)}
                          />
                        </td>
                        <td>
                          <button
                            type="button"
                            className="btn"
                            style={{ padding: '3px 8px', fontSize: 11, color: '#b91c1c', borderColor: '#fecaca' }}
                            onClick={() => handleRemoveTopicRow(idx)}
                          >
                            Remove
                          </button>
                        </td>
                      </tr>
                    ))}
                    {topicsList.length === 0 && (
                      <tr>
                        <td colSpan={5} style={{ textAlign: 'center', color: '#64748b', height: 64 }}>
                          Click <strong>AI Suggest 30 Topics</strong> or <strong>Paste Bulk Lines</strong> to populate your 30-day schedule.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          <div style={{ marginTop: 14, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: 12, color: '#64748b' }}>
              {topicsList.filter((s) => s.trim()).length} day(s) mapped to open slots starting {planStartDate} at {planTime} IST.
            </span>
            <button type="submit" className="btn btn-primary" disabled={savingBatch || topicsList.length === 0}>
              {savingBatch ? 'Scheduling...' : 'Queue 30-Day Plan'}
            </button>
          </div>
        </form>
      )}

      <div className="card" style={{ padding: 12 }}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(7, minmax(0, 1fr))', gap: 6, marginBottom: 6 }}>
          {WEEKDAYS.map((wd) => (
            <div key={wd} style={{ fontSize: 11, fontWeight: 700, color: '#64748b', textAlign: 'center', padding: '4px 0', textTransform: 'uppercase' }}>
              {wd}
            </div>
          ))}
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(7, minmax(0, 1fr))', gap: 6 }}>
          {cells.map((cell, idx) => {
            if (!cell) {
              return <div key={`empty-${idx}`} style={{ minHeight: 108, background: '#f8fafc', borderRadius: 8 }} />;
            }
            const dayVideos = byDay[cell.key] || [];
            const isToday = cell.key === todayKey;
            return (
              <div
                key={cell.key}
                style={{
                  minHeight: 108,
                  padding: 8,
                  borderRadius: 8,
                  border: isToday ? '2px solid #2563eb' : '1px solid #e2e8f0',
                  background: isToday ? '#eff6ff' : '#fff',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 4,
                }}
              >
                <div style={{ fontSize: 12, fontWeight: 700, color: isToday ? '#1d4ed8' : '#334155' }}>
                  {cell.day}
                </div>
                {dayVideos.map((v) => (
                  <button
                    key={v.id}
                    type="button"
                    onClick={() => navigate(`/videos/${v.id}`)}
                    title={`${v.topic} (${v.status})`}
                    style={{
                      textAlign: 'left',
                      border: 'none',
                      borderRadius: 6,
                      padding: '4px 6px',
                      fontSize: 11,
                      fontWeight: 600,
                      cursor: 'pointer',
                      overflow: 'hidden',
                      textOverflow: 'ellipsis',
                      whiteSpace: 'nowrap',
                      background:
                        v.status === 'uploaded_private' || v.status === 'published'
                          ? '#d1fae5'
                          : v.status === 'rendered_ready'
                            ? '#dbeafe'
                            : v.status === 'failed'
                              ? '#fee2e2'
                              : '#fef3c7',
                      color: '#0f172a',
                    }}
                  >
                    {v.scheduled_post_at ? `${toIstTimeKey(v.scheduled_post_at)} IST · ` : '• '}
                    {v.topic}
                  </button>
                ))}
              </div>
            );
          })}
        </div>
      </div>

      <div className="card" style={{ padding: 0, overflow: 'hidden' }}>
        <div style={{ padding: '14px 16px', borderBottom: '1px solid #e2e8f0', fontWeight: 700, fontSize: 14 }}>
          Schedule Video Publish Date & Time (IST)
        </div>
        <table className="ckr-table">
          <thead>
            <tr>
              <th>Publish Date (IST)</th>
              <th>Publish Time (IST)</th>
              <th>Topic</th>
              <th>Pipeline</th>
              <th>Status</th>
              <th>YouTube</th>
            </tr>
          </thead>
          <tbody>
            {videos.map((v) => {
              const dVal = v.scheduled_post_at ? toIstDateKey(v.scheduled_post_at) : '';
              const tVal = toIstTimeKey(v.scheduled_post_at, defaultPostTime);
              return (
                <tr key={v.id}>
                  <td onClick={(e) => e.stopPropagation()}>
                    <input
                      type="date"
                      className="input"
                      style={{ width: 150, padding: '4px 8px' }}
                      value={dVal}
                      onChange={(e) => onDateTimePick(v.id, e.target.value, tVal)}
                    />
                  </td>
                  <td onClick={(e) => e.stopPropagation()}>
                    <input
                      type="time"
                      className="input"
                      style={{ width: 120, padding: '4px 8px' }}
                      value={tVal}
                      disabled={!dVal}
                      onChange={(e) => onDateTimePick(v.id, dVal, e.target.value)}
                    />
                  </td>
                  <td onClick={() => navigate(`/videos/${v.id}`)}>{v.topic}</td>
                  <td onClick={() => navigate(`/videos/${v.id}`)}>{v.pipeline}</td>
                  <td onClick={() => navigate(`/videos/${v.id}`)}>
                    <span className={`badge ${v.status}`}>{v.status.replace(/_/g, ' ')}</span>
                  </td>
                  <td onClick={() => navigate(`/videos/${v.id}`)}>{v.youtube_url || 'Pending'}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
