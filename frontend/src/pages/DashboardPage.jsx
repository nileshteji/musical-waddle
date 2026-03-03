import React, { useCallback, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';

import TaskNowCard from '../components/TaskNowCard';
import { useAdaptivePoll } from '../hooks/useAdaptivePoll';
import { apiCommand, apiRead, formatJson, listAllBoardTasks } from '../lib/api';
import { generateTaskId } from '../lib/taskId';
import { nextStep, taskHasRunningStage, taskNeedsReview } from '../lib/taskState';

export default function DashboardPage({ onSyncState, directoryTasks, setDirectoryTasks }) {
  const navigate = useNavigate();
  const [config, setConfig] = useState({ stage_order: [], stage_graph: {} });
  const [errorText, setErrorText] = useState('');
  const [query, setQuery] = useState('');
  const [draftTitle, setDraftTitle] = useState('');
  const [draftPrompt, setDraftPrompt] = useState('');
  const [createStatus, setCreateStatus] = useState('');
  const [draggingTaskId, setDraggingTaskId] = useState('');
  const [dropStatus, setDropStatus] = useState('');

  const refresh = useCallback(async () => {
    const [tasks, cfg] = await Promise.all([
      listAllBoardTasks(),
      apiRead('config', { limit: 1 }),
    ]);
    setDirectoryTasks(tasks);
    setConfig({ stage_order: cfg.stage_order || [], stage_graph: cfg.stage_graph || {} });
    setErrorText('');
  }, [setDirectoryTasks]);

  const createTask = useCallback(async () => {
    const title = (draftTitle || 'Untitled task').trim();
    const taskPrompt = draftPrompt.trim();
    if (!taskPrompt) {
      setErrorText('Task prompt is required.');
      return;
    }

    setCreateStatus('Creating task...');
    let createdTaskId = '';
    let created = false;

    for (let attempt = 0; attempt < 3; attempt += 1) {
      const taskId = generateTaskId(title);
      const result = await apiCommand('create_task', {
        taskId,
        data: {
          title,
          task_prompt: taskPrompt,
          initial_context: {
            target_duration_sec: 30,
            creative_intent: 'performance ad',
            campaign_goal: 'signups',
          },
          brand_questionnaire_answers: {
            brand_name: title,
            brand_summary: `Campaign for ${title}`,
            target_audience: 'general digital audience',
            primary_goal: 'qualified signups',
            tone_profile: ['confident'],
            differentiators: ['clear value proposition'],
            constraints: ['avoid exaggerated claims'],
          },
        },
      });
      if (result.created !== false) {
        createdTaskId = taskId;
        created = true;
        break;
      }
    }

    if (!created) {
      throw new Error('Could not generate a unique task id. Please retry.');
    }

    setDraftTitle('');
    setDraftPrompt('');
    setCreateStatus(`Created: ${createdTaskId}`);
    await refresh();
    navigate(`/tasks/${createdTaskId}`);
  }, [draftPrompt, draftTitle, navigate, refresh]);

  useAdaptivePoll({
    enabled: true,
    run: refresh,
    getBaseInterval: () => {
      if (directoryTasks.some((task) => taskHasRunningStage(task))) return 2000;
      if (directoryTasks.some((task) => task.task_status !== 'completed')) return 5000;
      return 15000;
    },
    deps: [],
    onState: onSyncState,
  });

  const nowCards = useMemo(() => {
    return directoryTasks.slice(0, 8).map((task) => {
      const step = nextStep(task, config.stage_order);
      let stateLabel = 'idle';
      if (taskHasRunningStage(task)) stateLabel = 'running';
      else if (taskNeedsReview(task)) stateLabel = 'awaiting_review';
      else if (task.task_status === 'completed') stateLabel = 'completed';
      return { task, step, stateLabel };
    });
  }, [config.stage_order, directoryTasks]);

  const activeCount = directoryTasks.filter((task) => task.task_status !== 'completed').length;
  const reviewCount = directoryTasks.filter((task) => taskNeedsReview(task)).length;
  const completedCount = directoryTasks.filter((task) => task.task_status === 'completed').length;
  const filteredTasks = useMemo(() => {
    if (!query.trim()) return directoryTasks;
    const q = query.trim().toLowerCase();
    return directoryTasks.filter(
      (task) =>
        task.task_id.toLowerCase().includes(q) ||
        (task.title || '').toLowerCase().includes(q) ||
        (task.task_prompt || '').toLowerCase().includes(q),
    );
  }, [directoryTasks, query]);

  const runTaskDropAction = useCallback(async (action, taskId) => {
    const task = directoryTasks.find((item) => item.task_id === taskId);
    if (!task) {
      setErrorText(`Task not found: ${taskId}`);
      return;
    }
    const currentStage = task.current_stage;
    if (!currentStage && action !== 'open_workspace') {
      setErrorText(`Task ${task.task_id} has no current stage.`);
      return;
    }

    if (action === 'open_workspace') {
      navigate(`/tasks/${task.task_id}`);
      return;
    }
    if (action === 'run_current_stage') {
      await apiCommand('run_stage', { taskId: task.task_id, stage: currentStage });
      setDropStatus(`Ran ${currentStage} for ${task.task_id}`);
    } else if (action === 'advance_task') {
      await apiCommand('advance_stage', { taskId: task.task_id });
      setDropStatus(`Advanced ${task.task_id}`);
    } else if (action === 'approve_current_stage') {
      await apiCommand('review_stage', {
        taskId: task.task_id,
        stage: currentStage,
        attempt: 'latest',
        data: { decision: 'approved', note: 'Approved via task drag and drop.' },
      });
      setDropStatus(`Approved ${currentStage} for ${task.task_id}`);
    } else if (action === 'request_changes_current_stage') {
      const note = window.prompt(`Add note for ${task.task_id} (${currentStage})`);
      if (!note || !note.trim()) {
        setErrorText('A note is required to request changes.');
        return;
      }
      await apiCommand('review_stage', {
        taskId: task.task_id,
        stage: currentStage,
        attempt: 'latest',
        data: { decision: 'changes_requested', note: note.trim() },
      });
      setDropStatus(`Requested changes on ${currentStage} for ${task.task_id}`);
    }

    await refresh();
    setErrorText('');
  }, [directoryTasks, navigate, refresh]);

  return (
    <section className="page dashboard-page">
      <div className="page-head">
        <h2>Dashboard</h2>
        <button className="secondary" onClick={() => refresh().catch((err) => setErrorText(formatJson(err)))}>
          Refresh
        </button>
      </div>

      <div className="kpi-grid">
        <article className="kpi-card">
          <div className="meta">Active Tasks</div>
          <div className="kpi-value">{activeCount}</div>
        </article>
        <article className="kpi-card">
          <div className="meta">Needs Review</div>
          <div className="kpi-value">{reviewCount}</div>
        </article>
        <article className="kpi-card">
          <div className="meta">Completed</div>
          <div className="kpi-value">{completedCount}</div>
        </article>
      </div>

      <section className="create-task-panel">
        <div className="panel-title-row">
          <h3>Create Task</h3>
          <div className="meta">Task ID is auto-generated client-side</div>
        </div>
        <div className="create-grid">
          <label>
            Title
            <input
              placeholder="Spring campaign teaser"
              value={draftTitle}
              onChange={(e) => setDraftTitle(e.target.value)}
            />
          </label>
          <label className="wide">
            Prompt
            <input
              placeholder="Create a 30s product video focused on conversion."
              value={draftPrompt}
              onChange={(e) => setDraftPrompt(e.target.value)}
            />
          </label>
          <div className="create-actions">
            <button onClick={() => createTask().catch((err) => setErrorText(formatJson(err)))}>
              Create Task
            </button>
            {createStatus && <span className="meta">{createStatus}</span>}
          </div>
        </div>
      </section>

      <div className="now-grid">
        {nowCards.length === 0 && <div className="empty-state">No tasks found. Create your first task above.</div>}
        {nowCards.map(({ task, step, stateLabel }) => (
          <TaskNowCard key={task.task_id} task={task} nextStep={step} stateLabel={stateLabel} />
        ))}
      </div>

      <section className="all-tasks-panel">
        <div className="panel-title-row">
          <h3>All Tasks</h3>
          <div className="meta">{filteredTasks.length} shown</div>
        </div>
        <section className="action-drop-board task-drop-board">
          <div className="panel-title-row">
            <h3>Task Drag Actions</h3>
            <span className="meta">Dragging: {draggingTaskId || '-'}</span>
          </div>
          <div className="drop-zone-grid">
            <article
              className="drop-zone ok"
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                const taskId = e.dataTransfer.getData('text/plain') || draggingTaskId;
                runTaskDropAction('run_current_stage', taskId).catch((err) => setErrorText(formatJson(err)));
              }}
            >
              <div className="drop-zone-title">Run Current Stage</div>
              <div className="meta">Drop task to run its current stage.</div>
            </article>
            <article
              className="drop-zone running"
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                const taskId = e.dataTransfer.getData('text/plain') || draggingTaskId;
                runTaskDropAction('approve_current_stage', taskId).catch((err) => setErrorText(formatJson(err)));
              }}
            >
              <div className="drop-zone-title">Approve Current Stage</div>
              <div className="meta">Drop task to approve latest attempt.</div>
            </article>
            <article
              className="drop-zone warn"
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                const taskId = e.dataTransfer.getData('text/plain') || draggingTaskId;
                runTaskDropAction('request_changes_current_stage', taskId).catch((err) => setErrorText(formatJson(err)));
              }}
            >
              <div className="drop-zone-title">Request Changes</div>
              <div className="meta">Drop task to request changes on current stage.</div>
            </article>
            <article
              className="drop-zone idle"
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                const taskId = e.dataTransfer.getData('text/plain') || draggingTaskId;
                runTaskDropAction('advance_task', taskId).catch((err) => setErrorText(formatJson(err)));
              }}
            >
              <div className="drop-zone-title">Advance Task</div>
              <div className="meta">Drop task to advance to next stage.</div>
            </article>
          </div>
          {dropStatus && <div className="meta">{dropStatus}</div>}
        </section>
        <div className="all-task-controls">
          <input
            placeholder="Search all tasks by id/title/prompt"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <Link className="button-link" to="/library">Open Full Library</Link>
        </div>
        <div className="all-tasks-list">
          {filteredTasks.length === 0 && <div className="empty-state">No tasks match your search.</div>}
          {filteredTasks.map((task) => (
            <article
              key={task.task_id}
              className="all-task-row"
              draggable
              onClick={() => navigate(`/tasks/${task.task_id}`)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' || event.key === ' ') {
                  event.preventDefault();
                  navigate(`/tasks/${task.task_id}`);
                }
              }}
              tabIndex={0}
              onDragStart={(event) => {
                event.dataTransfer.setData('text/plain', task.task_id);
                event.dataTransfer.effectAllowed = 'move';
                setDraggingTaskId(task.task_id);
              }}
              onDragEnd={() => setDraggingTaskId('')}
            >
              <div>
                <strong>{task.task_id}</strong>
                <div className="meta">{task.title || 'Untitled task'}</div>
              </div>
              <div className="meta">stage: {task.current_stage || '-'}</div>
              <div>
                <button
                  className="secondary"
                  onClick={(event) => {
                    event.stopPropagation();
                    navigate(`/tasks/${task.task_id}`);
                  }}
                >
                  Open
                </button>
              </div>
            </article>
          ))}
        </div>
      </section>

      {errorText && <pre>{errorText}</pre>}
    </section>
  );
}
