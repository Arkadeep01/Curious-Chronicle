function AIPromptInput({
  id,
  name,
  label,
  value = "",
  onChange,
  placeholder = "",
  hint = "",
  maxLength,
  required = false,
  disabled = false,
  multiline = false,
  rows = 3,
  autoFocus = false,
}) {
  const fieldName = name || id;
  const hintId = hint ? `${id}-hint` : undefined;
  const text = value ?? "";
  const commonProps = {
    id,
    name: fieldName,
    value: text,
    onChange,
    placeholder,
    maxLength,
    required,
    disabled,
    autoFocus,
    "aria-describedby": hintId,
    className: multiline ? "ai-input ai-textarea" : "ai-input",
  };

  return (
    <div className="ai-field">
      <div className="ai-field-head">
        <label htmlFor={id} className="ai-field-label">
          {label}
          {required ? (
            <span className="ai-required" aria-hidden="true">
              {" "}
              *
            </span>
          ) : null}
        </label>
        {maxLength ? (
          <span className="ai-char-count" aria-hidden="true">
            {text.length}/{maxLength}
          </span>
        ) : null}
      </div>
      {multiline ? (
        <textarea {...commonProps} rows={rows} />
      ) : (
        <input {...commonProps} type="text" />
      )}
      {hint ? (
        <p id={hintId} className="ai-field-hint">
          {hint}
        </p>
      ) : null}
    </div>
  );
}

export default AIPromptInput;
