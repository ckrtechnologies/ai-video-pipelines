import { useState } from 'react';

export function SearchSelect({ label, options = [], value, onChange, placeholder = 'Select...' }) {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState('');
  const selected = options.find((o) => o.value === value);
  const filtered = options.filter((o) =>
    `${o.label} ${o.sub || ''}`.toLowerCase().includes(q.toLowerCase()),
  );

  return (
    <div className="field dropdown-wrap">
      {label && <label>{label}</label>}
      <button
        type="button"
        className="input"
        style={{ textAlign: 'left', cursor: 'pointer', display: 'flex', justifyContent: 'space-between' }}
        onClick={() => setOpen((v) => !v)}
      >
        <span>{selected ? selected.label : placeholder}</span>
        <span style={{ color: '#94a3b8' }}>▾</span>
      </button>
      {open && (
        <div className="dropdown-menu">
          <div style={{ padding: 6, borderBottom: '1px solid #e2e8f0' }}>
            <input
              className="input"
              placeholder="Search..."
              value={q}
              onChange={(e) => setQ(e.target.value)}
              autoFocus
            />
          </div>
          {filtered.map((o) => (
            <div
              key={o.value}
              className="dropdown-opt"
              onClick={() => {
                onChange(o.value);
                setOpen(false);
                setQ('');
              }}
            >
              <div style={{ fontWeight: 600 }}>{o.label}</div>
              {o.sub && <div style={{ fontSize: 11, color: '#64748b' }}>{o.sub}</div>}
            </div>
          ))}
          {filtered.length === 0 && (
            <div style={{ padding: 10, fontSize: 12, color: '#64748b' }}>No matches</div>
          )}
        </div>
      )}
    </div>
  );
}
