import { useEffect, useMemo, useState } from 'react';

const POLL_MS = 5000;
const DEFAULT_TITLE = 'Product X creative';
const DEFAULT_PROMPT = 'Create short-video creative for Product X';

function badgeClass(value) {
  if (value === 'approved' || value === 'succeeded' || value === 'completed') return 'ok';
  if (value === 'running' || value === 'changes_requested' || value === 'active') return 'running';
  if (value === 'failed') return 'warn';
  return 'idle';
}

function fmtJson(value) {
  return JSON.stringify(value, null, 2);
}

async function parseError(res) {
  let body;
  try {
    body = await res.json();
  } catch {
    body = { detail: { code: 'HTTP_ERROR', message: res.statusText } };
  }
  const detail = body.detail || body;
  return {
    code: detail.code || `HTTP_${res.status}`,
    message: detail.message || res.statusText,
    detail,
  };
}

export default function App() {
  const [taskId, setTaskId] = useState('t1');
  const [title, setTitle] = useState(DEFAULT_TITLE);
  const [taskPrompt, setTaskPrompt] = useState(DEFAULT_PROMPT);

  const [stageOrder, setStageOrder] = useState([]);
  const [stageGraph, setStageGraph] = useState({});
  const [task, setTask] = useState(null);
  const [timeline, setTimeline] = useState([]);
  const [historyTasks, setHistoryTasks] = useState([]);

  const [historyPage, setHistoryPage] = useState(1);
  const [historyCursor, setHistoryCursor] = useState(null);
  const [historyNextCursor, setHistoryNextCursor] = useState(null);
  const [historyPrev, setHistoryPrev] = useState([]);

  const [actionType, setActionType] = useState('validate_stage');
  const [actionStage, setActionStage] = useState('');
  const [actionAttempt, setActionAttempt] = useState('latest');
  const [actionText, setActionText] = useState('');
  const [actionSeverity, setActionSeverity] = useState('major');
  const [actionDecision, setActionDecision] = useState('approved');

  const [responseText, setResponseText] = useState('{}');
  const [pollStatus, setPollStatus] = useState('Booting...');
  const [pollClass, setPollClass] = useState('running');
  const [lastSync, setLastSync] = useState('-');

  const setResponse = (value) => setResponseText(fmtJson(value));

  const apiCommand = async (action, { stage = null, attempt = null, data = {} } = {}) => {
    const params = new URLSearchParams({ action });
    if (taskId) params.set('task_id', taskId);
    if (stage) params.set('stage', stage);
    if (attempt) params.set('attempt', attempt);

    const res = await fetch(`/v1/plane/command?${params.toString()}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ data, actor: 'ui_user' }),
    });

    if (!res.ok) throw await parseError(res);
    return res.json();
  };

  const apiRead = async (view, { stage = null, limit = 100, cursor = null } = {}) => {
    const params = new URLSearchParams({ view, limit: String(limit) });
    if (!['board', 'config'].includes(view) && taskId) params.set('task_id', taskId);
    if (stage) params.set('stage', stage);
    if (cursor) params.set('cursor', cursor);

    const res = await fetch(`/v1/plane/task?${params.toString()}`);
    if (!res.ok) throw await parseError(res);
    return res.json();
  };

  const taskSummaryFor = (stage) => (task?.stage_summary || {})[stage] || {};

  const missingPrereqs = (stage) => {
    const deps = stageGraph[stage] || [];
    return deps.filter((dep) => !((task?.stage_summary || {})[dep] || {}).latest_approved_attempt_id);
  };

  const runningStages = useMemo(() => {
    if (!task) return [];
    return stageOrder.filter((stage) => taskSummaryFor(stage).latest_execution_status === 'running');
  }, [task, stageOrder]);

  const nextStep = useMemo(() => {
    if (!task) return {
      title: 'Create or load a task',
      detail: 'Task state and next actions will appear here.',
      runCurrent: false,
      advance: false,
      runNext: false,
      nextStage: null,
    };

    const current = task.current_stage;
    if (!current) {
      return {
        title: 'Task has no active stage',
        detail: 'Check task data.',
        runCurrent: false,
        advance: false,
        runNext: false,
        nextStage: null,
      };
    }

    const idx = stageOrder.indexOf(current);
    const info = taskSummaryFor(current);

    if (info.latest_execution_status !== 'succeeded') {
      return {
        title: `Run current stage: ${current}`,
        detail: 'Current stage has not succeeded yet.',
        runCurrent: true,
        advance: false,
        runNext: false,
        nextStage: null,
      };
    }

    if (info.latest_review_status !== 'approved') {
      return {
        title: `Review stage: ${current}`,
        detail: 'Approve this stage or request changes before advancing.',
        runCurrent: true,
        advance: false,
        runNext: false,
        nextStage: null,
      };
    }

    const next = idx >= 0 && idx + 1 < stageOrder.length ? stageOrder[idx + 1] : null;
    if (!next) {
      return {
        title: 'Workflow complete',
        detail: 'No next stage remains.',
        runCurrent: false,
        advance: false,
        runNext: false,
        nextStage: null,
      };
    }

    return {
      title: `Advance to next: ${next}`,
      detail: 'Advance pointer, then run the next stage.',
      runCurrent: false,
      advance: true,
      runNext: true,
      nextStage: next,
    };
  }, [task, stageOrder]);

  const syncStamp = () => {
    setLastSync(new Date().toLocaleTimeString());
  };

  const loadConfig = async () => {
    const data = await apiRead('config');
    setStageOrder(data.stage_order || []);
    setStageGraph(data.stage_graph || {});
    if ((data.stage_order || []).length > 0) setActionStage(data.stage_order[0]);
  };

  const loadSummary = async ({ silent = true } = {}) => {
    if (!taskId) return;
    const data = await apiRead('summary');
    setTask(data.task || null);
    if (data.task?.title) setTitle(data.task.title);
    if (data.task?.task_prompt) setTaskPrompt(data.task.task_prompt);
    if (data.task?.current_stage) setActionStage(data.task.current_stage);
    if (!silent) setResponse(data);
  };

  const loadTimeline = async ({ silent = true } = {}) => {
    if (!taskId) return;
    const data = await apiRead('timeline', { limit: 200 });
    setTimeline(data.timeline || []);
    if (!silent) setResponse(data);
  };

  const loadHistory = async ({ direction = 'stay', silent = true } = {}) => {
    let nextPage = historyPage;
    let nextCursor = historyCursor;
    let prev = [...historyPrev];

    if (direction === 'reset') {
      nextPage = 1;
      nextCursor = null;
      prev = [];
      setHistoryNextCursor(null);
    }
    if (direction === 'next' && historyNextCursor) {
      prev.push(nextCursor);
      nextCursor = historyNextCursor;
      nextPage += 1;
    }
    if (direction === 'prev' && prev.length > 0) {
      nextCursor = prev.pop() || null;
      nextPage = Math.max(1, nextPage - 1);
    }

    const data = await apiRead('board', { limit: 12, cursor: nextCursor });
    setHistoryTasks(data.tasks || []);
    setHistoryPage(nextPage);
    setHistoryCursor(nextCursor);
    setHistoryPrev(prev);
    setHistoryNextCursor(data.next_cursor || null);

    if (!silent) setResponse(data);
  };

  const refreshTaskViews = async ({ silent = true } = {}) => {
    if (!taskId) return;
    await Promise.all([loadSummary({ silent }), loadTimeline({ silent })]);
  };

  const withBusy = async (label, fn) => {
    try {
      setPollStatus(label);
      setPollClass('running');
      await fn();
      setPollStatus(`Live (${POLL_MS / 1000}s)`);
      setPollClass('ok');
      syncStamp();
    } catch (err) {
      setPollStatus('Error');
      setPollClass('warn');
      setResponse(err);
      throw err;
    }
  };

  const createOrLoadTask = async () => {
    await withBusy('Creating task...', async () => {
      const result = await apiCommand('create_task', {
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
            brand_colors_hex_and_names: ['#0EA5E9 Sky Blue', '#111827 Charcoal'],
          },
        },
      });
      setResponse(result);
      await refreshTaskViews({ silent: true });
      await loadHistory({ direction: 'reset', silent: true });
    });
  };

  const runAction = async () => {
    const needsStage = new Set(['validate_stage', 'run_stage', 'add_feedback', 'review_stage', 'reopen_stage']);
    const data = {};
    if (actionType === 'add_feedback') {
      data.text = actionText || 'Needs changes';
      data.severity = actionSeverity;
    }
    if (actionType === 'review_stage') {
      data.decision = actionDecision;
      data.note = actionText;
    }

    await withBusy('Executing action...', async () => {
      const result = await apiCommand(actionType, {
        stage: needsStage.has(actionType) ? actionStage : null,
        attempt: ['add_feedback', 'review_stage', 'reopen_stage'].includes(actionType) ? actionAttempt : null,
        data,
      });
      setResponse(result);
      await refreshTaskViews({ silent: true });
      await loadHistory({ direction: 'stay', silent: true });
    });
  };

  const quickRunCurrent = async () => {
    if (!task?.current_stage) return;
    setActionStage(task.current_stage);
    setActionType('run_stage');
    await withBusy('Running current stage...', async () => {
      const result = await apiCommand('run_stage', { stage: task.current_stage });
      setResponse(result);
      await refreshTaskViews({ silent: true });
      await loadHistory({ direction: 'stay', silent: true });
    });
  };

  const quickAdvance = async () => {
    await withBusy('Advancing stage...', async () => {
      const result = await apiCommand('advance_stage');
      setResponse(result);
      await refreshTaskViews({ silent: true });
      await loadHistory({ direction: 'stay', silent: true });
    });
  };

  const quickRunNext = async () => {
    if (!nextStep.nextStage) return;
    await withBusy('Advancing and running next...', async () => {
      const advanced = await apiCommand('advance_stage');
      const runResult = await apiCommand('run_stage', { stage: nextStep.nextStage });
      setResponse({ advanced, runResult });
      await refreshTaskViews({ silent: true });
      await loadHistory({ direction: 'stay', silent: true });
    });
  };

  const runPoll = async () => {
    try {
      setPollStatus('Syncing...');
      setPollClass('running');
      await Promise.all([refreshTaskViews({ silent: true }), loadHistory({ direction: 'stay', silent: true })]);
      setPollStatus(`Live (${POLL_MS / 1000}s)`);
      setPollClass('ok');
      syncStamp();
    } catch {
      setPollStatus('Sync error');
      setPollClass('warn');
    }
  };

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        setPollStatus('Bootstrapping...');
        setPollClass('running');
        await apiCommand('bootstrap');
        await loadConfig();
        await loadHistory({ direction: 'reset', silent: true });
        if (taskId) await refreshTaskViews({ silent: true });
        if (active) {
          setPollStatus(`Live (${POLL_MS / 1000}s)`);
          setPollClass('ok');
          syncStamp();
        }
      } catch (err) {
        if (active) {
          setPollStatus('Init error');
          setPollClass('warn');
          setResponse(err);
        }
      }
    })();

    const timer = setInterval(() => {
      runPoll().catch(() => {});
    }, POLL_MS);

    return () => {
      active = false;
      clearInterval(timer);
    };
  }, []);

  return (
    <main className="shell">
      <header className="panel topbar">
        <div>
          <h1>Task Stage Plane</h1>
          <p>Review-driven execution with prerequisite enforcement and 5-second live sync.</p>
        </div>
        <div className="poll-box">
          <div className={`pill ${pollClass}`}>{pollStatus}</div>
          <div className="meta">Last sync: {lastSync}</div>
        </div>
      </header>

      <section className="panel task-panel">
        <div className="task-grid">
          <label>
            Task ID
            <input value={taskId} onChange={(e) => setTaskId(e.target.value)} />
          </label>
          <label>
            Title
            <input value={title} onChange={(e) => setTitle(e.target.value)} />
          </label>
          <label className="wide">
            Prompt
            <input value={taskPrompt} onChange={(e) => setTaskPrompt(e.target.value)} />
          </label>
          <button onClick={createOrLoadTask}>Create / Load Task</button>
          <button className="secondary" onClick={() => refreshTaskViews({ silent: false }).catch(setResponse)}>
            Refresh Task
          </button>
          <button className="secondary" onClick={() => loadTimeline({ silent: false }).catch(setResponse)}>
            Refresh Timeline
          </button>
        </div>

        <div className="snapshot-grid">
          <article className="snapshot-card">
            <div className="meta">Task Status</div>
            <div className="big-value">{task?.task_status || '-'}</div>
          </article>
          <article className="snapshot-card">
            <div className="meta">Current Stage</div>
            <div className="big-value">{task?.current_stage || '-'}</div>
          </article>
          <article className="snapshot-card">
            <div className="meta">Task Title</div>
            <div className="big-value">{task?.title || '-'}</div>
          </article>
        </div>
      </section>

      <section className="panel history-panel">
        <div className="panel-title-row">
          <h2>Past Tasks</h2>
          <div className="history-controls">
            <button className="secondary" disabled={!historyPrev.length} onClick={() => loadHistory({ direction: 'prev', silent: true }).catch(setResponse)}>
              Prev
            </button>
            <span className="meta">Page {historyPage}</span>
            <button className="secondary" disabled={!historyNextCursor} onClick={() => loadHistory({ direction: 'next', silent: true }).catch(setResponse)}>
              Next
            </button>
          </div>
        </div>
        <div className="history-list">
          {historyTasks.length === 0 && <div className="history-empty">No tasks found.</div>}
          {historyTasks.map((row) => (
            <button
              key={row.task_id}
              className={`history-item ${row.task_id === taskId ? 'active' : ''}`}
              onClick={() => {
                setTaskId(row.task_id);
                setTitle(row.title || row.task_id);
                setTaskPrompt(row.task_prompt || DEFAULT_PROMPT);
                refreshTaskViews({ silent: true }).catch(setResponse);
              }}
            >
              <div className="history-head">
                <strong>{row.task_id}</strong>
                <span className={`pill ${badgeClass(row.task_status)}`}>{row.task_status || 'active'}</span>
              </div>
              <div className="history-title">{row.title || 'Untitled'}</div>
              <div className="history-meta">current: {row.current_stage || '-'}</div>
            </button>
          ))}
        </div>
      </section>

      <section className="panel board-panel">
        <div className="panel-title-row">
          <h2>Where Task Is</h2>
          <div className={`pill ${runningStages.length ? 'running' : 'idle'}`}>
            {runningStages.length ? `Running: ${runningStages.join(', ')}` : 'No active stage run'}
          </div>
        </div>
        <div className="stage-lane">
          {stageOrder.map((stage) => {
            const info = taskSummaryFor(stage);
            const missing = missingPrereqs(stage);
            const classes = ['stage-card'];
            if (task?.current_stage === stage) classes.push('current');
            if (info.latest_execution_status === 'running') classes.push('running');
            if (info.latest_execution_status === 'succeeded' && info.latest_review_status === 'approved') classes.push('done');
            if (!classes.includes('done') && !classes.includes('current') && missing.length) classes.push('blocked');

            return (
              <article key={stage} className={classes.join(' ')}>
                <div className="stage-name">{stage}</div>
                <div className="stage-tags">
                  <span className={`pill ${badgeClass(info.latest_execution_status)}`}>exec: {info.latest_execution_status || '-'}</span>
                  <span className={`pill ${badgeClass(info.latest_review_status)}`}>review: {info.latest_review_status || '-'}</span>
                </div>
                <div className="stage-mini">attempt {info.latest_attempt_no || 0}</div>
                <div className="stage-mini">{missing.length ? `needs: ${missing.join(', ')}` : 'ready'}</div>
              </article>
            );
          })}
        </div>

        <div className="next-step-panel">
          <div>
            <div className="meta">Next Recommended Step</div>
            <div className="next-title">{nextStep.title}</div>
            <div className="next-detail">{nextStep.detail}</div>
          </div>
          <div className="next-actions">
            <button onClick={quickRunCurrent} disabled={!nextStep.runCurrent}>
              Run Current Stage
            </button>
            <button className="secondary" onClick={quickAdvance} disabled={!nextStep.advance}>
              Advance
            </button>
            <button className="secondary" onClick={quickRunNext} disabled={!nextStep.runNext}>
              Run Next Stage
            </button>
          </div>
        </div>
      </section>

      <section className="panel actions-panel">
        <h2>Actions</h2>
        <div className="actions-grid">
          <label>
            Stage
            <select value={actionStage} onChange={(e) => setActionStage(e.target.value)}>
              {stageOrder.map((stage) => (
                <option key={stage} value={stage}>
                  {stage}
                </option>
              ))}
            </select>
          </label>
          <label>
            Attempt
            <input value={actionAttempt} onChange={(e) => setActionAttempt(e.target.value)} />
          </label>
          <label>
            Action
            <select value={actionType} onChange={(e) => setActionType(e.target.value)}>
              <option value="bootstrap">bootstrap</option>
              <option value="validate_stage">validate_stage</option>
              <option value="run_stage">run_stage</option>
              <option value="add_feedback">add_feedback</option>
              <option value="review_stage">review_stage</option>
              <option value="reopen_stage">reopen_stage</option>
              <option value="advance_stage">advance_stage</option>
            </select>
          </label>
          <label className="wide">
            Feedback / Note
            <input value={actionText} onChange={(e) => setActionText(e.target.value)} placeholder="Feedback text or review note" />
          </label>
          <label>
            Severity
            <select value={actionSeverity} onChange={(e) => setActionSeverity(e.target.value)}>
              <option value="minor">minor</option>
              <option value="major">major</option>
              <option value="critical">critical</option>
            </select>
          </label>
          <label>
            Decision
            <select value={actionDecision} onChange={(e) => setActionDecision(e.target.value)}>
              <option value="approved">approved</option>
              <option value="changes_requested">changes_requested</option>
            </select>
          </label>
          <button onClick={runAction}>Send Action</button>
        </div>
        <pre>{responseText}</pre>
      </section>

      <section className="panel timeline-panel">
        <h2>Timeline</h2>
        <div className="timeline">
          {timeline.length === 0 && <div className="history-empty">No timeline events yet.</div>}
          {timeline.map((event) => (
            <article key={event.event_id || `${event.event_type}-${event.created_at}`} className="timeline-item">
              <div>
                <strong>{event.event_type}</strong> {event.stage ? `(${event.stage})` : ''}
              </div>
              <div className="meta">
                {event.created_at || '-'} {event.attempt_id ? `| ${event.attempt_id}` : ''}
              </div>
            </article>
          ))}
        </div>
      </section>
    </main>
  );
}
