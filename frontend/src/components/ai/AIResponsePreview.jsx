import { TITLE_TONE_LABELS } from "./titleOptions";

function AIResponsePreview({
  suggestions = [],
  appliedTitle = "",
  copiedIndex = -1,
  onUseTitle,
  onCopy,
  disabled = false,
}) {
  if (!suggestions.length) return null;

  return (
    <div className="ai-response-preview">
      <div className="ai-response-heading">
        <h3>Title suggestions</h3>
        <span className="ai-response-count">
          {suggestions.length}{" "}
          {suggestions.length === 1 ? "option" : "options"}
        </span>
      </div>
      <ul className="ai-suggestion-list">
        {suggestions.map((suggestion, index) => {
          const title =
            typeof suggestion === "string" ? suggestion : suggestion.title;
          const tone =
            typeof suggestion === "string" ? "" : suggestion.tone || "";
          const characterCount =
            typeof suggestion === "string"
              ? title.length
              : suggestion.character_count ?? title.length;
          const isApplied = appliedTitle === title;
          const isCopied = copiedIndex === index;

          return (
            <li
              key={`${title}-${index}`}
              className={`ai-suggestion-card ${isApplied ? "is-applied" : ""}`}
            >
              <div className="ai-suggestion-main">
                <p className="ai-suggestion-title">{title}</p>
                <div className="ai-suggestion-meta">
                  {tone ? (
                    <span className="ai-suggestion-tone">
                      {TITLE_TONE_LABELS[tone] || tone}
                    </span>
                  ) : null}
                  <span>{characterCount} characters</span>
                </div>
              </div>
              <div className="ai-suggestion-actions">
                {typeof onCopy === "function" ? (
                  <button
                    type="button"
                    className="ai-btn ai-btn-ghost"
                    onClick={() => onCopy(title, index)}
                    disabled={disabled}
                    aria-label={`Copy title: ${title}`}
                  >
                    {isCopied ? "Copied" : "Copy"}
                  </button>
                ) : null}
                {typeof onUseTitle === "function" ? (
                  <button
                    type="button"
                    className="ai-btn ai-btn-secondary"
                    onClick={() => onUseTitle(title)}
                    disabled={disabled || isApplied}
                    aria-label={`Use title: ${title}`}
                  >
                    {isApplied ? "Applied" : "Use Title"}
                  </button>
                ) : null}
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

export default AIResponsePreview;
