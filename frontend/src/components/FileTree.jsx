import React from 'react';
import { FileCode2, FileText, FileJson, FolderGit2 } from 'lucide-react';

function iconFor(path) {
  if (path.endsWith('.java')) return <FileCode2 size={14} />;
  if (path.endsWith('.xml') || path.endsWith('.yml') || path.endsWith('.properties')) {
    return <FileJson size={14} />;
  }
  if (path.includes('.github/')) return <FolderGit2 size={14} />;
  return <FileText size={14} />;
}

export default function FileTree({ files, selectedPath, onSelect }) {
  return (
    <div className="file-tree" role="listbox" aria-label="Generated framework files">
      {files.map((file) => {
        const active = file.path === selectedPath;
        return (
          <button
            key={file.path}
            type="button"
            role="option"
            aria-selected={active}
            className={`file-item ${active ? 'active' : ''}`}
            onClick={() => onSelect(file.path)}
            title={file.path}
          >
            {iconFor(file.path)}
            <span className="file-item-name">{file.path}</span>
          </button>
        );
      })}
    </div>
  );
}
