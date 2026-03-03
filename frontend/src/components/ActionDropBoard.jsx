import React, { useState } from 'react';

const ZONES = [
  {
    id: 'run_stage',
    label: 'Run Stage',
    detail: 'Drop a stage to create a new version.',
    tone: 'ok',
  },
  {
    id: 'approve_stage',
    label: 'Approve Stage',
    detail: 'Drop a succeeded stage to approve latest version.',
    tone: 'running',
  },
  {
    id: 'request_changes',
    label: 'Request Changes',
    detail: 'Drop a stage to send latest version back for changes.',
    tone: 'warn',
  },
  {
    id: 'advance_stage',
    label: 'Advance Task',
    detail: 'Drop current approved stage to advance to next stage.',
    tone: 'idle',
  },
];

export default function ActionDropBoard({ draggingStage, onDropAction }) {
  const [hoveredZone, setHoveredZone] = useState('');

  return (
    <section className="action-drop-board panel-cut">
      <div className="panel-title-row">
        <h3>Drag & Drop Actions</h3>
        <span className="meta">Dragging: {draggingStage || '-'}</span>
      </div>
      <div className="drop-zone-grid">
        {ZONES.map((zone) => (
          <article
            key={zone.id}
            className={`drop-zone ${zone.tone} ${hoveredZone === zone.id ? 'hovered' : ''}`}
            onDragOver={(event) => {
              event.preventDefault();
              event.dataTransfer.dropEffect = 'move';
              setHoveredZone(zone.id);
            }}
            onDragLeave={() => setHoveredZone('')}
            onDrop={(event) => {
              event.preventDefault();
              setHoveredZone('');
              const stage = event.dataTransfer.getData('text/plain') || draggingStage;
              onDropAction(zone.id, stage);
            }}
          >
            <div className="drop-zone-title">{zone.label}</div>
            <div className="meta">{zone.detail}</div>
          </article>
        ))}
      </div>
    </section>
  );
}
