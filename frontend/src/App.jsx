import React, { useMemo, useState } from 'react';
import {
  Bot,
  Code2,
  Compass,
  Download,
  Eye,
  Loader2,
  Settings,
  ShieldAlert,
  Sparkles,
  Wrench,
} from 'lucide-react';
import { api } from './api.js';
import FileTree from './components/FileTree.jsx';
import CodeViewer from './components/CodeViewer.jsx';
import LocatorTable from './components/LocatorTable.jsx';
import HealerPanel from './components/HealerPanel.jsx';
import SettingsModal from './components/SettingsModal.jsx';

const PRESETS = [
  'https://www.saucedemo.com',
  'https://automationintesting.online',
  'https://the-internet.herokuapp.com/login',
  'https://quotes.toscrape.com',
];

export default function App() {
  const [url, setUrl] = useState('https://www.saucedemo.com');
  const [prompt, setPrompt] = useState('');
  const [frameworkStyle, setFrameworkStyle] = useState('cucumber-testng');
  const [maxPages, setMaxPages] = useState(2);
  const [browser, setBrowser] = useState('chrome');

  const [aiConfig, setAiConfig] = useState({
    provider: 'heuristic',
    api_key: '',
    model: '',
    ollama_url: 'http://localhost:11434',
  });
  const [showSettings, setShowSettings] = useState(false);

  const [crawl, setCrawl] = useState(null);
  const [project, setProject] = useState(null);
  const [selectedPath, setSelectedPath] = useState('');
  const [activeTab, setActiveTab] = useState('framework');

  const [loading, setLoading] = useState(false);
  const [statusMessage, setStatusMessage] = useState('');
  const [error, setError] = useState('');

  const selectedFile = useMemo(
    () => project?.files?.find((f) => f.path === selectedPath) || null,
    [project, selectedPath]
  );

  async function handleGenerate(e) {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      setStatusMessage('Crawling website & ranking resilient locators…');
      const crawlRes = await api.crawl({
        url,
        max_pages: Number(maxPages),
        same_domain_only: true,
        capture_screenshot: true,
      });
      setCrawl(crawlRes);

      setStatusMessage('Generating complete Java Selenium mini-framework…');
      const genRes = await api.generate({
        crawl_id: crawlRes.crawl_id,
        prompt,
        framework_style: frameworkStyle,
        browser,
        headless: true,
        ai_config: aiConfig,
      });
      setProject(genRes);
      const preferred =
        genRes.files.find((f) => f.path.endsWith('Page.java') && !f.path.endsWith('BasePage.java')) ||
        genRes.files[0];
      setSelectedPath(preferred ? preferred.path : '');
      setActiveTab('framework');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
      setStatusMessage('');
    }
  }

  async function handleSaveFile(path, content) {
    if (!project) return;
    await api.updateFile(project.project_id, path, content);
    setProject((prev) => ({
      ...prev,
      files: prev.files.map((f) => (f.path === path ? { ...f, content } : f)),
    }));
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark" aria-hidden="true">
            <Bot size={18} />
          </div>
          <div>
            <div className="brand-title">AutoFrame AI</div>
            <div className="brand-sub">Selenium 4 Mini-Framework Studio</div>
          </div>
        </div>

        <div className="topbar-actions">
          <span className="badge badge-accent">
            <Sparkles size={11} />
            {aiConfig.provider}
          </span>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={() => setShowSettings(true)}
          >
            <Settings size={14} />
            AI Settings
          </button>
          {project && (
            <a
              className="btn btn-primary btn-sm"
              href={api.exportZipUrl(project.project_id)}
              download={`${project.project_name}.zip`}
              style={{ textDecoration: 'none' }}
            >
              <Download size={14} />
              Export ZIP
            </a>
          )}
        </div>
      </header>

      <main className="workspace">
        <section className="hero-strip">
          <h1>Generate a runnable Selenium framework for any website</h1>
          <p>
            Point to a live URL, optionally describe the flows you care about, and export a compact
            Java 21 + Selenium 4 Page Object project with ranked locators, CI workflow, and a self-healing lab.
          </p>
        </section>

        <form className="panel" onSubmit={handleGenerate}>
          <div className="control-grid">
            <div className="field">
              <label htmlFor="target-url">Target Website URL</label>
              <input
                id="target-url"
                type="text"
                className="input input-mono"
                placeholder="https://example.com"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                required
              />
            </div>

            <button type="submit" className="btn btn-primary" disabled={loading} style={{ height: 42 }}>
              {loading ? <Loader2 size={16} className="spin" /> : <Compass size={16} />}
              {loading ? 'Working…' : 'Crawl & Generate'}
            </button>
          </div>

          <div className="options-row">
            <div className="field">
              <label htmlFor="nl-prompt">Custom Test Prompt (optional)</label>
              <input
                id="nl-prompt"
                type="text"
                className="input"
                placeholder="e.g. Test login with invalid password and verify error banner"
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
              />
            </div>

            <div className="field">
              <label htmlFor="fw-style">Framework Style</label>
              <select
                id="fw-style"
                className="select"
                value={frameworkStyle}
                onChange={(e) => setFrameworkStyle(e.target.value)}
              >
                <option value="cucumber-testng">Cucumber BDD + TestNG</option>
                <option value="testng-pom">TestNG + POM</option>
              </select>
            </div>

            <div className="field">
              <label htmlFor="max-pages">Crawl Depth</label>
              <select
                id="max-pages"
                className="select"
                value={maxPages}
                onChange={(e) => setMaxPages(Number(e.target.value))}
              >
                <option value={1}>1 page (fast)</option>
                <option value={2}>2 pages</option>
                <option value={3}>3 pages</option>
                <option value={5}>5 pages</option>
              </select>
            </div>

            <div className="field">
              <label htmlFor="browser-choice">Default Browser</label>
              <select
                id="browser-choice"
                className="select"
                value={browser}
                onChange={(e) => setBrowser(e.target.value)}
              >
                <option value="chrome">Chrome</option>
                <option value="edge">Microsoft Edge</option>
              </select>
            </div>
          </div>

          <div className="preset-row">
            <span>Try sample target:</span>
            {PRESETS.map((preset) => (
              <button
                key={preset}
                type="button"
                className="preset-chip"
                onClick={() => setUrl(preset)}
              >
                {preset.replace('https://', '')}
              </button>
            ))}
          </div>
        </form>

        {loading && statusMessage && (
          <div className="alert alert-info">
            <Loader2 size={16} className="spin" />
            <span>{statusMessage}</span>
          </div>
        )}

        {error && (
          <div className="alert alert-error">
            <ShieldAlert size={16} />
            <span>{error}</span>
          </div>
        )}

        {!project && !loading && (
          <div className="empty-state">
            <p style={{ margin: 0, fontWeight: 600, color: 'var(--color-ink)' }}>
              Ready to build your first generated framework
            </p>
            <p style={{ margin: '6px 0 0', fontSize: '0.86rem' }}>
              Enter any website URL above and click <strong>Crawl &amp; Generate</strong> to inspect
              discovered locators, preview the page, edit generated Java files, and download the ZIP.
            </p>
          </div>
        )}

        {project && crawl && (
          <>
            <section className="kpi-strip" aria-label="Generation summary">
              <div className="kpi-card">
                <div className="kpi-label">Generated Files</div>
                <div className="kpi-value">{project.stats.files_count}</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">Pages Crawled</div>
                <div className="kpi-value">{project.stats.pages_count}</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">Elements Found</div>
                <div className="kpi-value">{project.stats.elements_count}</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">Avg Stability</div>
                <div className="kpi-value" style={{ color: 'var(--color-accent)' }}>
                  {project.stats.avg_stability_score}/100
                </div>
              </div>
            </section>

            <div className="alert alert-info">
              <Sparkles size={16} style={{ flexShrink: 0, marginTop: 2 }} />
              <span>{project.ai_notes}</span>
            </div>

            {crawl.warnings.length > 0 && (
              <div className="alert alert-error">
                <ShieldAlert size={16} style={{ flexShrink: 0, marginTop: 2 }} />
                <span>{crawl.warnings.join(' · ')}</span>
              </div>
            )}

            <nav className="tabs" role="tablist" aria-label="Studio workspace views">
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === 'framework'}
                className={`tab-btn ${activeTab === 'framework' ? 'active' : ''}`}
                onClick={() => setActiveTab('framework')}
              >
                <Code2 size={15} />
                Framework Explorer
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === 'locators'}
                className={`tab-btn ${activeTab === 'locators' ? 'active' : ''}`}
                onClick={() => setActiveTab('locators')}
              >
                <Compass size={15} />
                Locator Inspector
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === 'preview'}
                className={`tab-btn ${activeTab === 'preview' ? 'active' : ''}`}
                onClick={() => setActiveTab('preview')}
              >
                <Eye size={15} />
                Preview &amp; Test Plan
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === 'healer'}
                className={`tab-btn ${activeTab === 'healer' ? 'active' : ''}`}
                onClick={() => setActiveTab('healer')}
              >
                <Wrench size={15} />
                Self-Healing Lab
              </button>
            </nav>

            {activeTab === 'framework' && (
              <section className="ide-grid">
                <FileTree
                  files={project.files}
                  selectedPath={selectedPath}
                  onSelect={setSelectedPath}
                />
                <CodeViewer file={selectedFile} onSave={handleSaveFile} />
              </section>
            )}

            {activeTab === 'locators' && <LocatorTable pages={crawl.pages} />}

            {activeTab === 'preview' && (
              <section className="preview-grid">
                <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
                  {crawl.pages.map((page) => (
                    <figure key={page.url} className="screenshot-figure">
                      {page.screenshot_b64 ? (
                        <img
                          src={`data:image/png;base64,${page.screenshot_b64}`}
                          alt={`Captured preview of ${page.url}`}
                        />
                      ) : (
                        <div style={{ padding: 32, color: 'var(--color-ink-faint)', textAlign: 'center' }}>
                          No screenshot captured for this page.
                        </div>
                      )}
                      <figcaption className="screenshot-caption">
                        {page.page_name}Page · {page.url}
                      </figcaption>
                    </figure>
                  ))}
                </div>

                <div>
                  <h3 style={{ margin: '0 0 12px', fontSize: '1rem' }}>
                    Planned Scenarios ({project.scenarios.length})
                  </h3>
                  {project.scenarios.map((s, idx) => (
                    <div key={`${s.name}-${idx}`} className="scenario-card">
                      <div className="scenario-head">
                        <strong style={{ fontSize: '0.88rem' }}>{s.name}</strong>
                        <span className="badge badge-accent">{s.kind}</span>
                      </div>
                      <ul className="scenario-steps">
                        {s.steps.map((step, i) => (
                          <li key={i}>{step}</li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              </section>
            )}

            {activeTab === 'healer' && <HealerPanel crawl={crawl} aiConfig={aiConfig} />}
          </>
        )}
      </main>

      {showSettings && (
        <SettingsModal
          config={aiConfig}
          onSave={setAiConfig}
          onClose={() => setShowSettings(false)}
        />
      )}
    </div>
  );
}
