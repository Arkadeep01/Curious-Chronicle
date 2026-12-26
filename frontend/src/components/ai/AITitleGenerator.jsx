import { useEffect, useId, useRef, useState } from "react";

import useAIGeneration from "../../hooks/useAIGeneration";
import AIErrorState from "./AIErrorState";
import AILoadingState from "./AILoadingState";
import AIPromptInput from "./AIPromptInput";
import AIResponsePreview from "./AIResponsePreview";
import AIToneSelector from "./AIToneSelector";
import {
  TITLE_LANGUAGE_OPTIONS,
  TITLE_TONE_LABELS,
} from "./titleOptions";

const SUGGESTION_COUNTS = [1, 2, 3, 4, 5, 6, 7, 8];
const DEFAULT_TONE = "professional";
const DEFAULT_LANGUAGE = "en";
const DEFAULT_SUGGESTION_COUNT = 5;

const normalizeSuggestionCount = (value) => {
  const count = Number(value);
  return Number.isInteger(count) && count >= 1 && count <= 8
    ? count
    : DEFAULT_SUGGESTION_COUNT;
};

const normalizeLanguage = (value) =>
  TITLE_LANGUAGE_OPTIONS.some((option) => option.value === value)
    ? value
    : DEFAULT_LANGUAGE;

const normalizeTone = (value) =>
  TITLE_TONE_LABELS[value] ? value : DEFAULT_TONE;

const normalizeKeywordsValue = (value) => {
  const rawItems = Array.isArray(value)
    ? value
    : String(value || "").split(/[,;\n]+/);
  const seen = new Set();
  const keywords = [];

  for (const item of rawItems) {
    if (typeof item !== "string") continue;
    const keyword = item.replace(/\s+/g, " ").trim();
    if (!keyword) continue;
    const key = keyword.toLowerCase();
    if (seen.has(key)) continue;
    seen.add(key);
    keywords.push(keyword);
    if (keywords.length >= 15) break;
  }

  const joined = keywords.join(", ");
  if (joined.length <= 300) return joined;
  const truncated = joined.slice(0, 300);
  const lastComma = truncated.lastIndexOf(",");
  return (lastComma > 0 ? truncated.slice(0, lastComma) : truncated).trim();
};

const clampText = (value, maxLength) =>
  String(value || "").slice(0, maxLength);

const createInitialForm = ({
  defaultTopic,
  existingTitle,
  content,
  category,
  keywords,
  targetAudience,
  language,
  tone,
  numberOfSuggestions,
}) => ({
  topic: clampText(defaultTopic || existingTitle, 300),
  existing_title: clampText(existingTitle, 200),
  content: clampText(content, 6000),
  category: clampText(category, 100),
  keywords: normalizeKeywordsValue(keywords),
  target_audience: clampText(targetAudience, 200),
  language: normalizeLanguage(language),
  tone: normalizeTone(tone),
  number_of_suggestions: String(
    normalizeSuggestionCount(numberOfSuggestions),
  ),
});

async function copyTextToClipboard(text) {
  if (typeof navigator !== "undefined" && navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(text);
    return;
  }
  if (typeof document === "undefined") {
    throw new Error("Clipboard is unavailable.");
  }
  const textarea = document.createElement("textarea");
  textarea.value = text;
  textarea.setAttribute("readonly", "");
  textarea.style.position = "fixed";
  textarea.style.opacity = "0";
  document.body.appendChild(textarea);
  textarea.select();
  let copied = false;
  try {
    copied = Boolean(document.execCommand?.("copy"));
  } finally {
    textarea.remove();
  }
  if (!copied) {
    throw new Error("Copy failed.");
  }
}

