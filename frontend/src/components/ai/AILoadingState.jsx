function AILoadingState({
  message = "Generating title suggestions...",
}) {
  return (
    <div className="ai-loading-state" role="status" aria-live="polite">
      <span className="ai-spinner" aria-hidden="true" />
      <div className="ai-loading-copy">
        <p className="ai-loading-title">{message}</p>
        <p className="ai-loading-text">
          Reviewing your topic and context. This usually takes a few seconds.
        </p>
      </div>
      <div className="ai-skeleton-list" aria-hidden="true">
        <span className="ai-skeleton-line" />
        <span className="ai-skeleton-line is-short" />
        <span className="ai-skeleton-line" />
      </div>
    </div>
  );
}

export default AILoadingState;
