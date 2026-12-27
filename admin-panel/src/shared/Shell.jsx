import {
  IconBrandYoutube,
  IconCalendar,
  IconLayoutDashboard,
  IconLogout,
  IconSettings,
  IconVideo,
} from '@tabler/icons-react';
import { useDispatch, useSelector } from 'react-redux';
import { NavLink, Outlet } from 'react-router-dom';
import { logout } from '../store/authSlice.js';

const NAV = [
  { to: '/', label: 'Overview', icon: IconLayoutDashboard, end: true },
  { to: '/videos', label: 'Videos', icon: IconVideo },
  { to: '/calendar', label: 'Calendar', icon: IconCalendar },
  { to: '/channels', label: 'Channels', icon: IconBrandYoutube },
  { to: '/settings', label: 'Settings', icon: IconSettings },
];

export function Shell() {
  const dispatch = useDispatch();
  const user = useSelector((s) => s.auth.user);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">Video Studio</div>
        {NAV.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
            >
              <Icon size={18} />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </aside>
      <div className="main-col">
        <header className="topbar">
          <div style={{ fontSize: 13, color: '#64748b', fontWeight: 600 }}>
            pve-office · Automated Daily Channel Cockpit
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <span style={{ fontSize: 13, fontWeight: 600 }}>{user?.name || 'Admin'}</span>
            <button type="button" className="btn" onClick={() => dispatch(logout())}>
              <IconLogout size={15} />
              Sign out
            </button>
          </div>
        </header>
        <main className="content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