function AITitleGenerator({
  defaultTopic = "",
  existingTitle = "",
  content = "",
  getContent,
  category = "",
  keywords = "",
  targetAudience = "",
  language = DEFAULT_LANGUAGE,
  tone = DEFAULT_TONE,
  numberOfSuggestions = DEFAULT_SUGGESTION_COUNT,
  onUseTitle,
  onClose,
  disabled = false,
  embedded = false,
}) {
  const [isOpen, setIsOpen] = useState(embedded);
  const [formError, setFormError] = useState("");
  const [appliedTitle, setAppliedTitle] = useState("");
  const [copiedIndex, setCopiedIndex] = useState(-1);
  const [copyNotice, setCopyNotice] = useState("");
  const copyTimerRef = useRef(null);
  const generated = useAIGeneration();
  const rawId = useId();
  const baseId = `ai-title-${rawId.replace(/:/g, "")}`;

  const [form, setForm] = useState(() =>
    createInitialForm({
      defaultTopic,
      existingTitle,
      content,
      category,
      keywords,
      targetAudience,
      language,
      tone,
      numberOfSuggestions,
    }),
  );

  useEffect(
    () => () => {
      if (copyTimerRef.current) clearTimeout(copyTimerRef.current);
    },
    [],
  );

  const clearCopyTimer = () => {
    if (copyTimerRef.current) {
      clearTimeout(copyTimerRef.current);
      copyTimerRef.current = null;
    }
  };

  const handleOpen = () => {
    clearCopyTimer();
    generated.reset();
    const liveContent =
      typeof getContent === "function" ? getContent() : content;
    setForm(
      createInitialForm({
        defaultTopic,
        existingTitle,
        content: liveContent,
        category,
        keywords,
        targetAudience,
        language,
        tone,
        numberOfSuggestions,
      }),
    );
    setFormError("");
    setAppliedTitle("");
    setCopiedIndex(-1);
    setCopyNotice("");
    setIsOpen(true);
  };

  const handleClose = () => {
    clearCopyTimer();
    generated.reset();
    setFormError("");
    setAppliedTitle("");
    setCopiedIndex(-1);
    setCopyNotice("");
    if (!embedded) setIsOpen(false);
    onClose?.();
  };

  const handleFormChange = (event) => {
    const { name, value } = event.target;
    setForm((previous) => ({ ...previous, [name]: value }));
    if (formError) setFormError("");
  };

  const handleToneChange = (nextTone) => {
    setForm((previous) => ({
      ...previous,
      tone: normalizeTone(nextTone),
    }));
    if (formError) setFormError("");
  };

  const buildPayload = () => {
    const payload = {
      topic: form.topic.trim().slice(0, 300),
      language: normalizeLanguage(form.language),
      tone: normalizeTone(form.tone),
      number_of_suggestions: Number(form.number_of_suggestions),
    };
    const optional = {
      existing_title: form.existing_title.trim().slice(0, 200),
      content: form.content.trim().slice(0, 6000),
      category: form.category.trim().slice(0, 100),
      keywords: normalizeKeywordsValue(form.keywords),
      target_audience: form.target_audience.trim().slice(0, 200),
    };
    Object.entries(optional).forEach(([key, value]) => {
      if (value) payload[key] = value;
    });
    return payload;
  };

  const handleGenerate = async (event) => {
    event?.preventDefault?.();
    if (generated.isLoading || disabled) return;

    if (!form.topic.trim()) {
      setFormError("Enter a topic before generating title suggestions.");
      return;
    }
    const count = Number(form.number_of_suggestions);
    if (!Number.isInteger(count) || count < 1 || count > 8) {
      setFormError("Choose between 1 and 8 title suggestions.");
      return;
    }

    clearCopyTimer();
    setFormError("");
    setAppliedTitle("");
    setCopiedIndex(-1);
    setCopyNotice("");
    await generated.run(buildPayload());
  };

  const handleRegenerate = () => {
    handleGenerate();
  };

  const handleFormKeyDown = (event) => {
    const target = event.target;
    if (
      event.key === "Enter" &&
      target?.tagName === "INPUT" &&
      target.type !== "radio"
    ) {
      event.preventDefault();
      handleGenerate();
    }
  };

  const handleUseTitle = (title) => {
    if (typeof onUseTitle !== "function" || !title) return;
    onUseTitle(title);
    setAppliedTitle(title);
  };

  const handleCopy = async (title, index) => {
    clearCopyTimer();
    try {
      await copyTextToClipboard(title);
      setCopiedIndex(index);
      setCopyNotice("Title copied to clipboard.");
      copyTimerRef.current = setTimeout(() => {
        setCopiedIndex(-1);
        copyTimerRef.current = null;
      }, 2000);
    } catch {
      setCopiedIndex(-1);
      setCopyNotice("Couldn't copy the title. Select it and copy manually.");
    }
  };

  const handleDismissError = () => {
    generated.reset();
    setAppliedTitle("");
    setCopyNotice("");
  };

  const quota = generated.data?.quota;
  const remainingQuota =
    quota && typeof quota.remaining === "number"
      ? quota.remaining
      : generated.data?.remaining_quota;
  const quotaLimit =
    quota && typeof quota.limit === "number" ? quota.limit : null;
  const quotaSummary =
    typeof remainingQuota === "number"
      ? quotaLimit !== null
        ? `${remainingQuota} of ${quotaLimit} text generations remaining today.`
        : `${remainingQuota} text generations remaining today.`
      : "";

  const panelId = `${baseId}-panel`;
  const headingId = `${baseId}-heading`;
  const topicId = `${baseId}-topic`;
  const languageId = `${baseId}-language`;
  const countId = `${baseId}-count`;
  const suggestions = generated.suggestions;
  const hasResults =
    !generated.isLoading && !generated.error && Boolean(generated.data);

  return (
    <div className="ai-title-generator">
      {!embedded ? (
      <button
        type="button"
        className={`ai-title-trigger ${isOpen ? "is-open" : ""}`}
        onClick={isOpen ? handleClose : handleOpen}
        aria-expanded={isOpen}
        aria-controls={panelId}
        disabled={disabled}
      >
        Generate title with AI
      </button>
      ) : null}

      {(isOpen || embedded) ? (
        <section
          id={panelId}
          className="ai-title-panel"
          aria-labelledby={headingId}
        >
          <div className="ai-title-panel-header">
            <div>
              <h2 id={headingId}>AI title suggestions</h2>
              <p>
                Use your topic and post context to draft title options you can
                review, copy, or apply.
              </p>
            </div>
            {!embedded ? (
            <button
              type="button"
              className="ai-btn ai-btn-ghost ai-panel-close"
              onClick={handleClose}
              aria-label="Close AI title generator"
            >
              Close
            </button>
            ) : null}
          </div>

          <div
            className="ai-title-form"
            role="group"
            aria-label="Title generation inputs"
            onKeyDown={handleFormKeyDown}
          >
            <div className="ai-title-form-primary">
              <AIPromptInput
                id={topicId}
                name="topic"
                label="Topic"
                value={form.topic}
                onChange={handleFormChange}
                placeholder="What is your post about?"
                hint="Describe the main idea in a sentence or two."
                maxLength={300}
                required
                multiline
                rows={2}
                disabled={generated.isLoading}
                autoFocus
              />

              <AIToneSelector
                value={form.tone}
                onChange={handleToneChange}
                disabled={generated.isLoading}
              />

              <div className="ai-title-form-options">
                <div className="ai-field ai-select-field">
                  <label htmlFor={languageId} className="ai-field-label">
                    Language
                  </label>
                  <select
                    id={languageId}
                    name="language"
                    className="ai-input ai-select"
                    value={form.language}
                    onChange={handleFormChange}
                    disabled={generated.isLoading}
                  >
                    {TITLE_LANGUAGE_OPTIONS.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="ai-field ai-select-field">
                  <label htmlFor={countId} className="ai-field-label">
                    Number of suggestions
                  </label>
                  <select
                    id={countId}
                    name="number_of_suggestions"
                    className="ai-input ai-select"
                    value={form.number_of_suggestions}
                    onChange={handleFormChange}
                    disabled={generated.isLoading}
                  >
                    {SUGGESTION_COUNTS.map((count) => (
                      <option key={count} value={String(count)}>
                        {count} {count === 1 ? "suggestion" : "suggestions"}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            </div>

            <details className="ai-context-details">
              <summary>Add context (optional)</summary>
              <p className="ai-context-hint">
                Context helps tailor suggestions to your draft. Only the fields
                you fill in are sent.
              </p>
              <div className="ai-context-grid">
                <AIPromptInput
                  id={`${baseId}-existing-title`}
                  name="existing_title"
                  label="Existing title"
                  value={form.existing_title}
                  onChange={handleFormChange}
                  placeholder="Current working title"
                  maxLength={200}
                  disabled={generated.isLoading}
                />
                <AIPromptInput
                  id={`${baseId}-category`}
                  name="category"
                  label="Category"
                  value={form.category}
                  onChange={handleFormChange}
                  placeholder="e.g. Technology"
                  maxLength={100}
                  disabled={generated.isLoading}
                />
                <AIPromptInput
                  id={`${baseId}-keywords`}
                  name="keywords"
                  label="Keywords"
                  value={form.keywords}
                  onChange={handleFormChange}
                  placeholder="remote work, productivity"
                  hint="Up to 15 comma-separated keywords."
                  maxLength={300}
                  disabled={generated.isLoading}
                />
                <AIPromptInput
                  id={`${baseId}-audience`}
                  name="target_audience"
                  label="Target audience"
                  value={form.target_audience}
                  onChange={handleFormChange}
                  placeholder="e.g. engineering leaders"
                  maxLength={200}
                  disabled={generated.isLoading}
                />
                <div className="ai-context-content">
                  <AIPromptInput
                    id={`${baseId}-content`}
                    name="content"
                    label="Current draft content"
                    value={form.content}
                    onChange={handleFormChange}
                    placeholder="Draft excerpt or notes"
                    hint="Uses the first 6,000 characters of your current draft."
                    maxLength={6000}
                    disabled={generated.isLoading}
                    multiline
                    rows={4}
                  />
                </div>
              </div>
            </details>

            {formError ? (
              <p className="ai-form-error" role="alert">
                {formError}
              </p>
            ) : null}

            <div className="ai-form-actions">
              <button
                type="button"
                className="ai-btn ai-btn-primary"
                onClick={handleGenerate}
                disabled={generated.isLoading || disabled}
              >
                {generated.isLoading ? "Generating..." : "Generate titles"}
              </button>
              <button
                type="button"
                className="ai-btn ai-btn-ghost"
                onClick={handleClose}
                disabled={disabled}
              >
                Cancel
              </button>
            </div>
          </div>

          <div className="ai-title-output">
            {generated.isLoading ? <AILoadingState /> : null}

            {!generated.isLoading && generated.error ? (
              <AIErrorState
                error={generated.error}
                onRetry={generated.retry}
                onDismiss={handleDismissError}
              />
            ) : null}

            {hasResults ? (
              <>
                <div className="ai-results-toolbar">
                  <div>
                    <p className="ai-results-summary">
                      {suggestions.length}{" "}
                      {suggestions.length === 1 ? "suggestion" : "suggestions"}{" "}
                      ready for review.
                    </p>
                    {quotaSummary ? (
                      <p className="ai-quota-summary">{quotaSummary}</p>
                    ) : null}
                  </div>
                  <button
                    type="button"
                    className="ai-btn ai-btn-secondary"
                    onClick={handleRegenerate}
                    disabled={generated.isLoading || disabled}
                  >
                    Regenerate
                  </button>
                </div>

                <AIResponsePreview
                  suggestions={suggestions}
                  appliedTitle={appliedTitle}
                  copiedIndex={copiedIndex}
                  onCopy={handleCopy}
                  onUseTitle={
                    typeof onUseTitle === "function" ? handleUseTitle : undefined
                  }
                  disabled={generated.isLoading}
                />

                <div className="ai-results-footer">
                  <div className="ai-result-messages">
                    {appliedTitle ? (
                      <p className="ai-status-message" role="status">
                        Title applied to your post.
                      </p>
                    ) : null}
                    {copyNotice ? (
                      <p className="ai-status-message" role="status">
                        {copyNotice}
                      </p>
                    ) : null}
                  </div>
                  <button
                    type="button"
                    className="ai-btn ai-btn-ghost"
                    onClick={handleClose}
                  >
                    Discard suggestions
                  </button>
                </div>
              </>
            ) : null}

            {!generated.isLoading && !generated.error && !generated.data ? (
              <p className="ai-empty-hint">
                Fill in a topic, choose a tone, and generate up to 8 title
                suggestions. Nothing is saved or published until you apply a
                title.
              </p>
            ) : null}
          </div>
        </section>
      ) : null}
    </div>
  );
}

export default AITitleGenerator;
