import AuthenticatedImage from './AuthenticatedImage';

export default function AIImagePreview({ images = [], selectedId = null, onSelect, onAccept, onDelete, busy = false }) {
  if (!images.length) return null;
  return (
    <div className="ai-image-grid">
      {images.map((img) => (
        <div key={img.id || img.reference_id} className={`ai-image-card ${selectedId === img.id ? 'is-selected' : ''}`}>
          <button type="button" className="ai-image-select" onClick={() => onSelect?.(img)} aria-label="Select generated image">
            <AuthenticatedImage src={img.url} alt="AI generated preview" loading="lazy" />
          </button>
          <div className="ai-image-meta">
            <span>{img.width || '?'}?{img.height || '?'}</span>
            <span>{img.aspect_ratio || ''}</span>
          </div>
          <div className="ai-image-actions">
            <button type="button" className="ai-btn ai-btn-secondary" disabled={busy} onClick={() => onAccept?.(img)}>Use as cover</button>
            <button type="button" className="ai-btn ai-btn-ghost" disabled={busy} onClick={() => onDelete?.(img)}>Discard</button>
          </div>
        </div>
      ))}
    </div>
  );
}
