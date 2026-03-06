import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { DndContext, DragOverlay, PointerSensor, useDraggable, useDroppable, useSensor, useSensors } from '@dnd-kit/core';
import { SortableContext, verticalListSortingStrategy } from '@dnd-kit/sortable';

import { useAdaptivePoll } from '../hooks/useAdaptivePoll';
import { apiCommand, artifactUrl, dispatchTask, formatJson, readKanban, readTaskDetail } from '../lib/api';
import { generateTaskId } from '../lib/taskId';

const REQUIRED_INTAKE_FIELDS = [
  { key: 'title', label: 'Title' },
  { key: 'prompt', label: 'Prompt' },
  { key: 'brandSummary', label: 'Brand summary' },
  { key: 'targetAudience', label: 'Target audience' },
  { key: 'primaryGoal', label: 'Primary goal' },
  { key: 'toneProfile', label: 'Tone profile' },
  { key: 'differentiators', label: 'Differentiators' },
  { key: 'constraints', label: 'Constraints' },
];

const INTAKE_DEFAULTS = {
  brandSummary: '',
  targetAudience: '',
  primaryGoal: '',
  toneProfile: '',
  brandValues: '',
  differentiators: '',
  competitors: '',
  constraints: '',
  brandColors: '',
};

export default function AgentBoardPage({ onSyncState }) {
  const navigate = useNavigate();
  const { taskId } = useParams();

  const [kanban, setKanban] = useState({ columns: [], summary: {}, stage_order: [] });
  const [detail, setDetail] = useState(null);
  const [query, setQuery] = useState('');
  const [title, setTitle] = useState('');
  const [prompt, setPrompt] = useState('');
  const [reviewNote, setReviewNote] = useState('');
  const [errorText, setErrorText] = useState('');
  const [toasts, setToasts] = useState([]);
  const [activeDragTask, setActiveDragTask] = useState(null);
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [isTechnicalDialogOpen, setIsTechnicalDialogOpen] = useState(false);
  const [selectedNextStage, setSelectedNextStage] = useState('');
  const [isMovingStage, setIsMovingStage] = useState(false);

  const [createIntakeDraft, setCreateIntakeDraft] = useState({ ...INTAKE_DEFAULTS });
  const [drawerIntakeDraft, setDrawerIntakeDraft] = useState({ ...INTAKE_DEFAULTS });
  const [drawerDraftTaskId, setDrawerDraftTaskId] = useState('');
  const [lastPersistedIntakeSignature, setLastPersistedIntakeSignature] = useState('');
  const [lastIntakeSavedAt, setLastIntakeSavedAt] = useState('');

  const [isCreatingTask, setIsCreatingTask] = useState(false);
  const [isSavingIntake, setIsSavingIntake] = useState(false);

  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }));

  const removeToast = useCallback((id) => {
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const pushToast = useCallback(
    (tone, message) => {
      const id = `${Date.now()}-${Math.random().toString(16).slice(2, 8)}`;
      setToasts((prev) => [...prev, { id, tone, message }]);
      window.setTimeout(() => {
        removeToast(id);
      }, 3800);
    },
    [removeToast],
  );

  const publishError = useCallback(
    (error, fallback = 'Request failed.') => {
      const message = extractErrorMessage(error, fallback);
      setErrorText(message);
      pushToast('error', message);
    },
    [pushToast],
  );

  const kanbanSigRef = useRef('');
  const detailSigRef = useRef('');

  const refresh = useCallback(async () => {
    const board = await readKanban({ limit: 250 });
    const boardSig = JSON.stringify(board);
    if (boardSig !== kanbanSigRef.current) {
      kanbanSigRef.current = boardSig;
      setKanban(board);
    }

    if (taskId) {
      const taskDetail = await readTaskDetail(taskId, { limit: 250 });
      const detSig = JSON.stringify(taskDetail);
      if (detSig !== detailSigRef.current) {
        detailSigRef.current = detSig;
        setDetail(taskDetail);
      }
    } else {
      if (detailSigRef.current !== '') {
        detailSigRef.current = '';
        setDetail(null);
      }
    }
  }, [taskId]);

  useEffect(() => {
    refresh().catch((error) => {
      publishError(error, 'Could not load board data.');
    });
  }, [publishError, refresh]);

  useAdaptivePoll({
    enabled: true,
    run: refresh,
    getBaseInterval: () => 5000,
    deps: [taskId],
    onState: onSyncState,
  });

  useEffect(() => {
    const nextTaskId = detail?.task?.task_id || '';
    if (!nextTaskId || nextTaskId === drawerDraftTaskId) return;
    const hydrated = hydrateIntakeDraft(detail.task);
    const hydratedPayload = buildBrandQuestionnairePayload(
      hydrated,
      detail.task?.title || detail.task?.task_id,
    );
    setDrawerIntakeDraft(hydrated);
    setDrawerDraftTaskId(nextTaskId);
    setLastPersistedIntakeSignature(JSON.stringify(hydratedPayload));
    setLastIntakeSavedAt('');
  }, [detail?.task, drawerDraftTaskId]);

  useEffect(() => {
    if (!taskId && !isCreateModalOpen) return undefined;
    const onKeyDown = (event) => {
      if (event.key !== 'Escape') return;
      if (isTechnicalDialogOpen) {
        setIsTechnicalDialogOpen(false);
        return;
      }
      if (taskId) {
        navigate('/');
        return;
      }
      setIsCreateModalOpen(false);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isCreateModalOpen, isTechnicalDialogOpen, navigate, taskId]);

  useEffect(() => {
    if (!taskId && !isCreateModalOpen) return undefined;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      document.body.style.overflow = prevOverflow;
    };
  }, [isCreateModalOpen, taskId]);

  useEffect(() => {
    if (taskId) return;
    setIsTechnicalDialogOpen(false);
  }, [taskId]);

  useEffect(() => {
    if (taskId) return;
    setDrawerDraftTaskId('');
    setLastPersistedIntakeSignature('');
    setLastIntakeSavedAt('');
    setIsSavingIntake(false);
  }, [taskId]);

  const filteredColumns = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return kanban.columns || [];
    return (kanban.columns || []).map((column) => ({
      ...column,
      tasks: (column.tasks || []).filter((task) => {
        return (
          String(task.task_id || '').toLowerCase().includes(q) ||
          String(task.title || '').toLowerCase().includes(q) ||
          String(task.task_prompt || '').toLowerCase().includes(q)
        );
      }),
    }));
  }, [kanban.columns, query]);

  const createValidation = useMemo(() => {
    const missing = [];
    if (!String(title || '').trim()) missing.push('Title');
    if (!String(prompt || '').trim()) missing.push('Prompt');
    if (!String(createIntakeDraft.brandSummary || '').trim()) missing.push('Brand summary');
    if (!String(createIntakeDraft.targetAudience || '').trim()) missing.push('Target audience');
    if (!String(createIntakeDraft.primaryGoal || '').trim()) missing.push('Primary goal');
    if (parseListInput(createIntakeDraft.toneProfile).length === 0) missing.push('Tone profile');
    if (parseListInput(createIntakeDraft.differentiators).length === 0) missing.push('Differentiators');
    if (parseListInput(createIntakeDraft.constraints).length === 0) missing.push('Constraints');
    return {
      isValid: missing.length === 0,
      missing,
    };
  }, [createIntakeDraft, prompt, title]);

  const createTask = useCallback(async () => {
    if (!createValidation.isValid) {
      publishError({ message: `Missing required fields: ${createValidation.missing.join(', ')}` });
      return;
    }
    const taskPrompt = prompt.trim();

    setIsCreatingTask(true);
    setErrorText('');

    try {
      const cleanTitle = (title || 'Untitled task').trim();
      let createdTaskId = '';
      let created = false;

      const brandAnswers = buildBrandQuestionnairePayload(createIntakeDraft, cleanTitle);

      for (let attempt = 0; attempt < 3; attempt += 1) {
        const nextId = generateTaskId(cleanTitle);
        const result = await apiCommand('create_task', {
          taskId: nextId,
          data: {
            title: cleanTitle,
            task_prompt: taskPrompt,
            initial_context: {
              target_duration_sec: 30,
              creative_intent: 'performance ad',
              campaign_goal: 'signups',
            },
            brand_questionnaire_answers: brandAnswers,
          },
        });
        if (result.created !== false) {
          createdTaskId = nextId;
          created = true;
          break;
        }
      }

      if (!created) throw new Error('Could not generate a unique task id. Please retry.');

      setTitle('');
      setPrompt('');
      setCreateIntakeDraft({ ...INTAKE_DEFAULTS });
      setErrorText('');
      setIsCreateModalOpen(false);
      pushToast('success', `Created task ${createdTaskId}`);
      navigate(`/tasks/${createdTaskId}`);
      await refresh();
    } catch (error) {
      publishError(error, 'Failed to create task.');
    } finally {
      setIsCreatingTask(false);
    }
  }, [createIntakeDraft, createValidation, navigate, prompt, publishError, pushToast, refresh, title]);

  const handleDrawerIntakeChange = useCallback((updater) => {
    setDrawerIntakeDraft((prev) => (typeof updater === 'function' ? updater(prev) : updater));
  }, []);

  const handleDragEnd = useCallback(
    async ({ active, over }) => {
      setActiveDragTask(null);
      if (!over) return;
      const draggedTaskId = active?.data?.current?.taskId;
      const targetStage = String(over.id || '').replace('stage:', '');
      if (!draggedTaskId || !targetStage) return;

      setErrorText('');
      try {
        await dispatchTask(draggedTaskId, targetStage, { run: true, reason: 'drag_drop' });
        await refresh();
        pushToast('success', `Moved ${draggedTaskId} to ${targetStage} and ran it.`);
      } catch (error) {
        publishError(error, `Could not move ${draggedTaskId} to ${targetStage}.`);
      }
    },
    [publishError, pushToast, refresh],
  );

  const handleDragStart = useCallback(
    ({ active }) => {
      const draggedTaskId = active?.data?.current?.taskId;
      if (!draggedTaskId) {
        setActiveDragTask(null);
        return;
      }
      const allTasks = (kanban.columns || []).flatMap((column) => column.tasks || []);
      const draggedTask = allTasks.find((item) => item.task_id === draggedTaskId) || null;
      setActiveDragTask(draggedTask);
    },
    [kanban.columns],
  );

  const runStage = useCallback(
    async (stage) => {
      if (!taskId || !stage) return;
      setErrorText('');
      try {
        await apiCommand('run_stage', { taskId, stage });
        await refresh();
        pushToast('success', `Ran ${stage}.`);
      } catch (error) {
        publishError(error, `Could not run ${stage}.`);
      }
    },
    [publishError, pushToast, refresh, taskId],
  );

  const approveCurrent = useCallback(async () => {
    const stage = detail?.review_state?.stage;
    if (!taskId || !stage) return;

    setErrorText('');
    try {
      await apiCommand('review_stage', {
        taskId,
        stage,
        attempt: 'latest',
        data: { decision: 'approved', note: 'Approved from task drawer.' },
      });
      await refresh();
      pushToast('success', `Approved ${stage}.`);
    } catch (error) {
      publishError(error, `Could not approve ${stage}.`);
    }
  }, [detail?.review_state?.stage, publishError, pushToast, refresh, taskId]);

  const requestChangesCurrent = useCallback(async () => {
    const stage = detail?.review_state?.stage;
    if (!taskId || !stage) return;
    if (!reviewNote.trim()) {
      publishError({ message: 'A review note is required when requesting changes.' });
      return;
    }

    setErrorText('');
    try {
      await apiCommand('review_stage', {
        taskId,
        stage,
        attempt: 'latest',
        data: { decision: 'changes_requested', note: reviewNote.trim() },
      });
      setReviewNote('');
      await refresh();
      pushToast('success', `Requested changes on ${stage}.`);
    } catch (error) {
      publishError(error, `Could not request changes on ${stage}.`);
    }
  }, [detail?.review_state?.stage, publishError, pushToast, refresh, reviewNote, taskId]);

  const advanceTask = useCallback(async () => {
    if (!taskId) return;
    setErrorText('');
    try {
      await apiCommand('advance_stage', { taskId });
      await refresh();
      pushToast('success', 'Advanced task to next stage.');
    } catch (error) {
      publishError(error, 'Could not advance task.');
    }
  }, [publishError, pushToast, refresh, taskId]);

  const summary = kanban.summary || {};
  const reviewState = detail?.review_state || {};
  const blockers = detail?.overview?.blockers || {};
  const outputsByStage = detail?.outputs_by_stage || [];
  const stageDisplayMap = useMemo(() => {
    const map = {};
    (kanban.columns || []).forEach((column) => {
      map[column.stage] = column.display_name || column.stage;
    });
    outputsByStage.forEach((stageBlock) => {
      if (!map[stageBlock.stage]) map[stageBlock.stage] = stageBlock.display_name || stageBlock.stage;
    });
    return map;
  }, [kanban.columns, outputsByStage]);
  const nextStageOptions = useMemo(() => {
    const currentStage = detail?.task?.current_stage || '';
    if (!currentStage) return [];
    const rawOrder = (kanban.stage_order || []).filter(Boolean);
    const order = rawOrder.length > 0 ? rawOrder : outputsByStage.map((item) => item.stage).filter(Boolean);
    if (order.length === 0) return [];
    const currentIndex = order.indexOf(currentStage);
    const nextStages = currentIndex >= 0 ? order.slice(currentIndex + 1) : order.filter((stage) => stage !== currentStage);
    return nextStages.map((stage) => ({
      stage,
      label: stageDisplayMap[stage] || stage,
    }));
  }, [detail?.task?.current_stage, kanban.stage_order, outputsByStage, stageDisplayMap]);

  useEffect(() => {
    if (nextStageOptions.length === 0) {
      setSelectedNextStage('');
      return;
    }
    setSelectedNextStage((prev) => {
      if (nextStageOptions.some((option) => option.stage === prev)) return prev;
      return nextStageOptions[0].stage;
    });
  }, [nextStageOptions, taskId]);
  const stageProgress = useMemo(() => {
    const total = outputsByStage.length;
    if (total === 0) return { total: 0, approved: 0, percent: 0 };
    const approved = outputsByStage.filter(
      (item) => item.latest_execution_status === 'succeeded' && item.latest_review_status === 'approved',
    ).length;
    return { total, approved, percent: Math.round((approved / total) * 100) };
  }, [outputsByStage]);
  const workflowFeed = useMemo(() => {
    if (!detail) return [];
    return buildWorkflowFeed(detail);
  }, [detail]);
  const currentStage = detail?.task?.current_stage || '';
  const currentStageLabel = stageDisplayMap[currentStage] || currentStage || '-';
  const allowedActions = reviewState.allowed_actions || [];
  const canRunCurrent = allowedActions.includes('run_stage');
  const canApproveCurrent = allowedActions.includes('approve_stage');
  const canRequestChangesCurrent = allowedActions.includes('request_changes');
  const canAdvanceCurrent = allowedActions.includes('advance_stage');
  const missingBlockers = blockers.missing_prerequisites || [];
  const runningBlockers = blockers.running_prerequisites || [];
  const hasBlockers = missingBlockers.length > 0 || runningBlockers.length > 0;
  const timelinePanelClass = [
    'timeline-actions-panel',
    hasBlockers ? 'blocked' : '',
    reviewState.latest_execution_status === 'running' ? 'running' : '',
    canAdvanceCurrent ? 'ready' : '',
  ]
    .filter(Boolean)
    .join(' ');
  const drawerIntakeSignature = useMemo(() => {
    if (!detail?.task) return '';
    const payload = buildBrandQuestionnairePayload(
      drawerIntakeDraft,
      detail.task.title || detail.task.task_id,
    );
    return JSON.stringify(payload);
  }, [detail?.task, drawerIntakeDraft]);
  const hasUnsavedIntakeChanges = Boolean(
    drawerDraftTaskId && drawerIntakeSignature && drawerIntakeSignature !== lastPersistedIntakeSignature,
  );

  useEffect(() => {
    if (!taskId || !detail?.task) return undefined;
    if (detail.task.task_id !== drawerDraftTaskId) return undefined;
    if (!hasUnsavedIntakeChanges) return undefined;

    const timerId = window.setTimeout(async () => {
      setIsSavingIntake(true);
      setErrorText('');
      try {
        const payload = JSON.parse(drawerIntakeSignature);
        await apiCommand('update_task', {
          taskId,
          data: {
            brand_questionnaire_answers: payload,
          },
        });
        setLastPersistedIntakeSignature(drawerIntakeSignature);
        setLastIntakeSavedAt(new Date().toISOString());
        await refresh();
      } catch (error) {
        publishError(error, 'Failed to save brand intake answers.');
      } finally {
        setIsSavingIntake(false);
      }
    }, 700);

    return () => window.clearTimeout(timerId);
  }, [
    detail?.task,
    drawerDraftTaskId,
    drawerIntakeSignature,
    hasUnsavedIntakeChanges,
    lastPersistedIntakeSignature,
    publishError,
    refresh,
    taskId,
  ]);

  const moveToSelectedStage = useCallback(async () => {
    if (!taskId || !selectedNextStage) return;
    setIsMovingStage(true);
    setErrorText('');
    try {
      await dispatchTask(taskId, selectedNextStage, { run: true, reason: 'manual_top_cta' });
      await refresh();
      pushToast('success', `Moved ${taskId} to ${selectedNextStage} and ran it.`);
    } catch (error) {
      publishError(error, `Could not move ${taskId} to ${selectedNextStage}.`);
    } finally {
      setIsMovingStage(false);
    }
  }, [publishError, pushToast, refresh, selectedNextStage, taskId]);

  return (
    <section className="page board-page">
      <div className="page-head">
        <div>
          <h2>Agent Task Board</h2>
          <div className="meta">Each column is an agent. Drag task cards to dispatch and run.</div>
        </div>
        <div className="page-head-actions">
          <button
            className="secondary"
            onClick={() =>
              refresh().catch((error) => {
                publishError(error, 'Could not refresh board data.');
              })
            }
          >
            Refresh
          </button>
        </div>
      </div>

      {errorText && <div className="alert-banner error">{errorText}</div>}

      <div className="kpi-grid">
        <article className="kpi-card">
          <div className="meta">Active</div>
          <div className="kpi-value">{summary.active || 0}</div>
        </article>
        <article className="kpi-card">
          <div className="meta">Running</div>
          <div className="kpi-value">{summary.running || 0}</div>
        </article>
        <article className="kpi-card">
          <div className="meta">In Review</div>
          <div className="kpi-value">{summary.in_review || 0}</div>
        </article>
      </div>

      <section className="create-task-panel">
        <div className="panel-title-row">
          <h3>Create Task</h3>
          <div className="create-toolbar">
            <button className="secondary" onClick={() => setIsCreateModalOpen(true)}>
              New Task
            </button>
          </div>
        </div>
        <div className="create-task-layout">
          <div className="meta">Tasks start directly at `social_researcher`. Intake answers are required at creation.</div>
          <label>
            Search Cards
            <input placeholder="Search id, title, prompt" value={query} onChange={(event) => setQuery(event.target.value)} />
          </label>
        </div>
      </section>

      <DndContext sensors={sensors} onDragStart={handleDragStart} onDragEnd={handleDragEnd} onDragCancel={() => setActiveDragTask(null)}>
        <div className="kanban-wrap">
          {filteredColumns.map((column) => (
            <AgentColumn
              key={column.stage}
              stage={column.stage}
              displayName={column.display_name}
              tasks={column.tasks || []}
              onOpenTask={(nextTaskId) => navigate(`/tasks/${nextTaskId}`)}
            />
          ))}
        </div>
        <DragOverlay>
          {activeDragTask ? (
            <article className="drag-overlay-card">
              <strong>{activeDragTask.title || 'Untitled task'}</strong>
              <div className="meta">{activeDragTask.task_id}</div>
              <div className="task-ticket-prompt">{String(activeDragTask.task_prompt || '').slice(0, 130)}</div>
              <div className="meta">{activeDragTask.activity_label || '-'}</div>
            </article>
          ) : null}
        </DragOverlay>
      </DndContext>

      {isCreateModalOpen && (
        <div
          className="create-modal-overlay"
          role="presentation"
          onClick={(event) => {
            if (event.target === event.currentTarget && !isCreatingTask) {
              setIsCreateModalOpen(false);
            }
          }}
        >
          <aside className="create-modal" role="dialog" aria-modal="true" aria-label="Create task">
            <div className="create-modal-head">
              <div>
                <h3>New Task</h3>
                <div className="meta">Complete required fields to create a task.</div>
              </div>
              <button
                className="secondary"
                disabled={isCreatingTask}
                onClick={() => {
                  setIsCreateModalOpen(false);
                }}
              >
                Close
              </button>
            </div>
            <div className="create-grid">
              <label>
                Title
                <input
                  placeholder="Spring launch storyboard"
                  value={title}
                  onChange={(event) => setTitle(event.target.value)}
                />
              </label>
              <label className="wide">
                Prompt
                <textarea
                  placeholder="Create a short product video focused on conversions and clear CTA."
                  rows={3}
                  value={prompt}
                  onChange={(event) => setPrompt(event.target.value)}
                  onKeyDown={(event) => {
                    if ((event.metaKey || event.ctrlKey) && event.key === 'Enter') {
                      event.preventDefault();
                      createTask().catch((error) => {
                        publishError(error, 'Failed to create task.');
                      });
                    }
                  }}
                />
                <span className="meta">Tip: press Cmd/Ctrl + Enter to create a task.</span>
              </label>
            </div>
            <div className="required-note">
              Required: {REQUIRED_INTAKE_FIELDS.map((item) => item.label).join(', ')}
            </div>
            {!createValidation.isValid && (
              <ul className="validation-list">
                {createValidation.missing.map((field) => (
                  <li key={field}>{field} is required.</li>
                ))}
              </ul>
            )}
            <IntakeFields draft={createIntakeDraft} onChange={setCreateIntakeDraft} />
            <div className="create-actions">
              <button
                disabled={isCreatingTask || !createValidation.isValid}
                onClick={() =>
                  createTask().catch((error) => {
                    publishError(error, 'Failed to create task.');
                  })
                }
              >
                {isCreatingTask ? 'Creating...' : 'Create Task'}
              </button>
            </div>
          </aside>
        </div>
      )}

      {taskId && (
        <div
          className="task-modal-overlay"
          role="presentation"
          onClick={(event) => {
            if (event.target === event.currentTarget) navigate('/');
          }}
        >
          <aside className="task-drawer" role="dialog" aria-modal="true" aria-label="Task details">
          {detail ? (
            <>
              <div className="drawer-head">
                <div className="drawer-head-info">
                  <h3>{detail.task?.title || detail.task?.task_id || taskId}</h3>
                  <div className="meta">{detail.task?.task_id} | current: {detail.task?.current_stage || '-'}</div>
                  <div className="drawer-top-cta">
                    <span className="pill idle stage-pill">Current: {currentStageLabel}</span>
                    <button className="secondary" onClick={advanceTask}>
                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" style={{marginRight:'0.35rem',verticalAlign:'middle'}}><polyline points="13 17 18 12 13 7"/><polyline points="6 17 11 12 6 7"/></svg>
                      Advance Task
                    </button>
                    <div className="next-agent-controls">
                      <select
                        aria-label="Select next agent"
                        value={selectedNextStage}
                        onChange={(event) => setSelectedNextStage(event.target.value)}
                        disabled={isMovingStage || nextStageOptions.length === 0}
                      >
                        {nextStageOptions.length === 0 && <option value="">No next stages</option>}
                        {nextStageOptions.map((option) => (
                          <option key={option.stage} value={option.stage}>
                            {option.label}
                          </option>
                        ))}
                      </select>
                      <button
                        className="secondary"
                        disabled={!selectedNextStage || isMovingStage}
                        onClick={() =>
                          moveToSelectedStage().catch((error) => {
                            publishError(error, 'Could not move task.');
                          })
                        }
                      >
                        {isMovingStage ? 'Moving...' : <><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" style={{marginRight:'0.3rem',verticalAlign:'middle'}}><polygon points="5 3 19 12 5 21 5 3"/></svg>Move + Run</>}
                      </button>
                    </div>
                  </div>
                </div>
                <div className="drawer-head-actions">
                  <details className="context-menu">
                    <summary className="secondary context-menu-trigger" aria-label="Task menu">
                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" style={{verticalAlign:'middle'}}><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/><circle cx="5" cy="12" r="1"/></svg>
                      <span className="btn-label">More</span>
                    </summary>
                    <div className="context-menu-list" role="menu" aria-label="Task actions">
                      <button
                        type="button"
                        role="menuitem"
                        onClick={(event) => {
                          setIsTechnicalDialogOpen(true);
                          const detailsNode = event.currentTarget.closest('details');
                          if (detailsNode) detailsNode.removeAttribute('open');
                        }}
                      >
                        View technical JSON
                      </button>
                    </div>
                  </details>
                  <button className="secondary" onClick={() => navigate('/')}>
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" style={{verticalAlign:'middle'}}><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
                    <span className="btn-label">Close</span>
                  </button>
                </div>
              </div>

              <div className="drawer-prompt">{detail.task?.task_prompt || '-'}</div>

              <div className="drawer-section">
                  <article className="drawer-card">
                    <div className="workflow-head">
                      <div>
                        <div className="meta">Live Workflow</div>
                        <div>{detail.overview?.current_step?.title || '-'}</div>
                        <div className="meta">{detail.overview?.current_step?.detail || '-'}</div>
                      </div>
                      <div className="workflow-progress-wrap">
                        <div className="meta">
                          {stageProgress.approved}/{stageProgress.total} approved
                        </div>
                        <div className="workflow-progress-track" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={stageProgress.percent}>
                          <div className="workflow-progress-fill" style={{ width: `${stageProgress.percent}%` }} />
                        </div>
                      </div>
                    </div>
                    <div className="workflow-stage-grid">
                      {outputsByStage.map((stageBlock) => {
                        const visualState = stageVisualState(stageBlock, detail.task?.current_stage);
                        return (
                          <article key={stageBlock.stage} className={`workflow-stage-card ${visualState}`}>
                            <div className="workflow-stage-top">
                              <strong>{stageBlock.display_name}</strong>
                              {visualState === 'running' && <span className="stage-loader" aria-label={`${stageBlock.display_name} in progress`} />}
                            </div>
                            <div className="meta">{stageStatusLabel(stageBlock, detail.task?.current_stage)}</div>
                          </article>
                        );
                      })}
                    </div>
                  </article>

                  <article className="drawer-card">
                    <div className="attempt-row">
                      <div className="meta">Activity + Outputs</div>
                      <span className="meta">
                        {reviewState.latest_execution_status === 'running' && <span className="live-dot" aria-hidden="true" />}
                        {workflowFeed.length} updates
                      </span>
                    </div>
                    <div className={timelinePanelClass}>
                      <div className="meta">Next Step</div>
                      <div>{detail.overview?.current_step?.title || '-'}</div>
                      <div className="meta">{detail.overview?.current_step?.detail || '-'}</div>
                      <div className="meta">
                        Status: {reviewState.latest_execution_status || '-'} / {reviewState.latest_review_status || '-'}
                      </div>
                      {hasBlockers && (
                        <div className="alert-banner warn compact">
                          {missingBlockers.length > 0 && (
                            <div>Blocked by missing prerequisites: {missingBlockers.join(', ')}</div>
                          )}
                          {runningBlockers.length > 0 && (
                            <div>Waiting on running prerequisites: {runningBlockers.join(', ')}</div>
                          )}
                        </div>
                      )}
                      <div className="review-actions">
                        {canRunCurrent && (
                          <button className="secondary" onClick={() => runStage(reviewState.stage || currentStage)}>
                            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" style={{marginRight:'0.3rem',verticalAlign:'middle'}}><polygon points="5 3 19 12 5 21 5 3"/></svg>
                            Run Current Stage
                          </button>
                        )}
                        {canApproveCurrent && (
                          <button className="secondary" onClick={approveCurrent}>
                            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" style={{marginRight:'0.3rem',verticalAlign:'middle'}}><polyline points="20 6 9 17 4 12"/></svg>
                            Approve Current Stage
                          </button>
                        )}
                        {canAdvanceCurrent && (
                          <button className="secondary" onClick={advanceTask}>
                            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" style={{marginRight:'0.3rem',verticalAlign:'middle'}}><polyline points="13 17 18 12 13 7"/><polyline points="6 17 11 12 6 7"/></svg>
                            Advance Task
                          </button>
                        )}
                        {!canRunCurrent && !canApproveCurrent && !canAdvanceCurrent && (
                          <span className="meta">No direct action available right now. Follow the next step above.</span>
                        )}
                      </div>
                      {canRequestChangesCurrent && (
                        <>
                          <label>
                            Request changes note
                            <textarea
                              value={reviewNote}
                              placeholder="Explain what needs to change in this iteration"
                              onChange={(event) => setReviewNote(event.target.value)}
                            />
                          </label>
                          <button className="danger" onClick={requestChangesCurrent} disabled={!reviewNote.trim()}>
                            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" style={{marginRight:'0.3rem',verticalAlign:'middle'}}><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>
                            Request Changes
                          </button>
                        </>
                      )}
                    </div>
                    <div className="workflow-feed">
                      {workflowFeed.length === 0 && <div className="empty-state">No activity yet for this task.</div>}
                      {workflowFeed.map((item, index) => (
                        <article
                          key={item.id}
                          className={`workflow-item ${item.kind} ${item.kind === 'attempt' ? `tone-${statusToPill(item.attempt.execution_status, item.attempt.review_status)}` : ''}`}
                          style={{ '--stagger': `${Math.min(index, 10) * 34}ms` }}
                        >
                          {item.kind === 'event' ? (
                            <>
                              <div className="attempt-row">
                                <strong>{friendlyEventTitle(item.event)}</strong>
                                <span className="meta">{formatStamp(item.timestamp)}</span>
                              </div>
                              <div className="meta">
                                {item.event.stage || '-'} {item.event.attempt_id ? `| ${item.event.attempt_id}` : ''}
                              </div>
                              {item.event.payload && (
                                <details className="json-details">
                                  <summary>Event details</summary>
                                  <pre>{formatJson(item.event.payload)}</pre>
                                </details>
                              )}
                            </>
                          ) : (
                            <>
                              <div className="attempt-row">
                                <strong>{item.stageDisplay} · Iteration {item.attempt.attempt_no || '?'}</strong>
                                <span className={`pill ${statusToPill(item.attempt.execution_status, item.attempt.review_status)}`}>
                                  {item.attempt.execution_status || '-'} / {item.attempt.review_status || '-'}
                                </span>
                              </div>
                              <div className="meta">{formatStamp(item.timestamp)}</div>
                              <div className="review-actions">
                                <button className="secondary" onClick={() => runStage(item.stage)}>
                                  <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" style={{marginRight:'0.3rem',verticalAlign:'middle'}}><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
                                  Re-run Agent
                                </button>
                              </div>
                              <div className="artifact-grid">
                                {(item.attempt.artifact_refs || []).map((refItem) => (
                                  <ArtifactCard key={`${item.attempt.attempt_id}:${refItem.relative_path}:${refItem.field}`} refItem={refItem} />
                                ))}
                                {(item.attempt.artifact_refs || []).length === 0 && (
                                  <div className="empty-state">No artifacts attached for this iteration.</div>
                                )}
                              </div>
                              <details className="json-details">
                                <summary>Output JSON</summary>
                                <pre>{formatJson(item.attempt.parsed_output || {})}</pre>
                              </details>
                            </>
                          )}
                        </article>
                      ))}
                    </div>
                  </article>

                  <article className="drawer-card">
                    <div className="meta">Brand Intake Questionnaire</div>
                    <div className="meta">
                      {isSavingIntake
                        ? 'Saving changes...'
                        : hasUnsavedIntakeChanges
                          ? 'Unsaved changes'
                          : lastIntakeSavedAt
                            ? `Saved: ${formatStamp(lastIntakeSavedAt)}`
                            : 'Auto-save enabled'}
                    </div>
                    <IntakeFields draft={drawerIntakeDraft} onChange={handleDrawerIntakeChange} />
                  </article>
              </div>

            </>
          ) : (
            <div className="drawer-section">
              <div className="drawer-head">
                <div className="drawer-head-info">
                  <h3>{taskId}</h3>
                  <div className="meta">Loading task details...</div>
                </div>
                <button className="secondary" onClick={() => navigate('/')}>
                  Close
                </button>
              </div>
              <article className="drawer-card">
                <div className="meta">Fetching latest task state and outputs.</div>
              </article>
            </div>
          )}
          </aside>
        </div>
      )}

      {taskId && isTechnicalDialogOpen && detail && (
        <div
          className="technical-modal-overlay"
          role="presentation"
          onClick={(event) => {
            if (event.target === event.currentTarget) setIsTechnicalDialogOpen(false);
          }}
        >
          <section className="technical-modal" role="dialog" aria-modal="true" aria-label="Technical data">
            <div className="attempt-row">
              <strong>Technical Task Data</strong>
              <button className="secondary" onClick={() => setIsTechnicalDialogOpen(false)}>
                Close
              </button>
            </div>
            <pre>{formatJson(detail)}</pre>
          </section>
        </div>
      )}

      <div className="toast-stack" aria-live="polite" aria-atomic="true">
        {toasts.map((toast) => (
          <article key={toast.id} className={`toast ${toast.tone}`}>
            <div>{toast.message}</div>
            <button className="toast-close" onClick={() => removeToast(toast.id)} aria-label="Dismiss notification">
              ×
            </button>
          </article>
        ))}
      </div>
    </section>
  );
}

