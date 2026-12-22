import { TITLE_TONE_OPTIONS } from "./titleOptions";

function AIToneSelector({
  name = "tone",
  value = "professional",
  onChange,
  disabled = false,
}) {
  return (
    <fieldset className="ai-field ai-tone-field" disabled={disabled}>
      <legend className="ai-field-label">Tone</legend>
      <div className="ai-tone-grid">
        {TITLE_TONE_OPTIONS.map((option) => (
          <label
            key={option.value}
            className={`ai-tone-option ${
              value === option.value ? "is-selected" : ""
            }`}
          >
            <input
              type="radio"
              name={name}
              value={option.value}
              checked={value === option.value}
              onChange={() => onChange?.(option.value)}
              disabled={disabled}
            />
            <span>{option.label}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

export default AIToneSelector;
