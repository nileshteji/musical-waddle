import React, { useCallback, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';

import { useAdaptivePoll } from '../hooks/useAdaptivePoll';
import { formatJson, listAllBoardTasks } from '../lib/api';
import { taskNeedsReview } from '../lib/taskState';

const FILTERS = ['all', 'active', 'needs_review', 'completed'];

export default function LibraryPage({ onSyncState }) {
  const [tasks, setTasks] = useState([]);
  const [filter, setFilter] = useState('all');
  const [query, setQuery] = useState('');
  const [errorText, setErrorText] = useState('');
  const tasksSigRef = useRef('');

  const refreshTasks = useCallback(async () => {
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
    run: refreshTasks,
    getBaseInterval: () => 15000,
    deps: [],
    onState: onSyncState,
  });

  const filtered = useMemo(() => {
    return tasks.filter((task) => {
      if (filter === 'active' && task.task_status === 'completed') return false;
      if (filter === 'completed' && task.task_status !== 'completed') return false;
      if (filter === 'needs_review' && !taskNeedsReview(task)) return false;
      if (!query.trim()) return true;

      const q = query.trim().toLowerCase();
      return (
        task.task_id.toLowerCase().includes(q) ||
        (task.title || '').toLowerCase().includes(q) ||
        (task.task_prompt || '').toLowerCase().includes(q)
      );
    });
  }, [filter, query, tasks]);

  return (
    <section className="page library-page">
      <div className="page-head">
        <h2>Task Library</h2>
        <button className="secondary" onClick={() => refreshTasks().catch((err) => setErrorText(formatJson(err)))}>
          Refresh
        </button>
      </div>

      <div className="library-controls">
        <input
          placeholder="Search by task id, title, or prompt"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <div className="filter-row">
          {FILTERS.map((id) => (
            <button
              key={id}
              className={filter === id ? '' : 'secondary'}
              onClick={() => setFilter(id)}
            >
              {id.replace('_', ' ')}
            </button>
          ))}
        </div>
      </div>

      <div className="library-list">
        {filtered.length === 0 && <div className="empty-state">No tasks match your filter.</div>}
        {filtered.map((task) => (
          <article key={task.task_id} className="library-item">
            <div className="library-item-top">
              <strong>{task.task_id}</strong>
              <span className={`pill ${task.task_status === 'completed' ? 'ok' : taskNeedsReview(task) ? 'running' : 'idle'}`}>
                {task.task_status === 'completed' ? 'completed' : taskNeedsReview(task) ? 'needs review' : 'active'}
              </span>
            </div>
            <div className="library-title">{task.title || 'Untitled task'}</div>
            <div className="meta">Current stage: {task.current_stage || '-'}</div>
            <div className="library-actions">
              <Link to={`/tasks/${task.task_id}`} className="button-link">Open Workspace</Link>
            </div>
          </article>
        ))}
      </div>

      <div className="library-footer">
        <div className="meta">Showing {filtered.length} of {tasks.length} tasks</div>
      </div>

      {errorText && <pre>{errorText}</pre>}
    </section>
  );
}