function AgentColumn({ stage, displayName, tasks, onOpenTask }) {
  const { setNodeRef, isOver } = useDroppable({ id: `stage:${stage}` });

  return (
    <section ref={setNodeRef} className={`agent-column ${isOver ? 'over' : ''}`}>
      <div className="agent-column-head">
        <h3>{displayName}</h3>
        <span className="pill idle">{tasks.length}</span>
      </div>
      <SortableContext items={tasks.map((task) => `task:${task.task_id}`)} strategy={verticalListSortingStrategy}>
        <div className="agent-column-list">
          {tasks.map((task) => (
            <DraggableTaskCard key={task.task_id} task={task} stage={stage} onOpenTask={onOpenTask} />
          ))}
          {tasks.length === 0 && <div className="empty-state">No tasks in this agent.</div>}
        </div>
      </SortableContext>
    </section>
  );
}

function DraggableTaskCard({ task, stage, onOpenTask }) {
  const { attributes, listeners, setNodeRef, transform, isDragging } = useDraggable({
    id: `task:${task.task_id}`,
    data: {
      taskId: task.task_id,
      stage,
    },
  });

  const style = {
    transform: transform ? `translate3d(${transform.x}px, ${transform.y}px, 0)` : undefined,
    opacity: isDragging ? 0.5 : 1,
  };

  return (
    <article ref={setNodeRef} style={style} className="task-ticket">
      <div className="task-ticket-body">
        <button type="button" className="task-ticket-open" onClick={() => onOpenTask(task.task_id)}>
          <strong>{task.title || 'Untitled task'}</strong>
          <div className="meta">{task.task_id}</div>
          <div className="task-ticket-prompt">{String(task.task_prompt || '').slice(0, 130)}</div>
          <div className="meta">{task.activity_label || '-'}</div>
          <div className="meta">Updated: {formatStamp(task.updated_at)}</div>
        </button>
        <button
          type="button"
          className="task-ticket-drag"
          aria-label={`Drag task ${task.task_id} from ${stage}`}
          title="Drag to another agent"
          {...listeners}
          {...attributes}
        >
          ⋮⋮
        </button>
      </div>
    </article>
  );
}

