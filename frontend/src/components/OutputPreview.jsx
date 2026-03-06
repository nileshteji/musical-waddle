import React from 'react';

import { artifactUrl, formatJson } from '../lib/api';

export default function OutputPreview({ attempt }) {
  if (!attempt) {
    return <div className="empty-state">No attempt output yet for this stage.</div>;
  }

  const refs = attempt.artifact_refs || [];

  return (
    <div className="output-preview">
      <div className="output-header">
        <div>
          <strong>{attempt.attempt_id}</strong>
          <div className="meta">
            exec: {attempt.execution_status || '-'} | review: {attempt.review_status || '-'}
          </div>
        </div>
      </div>

      <div className="artifact-grid">
        {refs.length === 0 && <div className="empty-state">No artifact files were attached to this attempt.</div>}
        {refs.map((ref) => (
          <article key={`${ref.relative_path}:${ref.field}`} className="artifact-card">
            <div className="meta">{ref.media_type} from {ref.source}</div>
            <div className="artifact-name">{ref.relative_path}</div>
            <ArtifactRenderer refItem={ref} />
          </article>
        ))}
      </div>

      <details className="json-details" open>
        <summary>Parsed Output JSON</summary>
        <pre>{formatJson(attempt.parsed_output || {})}</pre>
      </details>
    </div>
  );
}

function ArtifactRenderer({ refItem }) {
  const src = artifactUrl(refItem.relative_path);
  if (refItem.media_type === 'video') {
    return <video src={src} controls className="artifact-media" />;
  }
  if (refItem.media_type === 'audio') {
    return <audio src={src} controls className="artifact-audio" />;
  }
  if (refItem.media_type === 'image') {
    return <img src={src} alt={refItem.relative_path} className="artifact-media" />;
  }
  return (
    <a href={src} target="_blank" rel="noreferrer" className="artifact-link">
      Open file
    </a>
  );
}
