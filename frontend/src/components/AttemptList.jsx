import React, { useMemo, useState } from 'react';

import { formatJson } from '../lib/api';

export default function AttemptList({ attempts, selectedAttemptId, onSelectAttempt }) {
  const [compareMode, setCompareMode] = useState(false);

  const latest = attempts[0] || null;
  const previous = attempts[1] || null;
  const comparison = useMemo(() => {
    if (!latest || !previous) return [];
    const current = flattenObject(latest.parsed_output || {});
    const prior = flattenObject(previous.parsed_output || {});
    const keys = new Set([...Object.keys(current), ...Object.keys(prior)]);
    return Array.from(keys)
      .filter((key) => current[key] !== prior[key])
      .slice(0, 60)
      .map((key) => ({ key, latest: current[key], previous: prior[key] }));
  }, [latest, previous]);

  return (
    <div className="attempt-list-wrap">
      <div className="attempt-list-controls">
        <button className="secondary" onClick={() => setCompareMode((v) => !v)} disabled={attempts.length < 2}>
          {compareMode ? 'Hide Comparison' : 'Compare Latest vs Previous Version'}
        </button>
      </div>

      <div className="attempt-list">
        {attempts.length === 0 && <div className="empty-state">No versions yet.</div>}
        {attempts.map((attempt) => (
          <button
            key={attempt.attempt_id}
            className={`attempt-item ${selectedAttemptId === attempt.attempt_id ? 'active' : ''}`}
            onClick={() => onSelectAttempt(attempt)}
          >
            <div className="attempt-row">
              <strong>Version {attempt.attempt_no || '?'}</strong>
              {attempt.review_status === 'approved' && <span className="pill ok">approved</span>}
            </div>
            <div className="meta">{attempt.attempt_id}</div>
            <div className="meta">
              run: {attempt.execution_status || '-'} | review: {attempt.review_status || '-'}
            </div>
            <div className="meta">finished: {attempt.finished_at || '-'}</div>
          </button>
        ))}
      </div>

      {compareMode && (
        <div className="comparison-panel">
          {attempts.length < 2 && <div className="empty-state">Need at least 2 versions to compare.</div>}
          {attempts.length >= 2 && comparison.length === 0 && <div className="empty-state">No parsed-output differences detected.</div>}
          {comparison.map((row) => (
            <article key={row.key} className="diff-row">
              <div className="diff-key">{row.key}</div>
              <div className="diff-values">
                <pre>{formatJson(row.previous)}</pre>
                <pre>{formatJson(row.latest)}</pre>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}

function flattenObject(value, prefix = '') {
  const result = {};
  if (Array.isArray(value)) {
    value.forEach((item, index) => {
      Object.assign(result, flattenObject(item, `${prefix}[${index}]`));
    });
    return result;
  }
  if (value && typeof value === 'object') {
    Object.keys(value).forEach((key) => {
      const next = prefix ? `${prefix}.${key}` : key;
      Object.assign(result, flattenObject(value[key], next));
    });
    return result;
  }
  result[prefix || 'value'] = value;
  return result;
}
