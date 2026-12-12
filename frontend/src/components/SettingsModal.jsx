import React, { useState } from 'react';
import { X } from 'lucide-react';

const MODEL_PLACEHOLDERS = {
  heuristic: 'built-in-dom-analyzer',
  gemini: 'gemini-2.5-flash',
  openai: 'gpt-4o-mini',
  anthropic: 'claude-3-5-haiku-latest',
  ollama: 'llama3.2',
};

export default function SettingsModal({ config, onSave, onClose }) {
  const [draft, setDraft] = useState({ ...config });

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="AI Provider Settings">
      <div className="modal">
        <div className="modal-header">
          <h2>AI Planner Settings</h2>
          <button type="button" className="btn btn-ghost btn-sm" onClick={onClose} aria-label="Close settings">
            <X size={15} />
          </button>
        </div>

        <p style={{ margin: 0, fontSize: '0.84rem', color: 'var(--color-ink-muted)' }}>
          Keys stay in your browser session memory only and are sent directly to the local backend per request.
          Leave on <strong>Heuristic Engine</strong> for zero-key instant generation.
        </p>

        <div className="field">
          <label htmlFor="ai-provider">Provider</label>
          <select
            id="ai-provider"
            className="select"
            value={draft.provider}
            onChange={(e) =>
              setDraft((d) => ({
                ...d,
                provider: e.target.value,
                model: '',
              }))
            }
          >
            <option value="heuristic">Heuristic Engine (No API Key)</option>
            <option value="gemini">Google Gemini API</option>
            <option value="openai">OpenAI API</option>
            <option value="anthropic">Anthropic Claude API</option>
            <option value="ollama">Ollama (Local / Offline)</option>
          </select>
        </div>

        {draft.provider !== 'heuristic' && draft.provider !== 'ollama' && (
          <div className="field">
            <label htmlFor="ai-api-key">API Key</label>
            <input
              id="ai-api-key"
              type="password"
              className="input input-mono"
              placeholder={`Paste your ${draft.provider} API key`}
              value={draft.api_key || ''}
              onChange={(e) => setDraft((d) => ({ ...d, api_key: e.target.value }))}
            />
          </div>
        )}

        {draft.provider === 'ollama' && (
          <div className="field">
            <label htmlFor="ollama-url">Ollama Base URL</label>
            <input
              id="ollama-url"
              type="text"
              className="input input-mono"
              value={draft.ollama_url || 'http://localhost:11434'}
              onChange={(e) => setDraft((d) => ({ ...d, ollama_url: e.target.value }))}
            />
          </div>
        )}

        {draft.provider !== 'heuristic' && (
          <div className="field">
            <label htmlFor="ai-model">Model (optional override)</label>
            <input
              id="ai-model"
              type="text"
              className="input input-mono"
              placeholder={MODEL_PLACEHOLDERS[draft.provider]}
              value={draft.model || ''}
              onChange={(e) => setDraft((d) => ({ ...d, model: e.target.value }))}
            />
          </div>
        )}

        <div className="modal-actions">
          <button type="button" className="btn btn-ghost" onClick={onClose}>
            Cancel
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => {
              onSave(draft);
              onClose();
            }}
          >
            Apply Settings
          </button>
        </div>
      </div>
    </div>
  );
}