function ArtifactCard({ refItem }) {
  const src = artifactUrl(refItem.relative_path);
  return (
    <article className="artifact-card">
      <div className="meta">{refItem.media_type || 'file'}</div>
      <div className="artifact-name">{refItem.relative_path}</div>
      {refItem.media_type === 'video' && <video src={src} controls className="artifact-media" />}
      {refItem.media_type === 'image' && <img src={src} alt={refItem.relative_path} className="artifact-media" />}
      {refItem.media_type === 'audio' && <audio src={src} controls className="artifact-audio" />}
      {!['video', 'image', 'audio'].includes(refItem.media_type) && (
        <a href={src} target="_blank" rel="noreferrer" className="artifact-link">
          Open file
        </a>
      )}
    </article>
  );
}

function IntakeFields({ draft, onChange }) {
  const setField = (key, value) => {
    onChange((prev) => ({ ...prev, [key]: value }));
  };

  return (
    <div className="intake-grid">
      <label>
        Brand summary
        <input value={draft.brandSummary} onChange={(event) => setField('brandSummary', event.target.value)} />
      </label>
      <label>
        Target audience
        <input value={draft.targetAudience} onChange={(event) => setField('targetAudience', event.target.value)} />
      </label>
      <label>
        Primary goal
        <input value={draft.primaryGoal} onChange={(event) => setField('primaryGoal', event.target.value)} />
      </label>
      <label>
        Tone profile (comma/new line)
        <input value={draft.toneProfile} onChange={(event) => setField('toneProfile', event.target.value)} />
      </label>
      <label>
        Brand values (comma/new line)
        <input value={draft.brandValues} onChange={(event) => setField('brandValues', event.target.value)} />
      </label>
      <label>
        Differentiators (comma/new line)
        <input value={draft.differentiators} onChange={(event) => setField('differentiators', event.target.value)} />
      </label>
      <label>
        Competitors (comma/new line)
        <input value={draft.competitors} onChange={(event) => setField('competitors', event.target.value)} />
      </label>
      <label>
        Constraints (comma/new line)
        <input value={draft.constraints} onChange={(event) => setField('constraints', event.target.value)} />
      </label>
      <label className="wide">
        Brand colors (comma/new line, e.g. #1D4ED8 Royal Blue)
        <input value={draft.brandColors} onChange={(event) => setField('brandColors', event.target.value)} />
      </label>
    </div>
  );
}

function buildBrandQuestionnairePayload(draft, fallbackBrandName) {
  return {
    brand_name: String(fallbackBrandName || '').trim() || 'Brand',
    brand_summary: String(draft.brandSummary || '').trim(),
    target_audience: String(draft.targetAudience || '').trim(),
    primary_goal: String(draft.primaryGoal || '').trim(),
    tone_profile: parseListInput(draft.toneProfile),
    brand_values: parseListInput(draft.brandValues),
    differentiators: parseListInput(draft.differentiators),
    competitors: parseListInput(draft.competitors),
    constraints: parseListInput(draft.constraints),
    brand_colors_hex_and_names: parseListInput(draft.brandColors),
  };
}

function hydrateIntakeDraft(task) {
  const answers = task?.brand_questionnaire_answers || {};
  return {
    brandSummary: String(answers.brand_summary || ''),
    targetAudience: String(answers.target_audience || ''),
    primaryGoal: String(answers.primary_goal || ''),
    toneProfile: stringifyListInput(answers.tone_profile),
    brandValues: stringifyListInput(answers.brand_values),
    differentiators: stringifyListInput(answers.differentiators),
    competitors: stringifyListInput(answers.competitors),
    constraints: stringifyListInput(answers.constraints),
    brandColors: stringifyListInput(answers.brand_colors_hex_and_names),
  };
}

function parseListInput(value) {
  return String(value || '')
    .split(/[,\n]/g)
    .map((item) => item.trim())
    .filter(Boolean);
}

function stringifyListInput(value) {
  if (!Array.isArray(value)) return '';
  return value.join(', ');
}

function extractErrorMessage(error, fallback = 'Request failed.') {
  if (!error) return fallback;
  if (typeof error === 'string') return error;
  if (error.message && typeof error.message === 'string') return error.message;
  if (error.detail?.message && typeof error.detail.message === 'string') return error.detail.message;
  if (error.code && error.message) return `${error.code}: ${error.message}`;
  try {
    return JSON.stringify(error);
  } catch {
    return fallback;
  }
}

function statusToPill(executionStatus, reviewStatus) {
  if (executionStatus === 'failed') return 'warn';
  if (executionStatus === 'running') return 'running';
  if (executionStatus === 'succeeded' && reviewStatus === 'approved') return 'ok';
  if (reviewStatus === 'changes_requested') return 'warn';
  if (executionStatus === 'succeeded') return 'running';
  return 'idle';
}

function stageVisualState(stageBlock, currentStage) {
  const isCurrent = stageBlock.stage === currentStage;
  if (stageBlock.latest_execution_status === 'running') return 'running';
  if (stageBlock.latest_execution_status === 'succeeded' && stageBlock.latest_review_status === 'approved') return 'done';
  if (stageBlock.latest_execution_status === 'failed' || stageBlock.latest_review_status === 'changes_requested') return 'attention';
  if (stageBlock.latest_execution_status === 'succeeded') return 'review';
  if (isCurrent) return 'active';
  return 'idle';
}

function stageStatusLabel(stageBlock, currentStage) {
  const state = stageVisualState(stageBlock, currentStage);
  if (state === 'running') return 'In progress';
  if (state === 'done') return 'Approved';
  if (state === 'attention') return 'Needs attention';
  if (state === 'review') return 'Waiting for review';
  if (state === 'active') return 'Ready to run';
  return 'Not started';
}

function buildWorkflowFeed(detail) {
  const eventItems = (detail.activity || []).map((event, index) => ({
    kind: 'event',
    id: `event:${event.event_id || `${event.event_type}:${event.created_at}:${event.attempt_id || 'none'}:${index}`}`,
    timestamp: event.created_at || '',
    event,
  }));
  const attemptItems = (detail.outputs_by_stage || []).flatMap((stageBlock) =>
    (stageBlock.attempts || []).map((attempt, index) => ({
      kind: 'attempt',
      id: `attempt:${attempt.attempt_id || `${stageBlock.stage}:${attempt.attempt_no || index}:${attempt.started_at || 'na'}`}`,
      timestamp: attempt.finished_at || attempt.started_at || '',
      stage: stageBlock.stage,
      stageDisplay: stageBlock.display_name,
      attempt,
    })),
  );
  return [...attemptItems, ...eventItems]
    .sort((a, b) => toEpoch(b.timestamp) - toEpoch(a.timestamp))
    .slice(0, 40);
}

function friendlyEventTitle(event) {
  const map = {
    task_created: 'Task created',
    task_updated: 'Task updated',
    attempt_created: 'Agent run started',
    attempt_completed: event?.payload?.status === 'failed' ? 'Agent run failed' : 'Agent run completed',
    review_changed: 'Review decision updated',
    task_dispatched: 'Task moved to another agent',
    advanced: 'Task advanced',
    feedback_added: 'Feedback added',
    stage_reopened: 'Stage reopened',
  };
  return map[event?.event_type] || event?.event_type || 'Event';
}

function toEpoch(value) {
  if (!value) return 0;
  const epoch = new Date(value).getTime();
  return Number.isNaN(epoch) ? 0 : epoch;
}

function formatStamp(value) {
  if (!value) return '-';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleString();
}
