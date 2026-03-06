import React, { useCallback, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { useAdaptivePoll } from '../hooks/useAdaptivePoll';
import { formatJson, listAllBoardTasks } from '../lib/api';
import { taskHasRunningStage, taskNeedsReview } from '../lib/taskState';

const FILTERS = ['all', 'active', 'in_review', 'completed'];

function formatDate(raw) {
  if (!raw) return '-';
  try {
    const d = new Date(raw);
    return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }) +
      ', ' + d.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });
  } catch { return raw; }
}

export default function TaskTicketsPage({ onSyncState }) {
  const navigate = useNavigate();
  const [tasks, setTasks] = useState([]);
  const [query, setQuery] = useState('');
  const [filter, setFilter] = useState('all');
  const [errorText, setErrorText] = useState('');
  const tasksSigRef = useRef('');

  const refresh = useCallback(async () => {
    const all = await listAllBoardTasks();
    const sig = JSON.stringify(all);
    if (sig !== tasksSigRef.current) {
      tasksSigRef.current = sig;
      setTasks(all);
    }
    setErrorText('');
  }, []);

  useAdaptivePoll({
    enabled: true,
    run: refresh,
    getBaseInterval: () => {
      if (tasks.some((t) => taskHasRunningStage(t))) return 2000;
      if (tasks.some((t) => t.task_status !== 'completed')) return 5000;
      return 15000;
    },
    deps: [],
    onState: onSyncState,
  });

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return tasks.filter((task) => {
      if (filter === 'active' && task.task_status === 'completed') return false;
      if (filter === 'completed' && task.task_status !== 'completed') return false;
      if (filter === 'in_review' && !taskNeedsReview(task)) return false;
      if (!q) return true;
      return (
        task.task_id.toLowerCase().includes(q) ||
        (task.title || '').toLowerCase().includes(q) ||
        (task.task_prompt || '').toLowerCase().includes(q)
      );
    });
  }, [tasks, query, filter]);

  return (
    <section className="page tickets-page">
      <div className="page-head">
        <div>
          <h2>Task Tickets</h2>
          <div className="meta">Click any ticket to open its action page.</div>
        </div>
        <button className="secondary" onClick={() => refresh().catch((err) => setErrorText(formatJson(err)))}>
          Refresh
        </button>
      </div>

      <div className="ticket-controls">
        <input
          placeholder="Search tickets by id, title, or prompt"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <div className="filter-row">
          {FILTERS.map((id) => (
            <button key={id} className={filter === id ? '' : 'secondary'} onClick={() => setFilter(id)}>
              {id.replace('_', ' ')}
            </button>
          ))}
        </div>
      </div>

      <div className="ticket-table-wrap">
        <table className="ticket-table">
          <thead>
            <tr>
              <th>Ticket</th>
              <th>Summary</th>
              <th>Status</th>
              <th>Current Stage</th>
              <th>Updated</th>
            </tr>
          </thead>
          <tbody>
            {filtered.length === 0 && (
              <tr>
                <td colSpan={5}>
                  <div className="empty-state">No tickets match your filters.</div>
                </td>
              </tr>
            )}
            {filtered.map((task) => {
              const statusLabel = task.task_status === 'completed' ? 'completed' : taskNeedsReview(task) ? 'in review' : 'active';
              const statusClass = task.task_status === 'completed' ? 'ok' : taskNeedsReview(task) ? 'running' : 'idle';

              return (
                <tr
                  key={task.task_id}
                  className="ticket-row"
                  onClick={() => navigate(`/tasks/${task.task_id}`)}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter' || event.key === ' ') {
                      event.preventDefault();
                      navigate(`/tasks/${task.task_id}`);
                    }
                  }}
                  tabIndex={0}
                >
                  <td><strong>{task.task_id}</strong></td>
                  <td>{task.title || 'Untitled task'}</td>
                  <td><span className={`pill ${statusClass}`}>{statusLabel}</span></td>
                  <td>{task.current_stage || '-'}</td>
                  <td className="meta">{formatDate(task.updated_at)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {errorText && <pre>{errorText}</pre>}
    </section>
  );
}
