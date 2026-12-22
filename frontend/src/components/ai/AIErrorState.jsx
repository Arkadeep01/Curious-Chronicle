function AIErrorState({ error, onRetry, onDismiss }) {
  const message =
    error?.message || "The title suggestions could not be generated.";
  const canRetry = typeof onRetry === "function" && Boolean(error?.retryable);

  return (
    <div className="ai-error-state" role="alert">
      <div className="ai-error-copy">
        <h3>Couldn&apos;t generate titles</h3>
        <p>{message}</p>
      </div>
      <div className="ai-error-actions">
        {canRetry ? (
          <button
            type="button"
            className="ai-btn ai-btn-primary"
            onClick={onRetry}
          >
            Try again
          </button>
        ) : null}
        {typeof onDismiss === "function" ? (
          <button
            type="button"
            className="ai-btn ai-btn-ghost"
            onClick={onDismiss}
          >
            Dismiss
          </button>
        ) : null}
      </div>
    </div>
  );
}

export default AIErrorState;
