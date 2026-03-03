import React, { useMemo, useState } from 'react';

export default function ReviewPanel({ stageCard, nextStep, onAction }) {
  const [note, setNote] = useState('');
  const [priority, setPriority] = useState('major');

  const canRequestChanges = useMemo(() => note.trim().length > 0, [note]);

  if (!stageCard) {
    return <aside className="review-panel panel-cut">Select a stage to review and continue.</aside>;
  }

  return (
    <aside className="review-panel panel-cut">
      <h3>Review And Next Step</h3>
      <div className="meta">Selected stage: {stageCard.stage}</div>
      <div className="meta">Stage state: {stageCard.status}</div>
      <div className="meta">Recommended next step: {nextStep?.title || '-'}</div>

      <div className="review-actions">
        <button onClick={() => onAction('run_stage', { stage: stageCard.stage })}>Run Stage</button>
        <button className="secondary" onClick={() => onAction('review_stage', { stage: stageCard.stage, attempt: 'latest', data: { decision: 'approved', note } })}>
          Approve
        </button>
      </div>

      <label>
        Review note (required for Request Changes)
        <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={4} />
      </label>

      <label>
        Feedback priority
        <select value={priority} onChange={(e) => setPriority(e.target.value)}>
          <option value="minor">low</option>
          <option value="major">normal</option>
          <option value="critical">high</option>
        </select>
      </label>

      <div className="review-actions">
        <button
          className="danger"
          disabled={!canRequestChanges}
          onClick={() =>
            onAction('review_stage', {
              stage: stageCard.stage,
              attempt: 'latest',
              data: { decision: 'changes_requested', note },
            })
          }
        >
          Request Changes
        </button>
        <button
          className="secondary"
          disabled={!canRequestChanges}
          onClick={() => onAction('add_feedback', { stage: stageCard.stage, attempt: 'latest', data: { text: note, severity: priority } })}
        >
          Add Feedback
        </button>
      </div>

      <div className="review-actions">
        <button className="secondary" onClick={() => onAction('reopen_stage', { stage: stageCard.stage, attempt: 'latest' })}>
          Reopen Stage
        </button>
        <button className="secondary" onClick={() => onAction('advance_stage')}>Advance</button>
      </div>

      {stageCard.status === 'changes_requested' && (
        <button onClick={() => onAction('run_stage', { stage: stageCard.stage })}>Run New Iteration</button>
      )}
    </aside>
  );
}
