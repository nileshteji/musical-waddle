import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { DndContext, DragOverlay, PointerSensor, useDraggable, useDroppable, useSensor, useSensors } from '@dnd-kit/core';
import { SortableContext, verticalListSortingStrategy } from '@dnd-kit/sortable';

import { useAdaptivePoll } from '../hooks/useAdaptivePoll';
import { apiCommand, artifactUrl, dispatchTask, formatJson, readKanban, readTaskDetail } from '../lib/api';
import { generateTaskId } from '../lib/taskId';

const TABS = ['overview', 'activity', 'outputs'];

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
  const [tab, setTab] = useState('overview');
  const [query, setQuery] = useState('');
  const [title, setTitle] = useState('');
  const [prompt, setPrompt] = useState('');
  const [reviewNote, setReviewNote] = useState('');
  const [errorText, setErrorText] = useState('');
  const [toasts, setToasts] = useState([]);
  const [activeDragTask, setActiveDragTask] = useState(null);
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);

  const [createIntakeDraft, setCreateIntakeDraft] = useState({ ...INTAKE_DEFAULTS });
  const [drawerIntakeDraft, setDrawerIntakeDraft] = useState({ ...INTAKE_DEFAULTS });
  const [drawerDraftTaskId, setDrawerDraftTaskId] = useState('');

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

  const refresh = useCallback(async () => {
    const board = await readKanban({ limit: 250 });
    setKanban(board);

    if (taskId) {
      const taskDetail = await readTaskDetail(taskId, { limit: 250 });
      setDetail(taskDetail);
    } else {
      setDetail(null);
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
    getBaseInterval: () => {
      if ((kanban.summary?.running || 0) > 0) return 2000;
      if ((kanban.summary?.active || 0) > 0 || (kanban.summary?.in_review || 0) > 0) return 5000;
      return 15000;
    },
    deps: [taskId],
    onState: onSyncState,
  });

  useEffect(() => {
    const nextTaskId = detail?.task?.task_id || '';
    if (!nextTaskId || nextTaskId === drawerDraftTaskId) return;
    setDrawerIntakeDraft(hydrateIntakeDraft(detail.task));
    setDrawerDraftTaskId(nextTaskId);
  }, [detail?.task, drawerDraftTaskId]);

  useEffect(() => {
    if (!taskId && !isCreateModalOpen) return undefined;
    const onKeyDown = (event) => {
      if (event.key !== 'Escape') return;
      if (taskId) {
        navigate('/');
        return;
      }
      setIsCreateModalOpen(false);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isCreateModalOpen, navigate, taskId]);

  useEffect(() => {
    if (!taskId && !isCreateModalOpen) return undefined;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      document.body.style.overflow = prevOverflow;
    };
  }, [isCreateModalOpen, taskId]);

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

  const saveDrawerIntake = useCallback(async () => {
    if (!taskId || !detail?.task) return;

    setIsSavingIntake(true);
    setErrorText('');
    try {
      const payload = buildBrandQuestionnairePayload(
        drawerIntakeDraft,
        detail.task.title || detail.task.task_id,
      );

      await apiCommand('update_task', {
        taskId,
        data: {
          brand_questionnaire_answers: payload,
        },
      });

      await refresh();
      pushToast('success', 'Saved brand intake answers.');
    } catch (error) {
      publishError(error, 'Failed to save brand intake answers.');
    } finally {
      setIsSavingIntake(false);
    }
  }, [detail?.task, drawerIntakeDraft, publishError, pushToast, refresh, taskId]);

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

  const generatedResearchQuestions = detail?.overview?.social_research_questions || [];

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
                <div>
                  <h3>{detail.task?.title || detail.task?.task_id || taskId}</h3>
                  <div className="meta">{detail.task?.task_id} | current: {detail.task?.current_stage || '-'}</div>
                </div>
                <button className="secondary" onClick={() => navigate('/')}>
                  Close
                </button>
              </div>

              <div className="drawer-prompt">{detail.task?.task_prompt || '-'}</div>

              <div className="tab-row">
                {TABS.map((id) => (
                  <button key={id} className={tab === id ? '' : 'secondary'} onClick={() => setTab(id)}>
                    {id}
                  </button>
                ))}
              </div>

              {tab === 'overview' && (
                <div className="drawer-section">
                  <article className="drawer-card">
                    <div className="meta">Current activity</div>
                    <div>{detail.overview?.current_step?.title || '-'}</div>
                    <div className="meta">{detail.overview?.current_step?.detail || '-'}</div>
                  </article>

                  <article className="drawer-card">
                    <div className="meta">Blockers</div>
                    <div>Missing prerequisites: {(blockers.missing_prerequisites || []).join(', ') || '-'}</div>
                    <div>Running prerequisites: {(blockers.running_prerequisites || []).join(', ') || '-'}</div>
                  </article>

                  <article className="drawer-card">
                    <div className="meta">Brand Intake Questionnaire</div>
                    <IntakeFields draft={drawerIntakeDraft} onChange={setDrawerIntakeDraft} />
                    <button onClick={saveDrawerIntake} disabled={isSavingIntake}>
                      {isSavingIntake ? 'Saving...' : 'Save Intake Answers'}
                    </button>
                  </article>

                  <article className="drawer-card">
                    <div className="meta">Generated Social Research Questions</div>
                    {generatedResearchQuestions.length === 0 && (
                      <div className="empty-state">Complete and save intake answers to generate social research questions.</div>
                    )}
                    {generatedResearchQuestions.length > 0 && (
                      <ul className="question-list compact">
                        {generatedResearchQuestions.map((item) => (
                          <li key={item}>{item}</li>
                        ))}
                      </ul>
                    )}
                  </article>

                  <article className="drawer-card">
                    <div className="meta">Review and actions</div>
                    <div>
                      Status: {reviewState.latest_execution_status || '-'} / {reviewState.latest_review_status || '-'}
                    </div>
                    <div className="review-actions">
                      <button className="secondary" onClick={approveCurrent}>
                        Approve Current Stage
                      </button>
                      <button className="secondary" onClick={advanceTask}>
                        Advance Task
                      </button>
                    </div>
                    <label>
                      Request changes note
                      <textarea
                        value={reviewNote}
                        placeholder="Explain what needs to change in this iteration"
                        onChange={(event) => setReviewNote(event.target.value)}
                      />
                    </label>
                    <button className="danger" onClick={requestChangesCurrent}>
                      Request Changes
                    </button>
                  </article>
                </div>
              )}

              {tab === 'activity' && (
                <div className="drawer-section">
                  {(detail.activity || []).map((item) => (
                    <article key={item.event_id || `${item.event_type}-${item.created_at}`} className="drawer-card">
                      <div className="attempt-row">
                        <strong>{item.event_type}</strong>
                        <span className="meta">{item.created_at || '-'}</span>
                      </div>
                      <div className="meta">
                        {item.stage || '-'} {item.attempt_id ? `| ${item.attempt_id}` : ''}
                      </div>
                      {item.payload && <pre>{formatJson(item.payload)}</pre>}
                    </article>
                  ))}
                  {(detail.activity || []).length === 0 && <div className="empty-state">No activity events yet.</div>}
                </div>
              )}

              {tab === 'outputs' && (
                <div className="drawer-section">
                  {(detail.outputs_by_stage || []).map((stageBlock) => (
                    <details key={stageBlock.stage} className="stage-output-group" open={stageBlock.stage === detail.task?.current_stage}>
                      <summary>
                        <strong>{stageBlock.display_name}</strong>
                        <span className="meta">
                          latest: {stageBlock.latest_execution_status || '-'} / {stageBlock.latest_review_status || '-'}
                        </span>
                      </summary>
                      <div className="stage-output-body">
                        <div className="review-actions">
                          <button onClick={() => runStage(stageBlock.stage)}>Re-run Agent</button>
                        </div>
                        {(stageBlock.attempts || []).length === 0 && <div className="empty-state">No outputs yet for this agent.</div>}
                        {(stageBlock.attempts || []).map((attempt) => (
                          <article key={attempt.attempt_id} className="attempt-output-card">
                            <div className="attempt-row">
                              <strong>Iteration {attempt.attempt_no || '?'}</strong>
                              <span className={`pill ${statusToPill(attempt.execution_status, attempt.review_status)}`}>
                                {attempt.execution_status || '-'} / {attempt.review_status || '-'}
                              </span>
                            </div>
                            <div className="meta">{attempt.finished_at || attempt.started_at || '-'}</div>

                            <div className="artifact-grid">
                              {(attempt.artifact_refs || []).map((refItem) => (
                                <ArtifactCard key={`${attempt.attempt_id}:${refItem.relative_path}:${refItem.field}`} refItem={refItem} />
                              ))}
                              {(attempt.artifact_refs || []).length === 0 && (
                                <div className="empty-state">No artifacts attached for this iteration.</div>
                              )}
                            </div>

                            <details className="json-details">
                              <summary>Output (expand to view)</summary>
                              <pre>{formatJson(attempt.parsed_output || {})}</pre>
                            </details>
                          </article>
                        ))}
                      </div>
                    </details>
                  ))}
                </div>
              )}

              <details className="advanced-panel">
                <summary>Technical</summary>
                <pre>{formatJson(detail)}</pre>
              </details>
            </>
          ) : (
            <div className="drawer-section">
              <div className="drawer-head">
                <div>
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

function formatStamp(value) {
  if (!value) return '-';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleString();
}
