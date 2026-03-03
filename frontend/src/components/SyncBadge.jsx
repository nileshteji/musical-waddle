import React from 'react';

export default function SyncBadge({ syncState }) {
  const mode = syncState?.mode || 'idle';
  const label =
    mode === 'syncing'
      ? 'Syncing'
      : mode === 'error'
      ? `Reconnect in ${Math.round((syncState?.intervalMs || 0) / 1000)}s`
      : `Live ${Math.round((syncState?.intervalMs || 0) / 1000)}s`;

  return (
    <div className="sync-badge-wrap">
      <div className={`pill ${mode === 'error' ? 'warn' : mode === 'syncing' ? 'running' : 'ok'}`}>{label}</div>
      <div className="meta">Last sync: {syncState?.lastSync || '-'}</div>
    </div>
  );
}
