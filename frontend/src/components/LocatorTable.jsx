import React, { useState } from 'react';

function scoreColor(score) {
  if (score >= 80) return 'var(--color-success)';
  if (score >= 60) return 'var(--color-warn)';
  return 'var(--color-danger)';
}

export default function LocatorTable({ pages }) {
  const [pageFilter, setPageFilter] = useState('ALL');
  const [stabilityFilter, setStabilityFilter] = useState('ALL');

  const allElements = pages.flatMap((p) => p.elements);
  const filtered = allElements.filter((el) => {
    if (pageFilter !== 'ALL' && el.page_name !== pageFilter) return false;
    if (stabilityFilter !== 'ALL' && el.stability !== stabilityFilter) return false;
    return true;
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'center' }}>
        <select
          className="select"
          style={{ width: 'auto', minWidth: 160 }}
          value={pageFilter}
          onChange={(e) => setPageFilter(e.target.value)}
          aria-label="Filter by page"
        >
          <option value="ALL">All pages ({pages.length})</option>
          {pages.map((p) => (
            <option key={p.url} value={p.page_name}>
              {p.page_name}Page ({p.elements.length})
            </option>
          ))}
        </select>

        <select
          className="select"
          style={{ width: 'auto', minWidth: 160 }}
          value={stabilityFilter}
          onChange={(e) => setStabilityFilter(e.target.value)}
          aria-label="Filter by locator stability"
        >
          <option value="ALL">All stability tiers</option>
          <option value="high">High (80–100)</option>
          <option value="medium">Medium (60–79)</option>
          <option value="low">Low (&lt; 60)</option>
        </select>

        <span style={{ fontSize: '0.8rem', color: 'var(--color-ink-faint)' }}>
          Showing {filtered.length} of {allElements.length} elements
        </span>
      </div>

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Element</th>
              <th>Role</th>
              <th>Primary Selenium Locator</th>
              <th>Fallback</th>
              <th>Stability</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((el) => (
              <tr key={el.element_id}>
                <td>
                  <div style={{ fontWeight: 600 }}>{el.name}</div>
                  <div style={{ fontSize: '0.74rem', color: 'var(--color-ink-faint)' }}>
                    {el.page_name}Page · {el.label}
                  </div>
                </td>
                <td>
                  <span className="badge badge-accent">{el.role}</span>
                </td>
                <td className="mono" style={{ color: 'var(--color-ink)' }}>
                  {el.primary_locator.selenium_by}
                  <div style={{ fontSize: '0.72rem', color: 'var(--color-ink-faint)', marginTop: 2 }}>
                    {el.primary_locator.reason}
                  </div>
                </td>
                <td className="mono" style={{ color: 'var(--color-ink-muted)' }}>
                  {el.fallbacks[0] ? el.fallbacks[0].selenium_by : '—'}
                </td>
                <td style={{ whiteSpace: 'nowrap' }}>
                  <span className="score-bar">
                    <span
                      className="score-fill"
                      style={{
                        width: `${el.primary_locator.score}%`,
                        background: scoreColor(el.primary_locator.score),
                      }}
                    />
                  </span>
                  <span className={`badge badge-${el.stability}`}>
                    {el.primary_locator.score}
                  </span>
                </td>
              </tr>
            ))}
            {filtered.length === 0 && (
              <tr>
                <td colSpan={5} style={{ textAlign: 'center', color: 'var(--color-ink-faint)', padding: 24 }}>
                  No elements match the active filters.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
