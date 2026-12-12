import React, { useState } from 'react';
import { Activity, Loader2, ShieldAlert, ShieldCheck, Wrench } from 'lucide-react';
import { api } from '../api.js';

export default function HealerPanel({ crawl, aiConfig }) {
  const [selectedUrl, setSelectedUrl] = useState(crawl.pages[0]?.url || '');
  const [newHtml, setNewHtml] = useState(crawl.pages[0]?.raw_html || '');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);

  function handlePageChange(url) {
    setSelectedUrl(url);
    const match = crawl.pages.find((p) => p.url === url);
    if (match) setNewHtml(match.raw_html || '');
    setResult(null);
  }

  function simulateDomDrift() {
    if (!newHtml) return;
    // Mutate the first id=".." attribute to demonstrate self-healing in action
    const mutated = newHtml.replace(/id="([^"]+)"/, 'id="$1_v2_renamed"');
    setNewHtml(mutated);
  }

  async function runHeal() {
    setError('');
    setLoading(true);
    try {
      const res = await api.heal({
        crawl_id: crawl.crawl_id,
        page_url: selectedUrl,
        new_html: newHtml,
        ai_config: aiConfig,
      });
      setResult(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="panel">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, flexWrap: 'wrap', marginBottom: 12 }}>
          <div>
            <h3 style={{ margin: 0, fontSize: '1rem' }}>Self-Healing Locator Lab</h3>
            <p style={{ margin: '4px 0 0', fontSize: '0.84rem', color: 'var(--color-ink-muted)' }}>
              Paste updated HTML from a changed page (or simulate a renamed ID) to detect broken locators and auto-propose healed replacements.
            </p>
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            <button type="button" className="btn btn-ghost btn-sm" onClick={simulateDomDrift}>
              <Wrench size={13} />
              Simulate ID Change
            </button>
            <button type="button" className="btn btn-primary btn-sm" onClick={runHeal} disabled={loading}>
              {loading ? <Loader2 size={13} className="spin" /> : <Activity size={13} />}
              {loading ? 'Analyzing…' : 'Analyze & Heal'}
            </button>
          </div>
        </div>

        <div className="field" style={{ marginBottom: 10 }}>
          <label htmlFor="heal-page-select">Target Page Snapshot</label>
          <select
            id="heal-page-select"
            className="select"
            value={selectedUrl}
            onChange={(e) => handlePageChange(e.target.value)}
          >
            {crawl.pages.map((p) => (
              <option key={p.url} value={p.url}>
                {p.page_name}Page — {p.url}
              </option>
            ))}
          </select>
        </div>

        <div className="field">
          <label htmlFor="heal-html-input">Updated HTML Markup</label>
          <textarea
            id="heal-html-input"
            className="textarea input-mono"
            rows={8}
            value={newHtml}
            onChange={(e) => setNewHtml(e.target.value)}
            placeholder="Paste updated HTML here..."
          />
        </div>

        {error && (
          <div className="alert alert-error" style={{ marginTop: 12 }}>
            <ShieldAlert size={16} />
            <span>{error}</span>
          </div>
        )}
      </div>

      {result && (
        <>
          <div className="kpi-strip">
            <div className="kpi-card">
              <div className="kpi-label">Checked</div>
              <div className="kpi-value">{result.total_checked}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Healthy</div>
              <div className="kpi-value" style={{ color: 'var(--color-success)' }}>
                {result.healthy_count}
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Auto-Healed</div>
              <div className="kpi-value" style={{ color: 'var(--color-accent)' }}>
                {result.healed_count}
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Needs Review</div>
              <div className="kpi-value" style={{ color: 'var(--color-danger)' }}>
                {result.broken_count}
              </div>
            </div>
          </div>

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Element</th>
                  <th>Status</th>
                  <th>Old Locator</th>
                  <th>Healed Locator</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {result.results.map((item) => (
                  <tr key={`${item.page_name}-${item.element_name}`}>
                    <td>
                      <div style={{ fontWeight: 600 }}>{item.element_name}</div>
                      <div style={{ fontSize: '0.73rem', color: 'var(--color-ink-faint)' }}>{item.label}</div>
                    </td>
                    <td>
                      {item.status === 'healthy' && (
                        <span className="badge badge-high">
                          <ShieldCheck size={12} /> healthy
                        </span>
                      )}
                      {item.status === 'healed' && (
                        <span className="badge badge-accent">
                          <Wrench size={12} /> healed ({item.confidence}%)
                        </span>
                      )}
                      {item.status === 'broken' && (
                        <span className="badge badge-low">
                          <ShieldAlert size={12} /> broken
                        </span>
                      )}
                    </td>
                    <td className="mono">{item.old_locator}</td>
                    <td className="mono" style={{ color: 'var(--color-accent)' }}>
                      {item.new_locator || '—'}
                    </td>
                    <td style={{ color: 'var(--color-ink-muted)', fontSize: '0.79rem' }}>
                      {item.reason}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
