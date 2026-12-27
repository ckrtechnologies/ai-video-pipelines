import { useState } from 'react';
import { useDispatch } from 'react-redux';
import { setAuth } from '../../store/authSlice.js';
import { useLoginMutation } from '../../store/baseApi.js';

export function LoginPage() {
  const dispatch = useDispatch();
  const [login, { isLoading }] = useLoginMutation();
  const [email, setEmail] = useState('admin@ckrtechnologies.com');
  const [password, setPassword] = useState('');
  const [err, setErr] = useState('');

  async function onSubmit(e) {
    e.preventDefault();
    setErr('');
    try {
      const res = await login({ email, password }).unwrap();
      dispatch(setAuth(res.data));
    } catch (e2) {
      setErr(e2?.data?.error?.message || 'Login failed');
    }
  }

  return (
    <div style={{ minHeight: '100vh', display: 'grid', placeItems: 'center', background: '#0f172a' }}>
      <form className="card" style={{ width: 380 }} onSubmit={onSubmit}>
        <h1 className="h1" style={{ marginBottom: 6 }}>Video Studio Cockpit</h1>
        <p style={{ fontSize: 13, color: '#64748b', marginTop: 0, marginBottom: 18 }}>
          Sign in to manage Beat Gates, Night Renders & YouTube Schedules
        </p>
        {err && <div style={{ color: '#b91c1c', fontSize: 13, marginBottom: 12 }}>{err}</div>}
        <div className="field" style={{ marginBottom: 12 }}>
          <label>Email</label>
          <input className="input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </div>
        <div className="field" style={{ marginBottom: 18 }}>
          <label>Password</label>
          <input className="input" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        </div>
        <button className="btn btn-primary" style={{ width: '100%', justifyContent: 'center' }} disabled={isLoading}>
          {isLoading ? 'Signing in...' : 'Sign In'}
        </button>
      </form>
    </div>
  );
}
