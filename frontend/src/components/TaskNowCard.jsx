import React from 'react';
import { Link } from 'react-router-dom';

export default function TaskNowCard({ task, nextStep, stateLabel }) {
  return (
    <article className="now-card">
      <div className="now-head">
        <strong>{task.task_id}</strong>
        <span className={`pill ${task.task_status === 'completed' ? 'ok' : 'idle'}`}>{task.task_status || 'active'}</span>
      </div>
      <div className="now-title">{task.title || 'Untitled task'}</div>
      <div className="meta">Current stage: {task.current_stage || '-'}</div>
      <div className="meta">State: {stateLabel}</div>
      <div className="next-step-copy">
        <div className="next-title">{nextStep.title}</div>
        <div className="next-detail">{nextStep.detail}</div>
      </div>
      <div className="now-actions">
        <Link to={`/tasks/${task.task_id}`} className="button-link">
          Open Workspace
        </Link>
      </div>
    </article>
  );
}
