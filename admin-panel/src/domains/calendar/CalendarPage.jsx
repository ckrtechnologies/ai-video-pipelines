import { useNavigate } from 'react-router-dom';
import { useGetVideosQuery } from '../../store/baseApi.js';

export function CalendarPage() {
  const navigate = useNavigate();
  const { data: videos = [] } = useGetVideosQuery({ limit: 100 });

  return (
    <div>
      <div className="card-header">
        <h1 className="h1">Daily Upload Calendar</h1>
      </div>
      <div className="card" style={{ padding: 0, overflow: 'hidden' }}>
        <table className="ckr-table">
          <thead>
            <tr>
              <th>Scheduled Post (IST)</th>
              <th>Topic</th>
              <th>Pipeline</th>
              <th>Status</th>
              <th>YouTube</th>
            </tr>
          </thead>
          <tbody>
            {videos.map((v) => (
              <tr key={v.id} onClick={() => navigate(`/videos/${v.id}`)}>
                <td>{v.scheduled_post_at ? new Date(v.scheduled_post_at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' }) : 'Next Available Daily Slot'}</td>
                <td>{v.topic}</td>
                <td>{v.pipeline}</td>
                <td><span className={`badge ${v.status}`}>{v.status.replace(/_/g, ' ')}</span></td>
                <td>{v.youtube_url || 'Pending'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
