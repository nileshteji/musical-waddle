import React from 'react';

export default function StageRail({ stageCards, selectedStage, onSelectStage, onDragStageStart, onDragStageEnd }) {
  return (
    <aside className="stage-rail panel-cut">
      <h3>Stages</h3>
      <div className="meta">Drag a stage card into an action zone.</div>
      <div className="stage-rail-list">
        {stageCards.map((card) => (
          <button
            key={card.stage}
            className={`stage-rail-item ${card.status} ${selectedStage === card.stage ? 'selected' : ''}`}
            onClick={() => onSelectStage(card.stage)}
            draggable
            onDragStart={(event) => {
              event.dataTransfer.setData('text/plain', card.stage);
              event.dataTransfer.effectAllowed = 'move';
              onDragStageStart?.(card.stage);
            }}
            onDragEnd={() => onDragStageEnd?.()}
          >
            <div className="stage-rail-top">
              <strong>{card.stage}</strong>
              {card.is_current && <span className="pill running">current</span>}
            </div>
            <div className="stage-rail-meta">
              <span className={`pill ${badgeClass(card.status)}`}>{card.status}</span>
              <span>version {card.summary?.latest_attempt_no || 0}</span>
            </div>
            {card.missing_prerequisites?.length > 0 && (
              <div className="meta">Blocked by: {card.missing_prerequisites.join(', ')}</div>
            )}
          </button>
        ))}
      </div>
    </aside>
  );
}

function badgeClass(status) {
  if (status === 'approved') return 'ok';
  if (status === 'running' || status === 'in_review') return 'running';
  if (status === 'failed' || status === 'changes_requested' || status === 'blocked') return 'warn';
  return 'idle';
}
