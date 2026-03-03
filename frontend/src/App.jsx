import React, { useCallback, useEffect, useState } from 'react';
import { Route, Routes, useNavigate } from 'react-router-dom';

import SyncBadge from './components/SyncBadge';
import { listAllBoardTasks } from './lib/api';
import AgentBoardPage from './pages/AgentBoardPage';
import LibraryPage from './pages/LibraryPage';
import TaskTicketsPage from './pages/TaskTicketsPage';

export default function App() {
  const navigate = useNavigate();
  const [syncState, setSyncState] = useState({ mode: 'idle', intervalMs: 0, lastSync: '-' });
  const [directoryTasks, setDirectoryTasks] = useState([]);
  const [quickTaskId, setQuickTaskId] = useState('');

  const refreshDirectory = useCallback(async () => {
    const tasks = await listAllBoardTasks();
    setDirectoryTasks(tasks);
  }, []);

  useEffect(() => {
    refreshDirectory().catch(() => {});
    const timer = window.setInterval(() => {
      refreshDirectory().catch(() => {});
    }, 15000);
    return () => window.clearInterval(timer);
  }, [refreshDirectory]);

  return (
    <main className="app-shell">
      <header className="app-topbar" aria-label="Workspace toolbar">
        <div className="topbar-controls">
          <div className="quick-switch-wrap">
            <div className="meta">Open task</div>
            <div className="quick-switch">
              <select value={quickTaskId} onChange={(e) => setQuickTaskId(e.target.value)}>
                <option value="">Select task by ID/title</option>
                {directoryTasks.map((task) => (
                  <option key={task.task_id} value={task.task_id}>
                    {task.task_id} | {task.title || 'Untitled'}
                  </option>
                ))}
              </select>
              <button
                className="secondary"
                disabled={!quickTaskId}
                onClick={() => {
                  navigate(`/tasks/${quickTaskId}`);
                  setQuickTaskId('');
                }}
              >
                Open
              </button>
            </div>
          </div>
          <SyncBadge syncState={syncState} />
        </div>
      </header>

      <Routes>
        <Route path="/" element={<AgentBoardPage onSyncState={setSyncState} />} />
        <Route path="/tasks/:taskId" element={<AgentBoardPage onSyncState={setSyncState} />} />
        <Route path="/tickets" element={<TaskTicketsPage onSyncState={setSyncState} />} />
        <Route path="/library" element={<LibraryPage onSyncState={setSyncState} />} />
        <Route path="*" element={<AgentBoardPage onSyncState={setSyncState} />} />
      </Routes>
    </main>
  );
}
