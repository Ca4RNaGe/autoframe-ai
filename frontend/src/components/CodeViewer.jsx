import React, { useEffect, useState } from 'react';
import { Check, Copy, Pencil, Save, X } from 'lucide-react';

export default function CodeViewer({ file, onSave }) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(file?.content || '');
  const [copied, setCopied] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setDraft(file?.content || '');
    setEditing(false);
  }, [file?.path, file?.content]);

  if (!file) {
    return (
      <div className="code-pane">
        <div className="code-header">
          <span className="code-path">Select a file to inspect</span>
        </div>
      </div>
    );
  }

  async function handleCopy() {
    await navigator.clipboard.writeText(file.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 1600);
  }

  async function handleSave() {
    setSaving(true);
    try {
      await onSave(file.path, draft);
      setEditing(false);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="code-pane">
      <div className="code-header">
        <div style={{ minWidth: 0 }}>
          <div className="code-path">{file.path}</div>
          {file.description && (
            <div style={{ fontSize: '0.73rem', color: 'var(--color-ink-faint)', marginTop: 2 }}>
              {file.description}
            </div>
          )}
        </div>
        <div style={{ display: 'flex', gap: 6, flexShrink: 0 }}>
          {editing ? (
            <>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={handleSave}
                disabled={saving}
              >
                <Save size={13} />
                {saving ? 'Saving…' : 'Save'}
              </button>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={() => {
                  setDraft(file.content);
                  setEditing(false);
                }}
              >
                <X size={13} />
                Cancel
              </button>
            </>
          ) : (
            <>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={() => setEditing(true)}
              >
                <Pencil size={13} />
                Edit
              </button>
              <button type="button" className="btn btn-ghost btn-sm" onClick={handleCopy}>
                {copied ? <Check size={13} /> : <Copy size={13} />}
                {copied ? 'Copied' : 'Copy'}
              </button>
            </>
          )}
        </div>
      </div>

      {editing ? (
        <textarea
          className="code-editor"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          spellCheck={false}
          aria-label={`Edit ${file.path}`}
        />
      ) : (
        <pre className="code-pre">
          <code>{file.content}</code>
        </pre>
      )}
    </div>
  );
}
