import { useSelector } from 'react-redux';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { LoginPage } from './domains/auth/LoginPage.jsx';
import { CalendarPage } from './domains/calendar/CalendarPage.jsx';
import { ChannelsPage } from './domains/channels/ChannelsPage.jsx';
import { OverviewPage } from './domains/overview/OverviewPage.jsx';
import { SettingsPage } from './domains/settings/SettingsPage.jsx';
import { VideoDetailPage } from './domains/videos/VideoDetailPage.jsx';
import { VideosPage } from './domains/videos/VideosPage.jsx';
import { Shell } from './shared/Shell.jsx';

export default function App() {
  const token = useSelector((s) => s.auth.token);

  if (!token) {
    return <LoginPage />;
  }

  return (
    <BrowserRouter basename="/admin">
      <Routes>
        <Route element={<Shell />}>
          <Route index element={<OverviewPage />} />
          <Route path="videos" element={<VideosPage />} />
          <Route path="videos/:id" element={<VideoDetailPage />} />
          <Route path="calendar" element={<CalendarPage />} />
          <Route path="channels" element={<ChannelsPage />} />
          <Route path="settings" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
