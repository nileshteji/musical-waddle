import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';

import ActionDropBoard from '../components/ActionDropBoard';
import AttemptList from '../components/AttemptList';
import OutputPreview from '../components/OutputPreview';
import ReviewPanel from '../components/ReviewPanel';
import StageRail from '../components/StageRail';
import TimelineFeed from '../components/TimelineFeed';
import { useAdaptivePoll } from '../hooks/useAdaptivePoll';
import { apiCommand, apiRead, formatJson } from '../lib/api';

const TABS = ['latest_output', 'attempts', 'feedback', 'timeline', 'raw_json'];

export default function TaskWorkspacePage({ onSyncState }) {
  const { taskId } = useParams();

  const [workspace, setWorkspace] = useState(null);
  const [selectedStage, setSelectedStage] = useState('');
  const [selectedAttempt, setSelectedAttempt] = useState(null);
  const [attempts, setAttempts] = useState([]);
  const [feedback, setFeedback] = useState([]);
  const [tab, setTab] = useState('latest_output');
  const [draggingStage, setDraggingStage] = useState('');

  const [advancedAction, setAdvancedAction] = useState('run_stage');
  const [advancedAttempt, setAdvancedAttempt] = useState('latest');
  const [advancedNote, setAdvancedNote] = useState('');
  const [advancedSeverity, setAdvancedSeverity] = useState('major');
  const [advancedDecision, setAdvancedDecision] = useState('approved');

  const [responseText, setResponseText] = useState('{}');
  const [errorText, setErrorText] = useState('');

  const loadWorkspace = useCallback(async () => {
    if (!taskId) return;
    const data = await apiRead('workspace', { taskId, limit: 200 });
    setWorkspace(data);
    setErrorText('');

    const defaultStage = data.task?.current_stage || data.stage_order?.[0] || '';
    setSelectedStage((prev) => (prev && data.stage_order?.includes(prev) ? prev : defaultStage));
  }, [taskId]);

  const loadAttempts = useCallback(
    async (stage) => {
      if (!taskId || !stage) return;
      const data = await apiRead('attempts', { taskId, stage, limit: 100 });
      setAttempts(data.attempts || []);
      setSelectedAttempt((prev) => {
        if (!prev) return data.attempts?.[0] || null;
        return data.attempts?.find((item) => item.attempt_id === prev.attempt_id) || data.attempts?.[0] || null;
      });
      setErrorText('');
    },
    [taskId],
  );

  const loadFeedback = useCallback(
    async (stage) => {
      if (!taskId || !stage) return;
      const data = await apiRead('feedback', { taskId, stage, limit: 100 });
      setFeedback(data.feedback || []);
      setErrorText('');
    },
    [taskId],
  );

  const refreshAll = useCallback(async () => {
    await loadWorkspace();
  }, [loadWorkspace]);

  useEffect(() => {
    refreshAll().catch((err) => setErrorText(formatJson(err)));
  }, [refreshAll]);

  useEffect(() => {
    if (!selectedStage) return;
    Promise.all([loadAttempts(selectedStage), loadFeedback(selectedStage)]).catch((err) => setErrorText(formatJson(err)));
  }, [selectedStage, loadAttempts, loadFeedback]);

  useAdaptivePoll({
    enabled: Boolean(taskId),
    run: async () => {
      await loadWorkspace();
      if (selectedStage) {
        await Promise.all([loadAttempts(selectedStage), loadFeedback(selectedStage)]);
      }
    },
    getBaseInterval: () => {
      const running = workspace?.stage_cards?.some((card) => card.status === 'running');
      if (running) return 2000;
      if (workspace?.task?.task_status === 'completed') return 15000;
      return 5000;
    },
    deps: [taskId, selectedStage],
    onState: onSyncState,
  });

  const stageCards = workspace?.stage_cards || [];
  const stageCard = stageCards.find((card) => card.stage === selectedStage) || null;
  const latestAttempt = stageCard?.latest_attempt || null;
  const timeline = workspace?.timeline || [];
  const nextStep = workspace?.next_step || null;

  const runAction = useCallback(
    async (action, { stage = null, attempt = null, data = {} } = {}) => {
      if (!taskId) return;
      const response = await apiCommand(action, { taskId, stage, attempt, data });
      setResponseText(formatJson(response));
      await loadWorkspace();
      const stageToLoad = stage || selectedStage;
      if (stageToLoad) {
        await Promise.all([loadAttempts(stageToLoad), loadFeedback(stageToLoad)]);
      }
      setErrorText('');
    },
    [taskId, loadWorkspace, selectedStage, loadAttempts, loadFeedback],
  );

  const handleAdvancedAction = useCallback(async () => {
    const data = {};
    if (advancedAction === 'add_feedback') {
      data.text = advancedNote || 'Needs changes';
      data.severity = advancedSeverity;
    }
    if (advancedAction === 'review_stage') {
      data.decision = advancedDecision;
      data.note = advancedNote;
    }

    const stage = new Set(['validate_stage', 'run_stage', 'add_feedback', 'review_stage', 'reopen_stage']).has(advancedAction)
      ? selectedStage
      : null;
    const attempt = ['add_feedback', 'review_stage', 'reopen_stage'].includes(advancedAction)
      ? advancedAttempt
      : null;

    await runAction(advancedAction, { stage, attempt, data });
  }, [
    advancedAction,
    advancedAttempt,
    advancedDecision,
    advancedNote,
    advancedSeverity,
    runAction,
    selectedStage,
  ]);

  const handleDropAction = useCallback(
    async (dropAction, stage) => {
      if (!stage) {
        setErrorText('Drag a stage card first, then drop it on an action.');
        return;
      }

      setSelectedStage(stage);

      if (dropAction === 'run_stage') {
        await runAction('run_stage', { stage });
        return;
      }

      if (dropAction === 'approve_stage') {
        await runAction('review_stage', {
          stage,
          attempt: 'latest',
          data: { decision: 'approved', note: 'Approved via drag and drop.' },
        });
        return;
      }

      if (dropAction === 'request_changes') {
        const note = window.prompt('Add review note for requested changes:');
        if (!note || !note.trim()) {
          setErrorText('A note is required when requesting changes.');
          return;
        }
        await runAction('review_stage', {
          stage,
          attempt: 'latest',
          data: { decision: 'changes_requested', note: note.trim() },
        });
        return;
      }

      if (dropAction === 'advance_stage') {
        if (stage !== workspace?.task?.current_stage) {
          setErrorText(`Only current stage (${workspace?.task?.current_stage || '-'}) can advance the task.`);
          return;
        }
        await runAction('advance_stage');
      }
    },
    [runAction, workspace?.task?.current_stage],
  );

  const tabLabel = useMemo(() => {
    return {
      latest_output: 'Latest Output',
      attempts: 'Versions',
      feedback: 'Feedback',
      timeline: 'Timeline',
      raw_json: 'Raw JSON',
    };
  }, []);

  return (
    <section className="page workspace-page">
      <div className="page-head">
        <div>
          <h2>Task Workspace: {taskId}</h2>
          <div className="meta">Ticket action page | {nextStep?.title || 'Task state loading'}</div>
        </div>
        <div className="page-head-actions">
          <Link className="button-link" to="/tasks">Back to Tickets</Link>
          <button className="secondary" onClick={() => refreshAll().catch((err) => setErrorText(formatJson(err)))}>
            Refresh
          </button>
        </div>
      </div>

      <div className="workspace-layout">
        <StageRail
          stageCards={stageCards}
          selectedStage={selectedStage}
          onSelectStage={setSelectedStage}
          onDragStageStart={setDraggingStage}
          onDragStageEnd={() => setDraggingStage('')}
        />

        <main className="workspace-center panel-cut">
          <ActionDropBoard
            draggingStage={draggingStage}
            onDropAction={(dropAction, stage) =>
              handleDropAction(dropAction, stage).catch((err) => setErrorText(formatJson(err)))
            }
          />

          <div className="tab-row">
            {TABS.map((id) => (
              <button key={id} className={tab === id ? '' : 'secondary'} onClick={() => setTab(id)}>
                {tabLabel[id]}
              </button>
            ))}
          </div>

          {tab === 'latest_output' && <OutputPreview attempt={latestAttempt} />}

          {tab === 'attempts' && (
            <AttemptList
              attempts={attempts}
              selectedAttemptId={selectedAttempt?.attempt_id || null}
              onSelectAttempt={setSelectedAttempt}
            />
          )}

          {tab === 'feedback' && (
            <div className="feedback-panel">
              {feedback.length === 0 && <div className="empty-state">No feedback comments yet.</div>}
              {feedback.map((item) => (
                <article key={item.feedback_id} className="feedback-item">
                  <div className="feedback-row">
                    <strong>{item.author || 'reviewer'}</strong>
                    <span className={`pill ${item.severity === 'critical' ? 'warn' : item.severity === 'minor' ? 'ok' : 'running'}`}>
                      {item.severity === 'critical' ? 'high' : item.severity === 'minor' ? 'low' : 'normal'}
                    </span>
                  </div>
                  <div>{item.text}</div>
                  <div className="meta">{item.created_at}</div>
                </article>
              ))}
            </div>
          )}

          {tab === 'timeline' && <TimelineFeed timeline={timeline} />}

          {tab === 'raw_json' && <pre>{formatJson(workspace || {})}</pre>}

          <details className="advanced-panel">
            <summary>Developer Tools (Technical)</summary>
            <div className="advanced-grid">
              <label>
                Command
                <select value={advancedAction} onChange={(e) => setAdvancedAction(e.target.value)}>
                  <option value="bootstrap">bootstrap</option>
                  <option value="validate_stage">validate_stage</option>
                  <option value="run_stage">run_stage</option>
                  <option value="add_feedback">add_feedback</option>
                  <option value="review_stage">review_stage</option>
                  <option value="reopen_stage">reopen_stage</option>
                  <option value="advance_stage">advance_stage</option>
                </select>
              </label>
              <label>
                Version
                <input value={advancedAttempt} onChange={(e) => setAdvancedAttempt(e.target.value)} />
              </label>
              <label>
                Review decision
                <select value={advancedDecision} onChange={(e) => setAdvancedDecision(e.target.value)}>
                  <option value="approved">approved</option>
                  <option value="changes_requested">changes_requested</option>
                </select>
              </label>
              <label>
                Feedback priority
                <select value={advancedSeverity} onChange={(e) => setAdvancedSeverity(e.target.value)}>
                  <option value="minor">low</option>
                  <option value="major">normal</option>
                  <option value="critical">high</option>
                </select>
              </label>
              <label className="wide">
                Note (optional)
                <input value={advancedNote} onChange={(e) => setAdvancedNote(e.target.value)} />
              </label>
              <button onClick={() => handleAdvancedAction().catch((err) => setErrorText(formatJson(err)))}>Run</button>
            </div>
          </details>

          <pre>{responseText}</pre>
        </main>

        <ReviewPanel
          stageCard={stageCard}
          nextStep={nextStep}
          onAction={(action, payload) => runAction(action, payload).catch((err) => setErrorText(formatJson(err)))}
        />
      </div>

      {errorText && <pre>{errorText}</pre>}
    </section>
  );
}
