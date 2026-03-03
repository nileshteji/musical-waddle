import React from 'react';

export default function TimelineFeed({ timeline }) {
  return (
    <div className="timeline-feed">
      {timeline.length === 0 && <div className="empty-state">No timeline events yet.</div>}
      {timeline.map((event) => (
        <article key={event.event_id || `${event.event_type}:${event.created_at}`} className="timeline-item">
          <div className="timeline-title">
            <strong>{event.event_type}</strong> {event.stage ? `(${event.stage})` : ''}
          </div>
          <div className="meta">
            {event.created_at || '-'} {event.attempt_id ? `| ${event.attempt_id}` : ''}
          </div>
        </article>
      ))}
    </div>
  );
}
