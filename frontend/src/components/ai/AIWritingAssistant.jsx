import { useEffect, useState } from "react";
import AILoadingState from "./AILoadingState";
import AIErrorState from "./AIErrorState";
import { TITLE_LANGUAGE_OPTIONS, TITLE_TONE_OPTIONS } from "./titleOptions";
import { AI_OUTPUT_LENGTHS, AI_WRITING_MODES } from "../../utils/aiConstants";
import { buildEditorAIContext, selectionIsStale } from "../../utils/aiContext";
import useAIAssistant from "../../hooks/useAIAssistant";

const ACTIONS = [
  { value: "phrase", label: "Generate phrase" },
  { value: "continue", label: "Continue writing" },
  { value: "rewrite", label: "Rewrite selection" },
  { value: "expand", label: "Expand selection" },
  { value: "shorten", label: "Shorten selection" },
  { value: "grammar", label: "Fix grammar" },
  { value: "tone", label: "Change tone" },
];

function labelForAction(action) {
  return ACTIONS.find((item) => item.value === action)?.label || "AI writing";
}

export default function AIWritingAssistant({
  editorRef,
  title = "",
  category = "",
  isOpen,
  onClose,
  initialAction = "phrase",
  initialSelection = null,
}) {
  const assistant = useAIAssistant();
  const [action, setAction] = useState(initialAction);
  const [mode, setMode] = useState("paragraph");
  const [tone, setTone] = useState("professional");
  const [language, setLanguage] = useState("en");
  const [outputLength, setOutputLength] = useState("medium");
  const [instruction, setInstruction] = useState("");
  const [selectionSnapshot, setSelectionSnapshot] = useState(initialSelection);
  const [originalText, setOriginalText] = useState("");
  const [previewText, setPreviewText] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (!isOpen) return;
    /* eslint-disable react-hooks/set-state-in-effect */
    if (initialAction) {
      setAction(initialAction);
    }
    if (initialSelection) {
      setSelectionSnapshot(initialSelection);
      setOriginalText(initialSelection.text || "");
    }
    /* eslint-enable react-hooks/set-state-in-effect */
  }, [isOpen, initialAction, initialSelection]);




  const needsSelection = ["rewrite", "expand", "shorten", "grammar", "tone"].includes(action);

  const refreshSelection = () => {
    const snap = editorRef?.current?.saveSelection?.() || null;
    setSelectionSnapshot(snap);
    setOriginalText(snap?.text || "");
    setNotice(snap?.text ? "Selection captured." : "No text is currently selected.");
  };

  const buildPayload = () => {
    const editor = editorRef?.current;
    const snap = selectionSnapshot && !selectionIsStale(editor, selectionSnapshot)
      ? selectionSnapshot
      : editor?.saveSelection?.() || null;
    if (snap) setSelectionSnapshot(snap);
    return buildEditorAIContext({
      action,
      editor,
      selection: snap,
      instruction,
      title,
      category,
      language,
      tone,
      outputLength,
      mode,
    });
  };

  const handleGenerate = async () => {
    setNotice("");
    const payload = buildPayload();
    if (needsSelection && !payload.selected_text) {
      setNotice("Select text in the editor first, then try again.");
      return;
    }
    if (action === "continue" && !payload.before_text && !payload.selected_text && !payload.title) {
      setNotice("Add some context or place the cursor in the editor before continuing.");
      return;
    }
    setOriginalText(payload.selected_text || originalText);
    const result = await assistant.run(action, payload);
    if (result?.output) setPreviewText(result.output);
  };

  const applyText = (modeApply) => {
    const editor = editorRef?.current;
    const text = previewText;
    if (!editor || !text) return;
    const snap = selectionSnapshot;
    if ((modeApply === "replace" || modeApply === "insert") && snap) {
      const restored = editor.restoreSelection?.(snap);
      if (!restored) {
        setNotice("The original selection changed. Re-select the text and generate again.");
        return;
      }
    }
    let ok = false;
    if (modeApply === "replace") ok = editor.replaceSelectedText(text);
    else if (modeApply === "insert") ok = editor.insertTextAtCursor(text);
    else ok = editor.appendContent(text);
    setNotice(ok ? "AI text applied. You can undo this insertion." : "Could not apply the AI text to the editor.");
    if (ok) {
      setSelectionSnapshot(editor.saveSelection?.() || null);
    }
  };

  const handleUndo = () => {
    const ok = editorRef?.current?.undoLastInsertion?.();
    setNotice(ok ? "Last AI insertion was undone." : "Nothing to undo. Undo only works if the AI insertion was not edited.");
  };

  if (!isOpen) return null;

  return (
    <aside className="ai-writing-panel" aria-label="AI writing assistant">
      <div className="ai-title-panel-header">
        <div>
          <h2>AI writing assistant</h2>
          <p>Generate or refine text, preview it, then apply it only when you approve.</p>
        </div>
        <button type="button" className="ai-btn ai-btn-ghost" onClick={onClose}>Close</button>
      </div>

      <div className="ai-title-form">
        <label className="ai-field">
          <span className="ai-field-label">Action</span>
          <select className="ai-input" value={action} onChange={(e) => setAction(e.target.value)}>
            {ACTIONS.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
          </select>
        </label>

        {action === "phrase" ? (
          <label className="ai-field">
            <span className="ai-field-label">Mode</span>
            <select className="ai-input" value={mode} onChange={(e) => setMode(e.target.value)}>
              {AI_WRITING_MODES.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
            </select>
          </label>
        ) : null}

        <label className="ai-field">
          <span className="ai-field-label">Tone</span>
          <select className="ai-input" value={tone} onChange={(e) => setTone(e.target.value)}>
            {TITLE_TONE_OPTIONS.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
          </select>
        </label>

        <label className="ai-field">
          <span className="ai-field-label">Language</span>
          <select className="ai-input" value={language} onChange={(e) => setLanguage(e.target.value)}>
            {TITLE_LANGUAGE_OPTIONS.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
          </select>
        </label>

        <label className="ai-field">
          <span className="ai-field-label">Length</span>
          <select className="ai-input" value={outputLength} onChange={(e) => setOutputLength(e.target.value)}>
            {AI_OUTPUT_LENGTHS.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
          </select>
        </label>

        <label className="ai-field ai-field-full">
          <span className="ai-field-label">Instruction (optional)</span>
          <textarea className="ai-input ai-textarea" rows={3} value={instruction} maxLength={2000} onChange={(e) => setInstruction(e.target.value)} placeholder="Tell the assistant what you want..." />
        </label>

        <div className="ai-field ai-field-full">
          <div className="ai-context-row">
            <span className="ai-field-label">Selected text</span>
            <button type="button" className="ai-btn ai-btn-ghost" onClick={refreshSelection}>Use current selection</button>
          </div>
          <div className="ai-selected-preview">{(selectionSnapshot?.text || originalText) ? (selectionSnapshot?.text || originalText) : <span className="ai-muted">No selection captured. Use current selection before running selection-based actions.</span>}</div>
        </div>

        <div className="ai-form-actions">
          <button type="button" className="ai-btn ai-btn-primary" onClick={handleGenerate} disabled={assistant.isLoading}>{assistant.isLoading ? "Generating..." : labelForAction(action)}</button>
          <button type="button" className="ai-btn ai-btn-ghost" onClick={assistant.reset} disabled={assistant.isLoading}>Clear</button>
        </div>
      </div>

      <div className="ai-title-output">
        {assistant.isLoading ? <AILoadingState /> : null}
        {!assistant.isLoading && assistant.error ? <AIErrorState error={assistant.error} onRetry={assistant.retry} /> : null}
        {notice ? <p className="ai-status-note">{notice}</p> : null}

        {previewText ? (
          <div className="ai-response-preview">
            <div className="ai-response-heading">
              <div>
                <p className="ai-suggestion-label">Preview</p>
                <h3>{labelForAction(action)}</h3>
              </div>
              <div className="ai-suggestion-meta">
                <span>{assistant.data?.word_count || previewText.trim().split(/\s+/).filter(Boolean).length} words</span>
              </div>
            </div>

            {originalText && action !== "phrase" && action !== "continue" ? (
              <div className="ai-preview-block">
                <p className="ai-suggestion-label">Original</p>
                <div className="ai-preview-text">{originalText}</div>
              </div>
            ) : null}

            <div className="ai-preview-block">
              <p className="ai-suggestion-label">AI suggestion</p>
              <textarea className="ai-input ai-textarea" rows={8} value={previewText} onChange={(e) => setPreviewText(e.target.value)} />
            </div>

            <div className="ai-form-actions ai-form-actions-wrap">
              {(selectionSnapshot?.text || originalText) ? <button type="button" className="ai-btn ai-btn-primary" onClick={() => applyText("replace")}>Replace selection</button> : null}
              <button type="button" className="ai-btn ai-btn-secondary" onClick={() => applyText("insert")}>Insert at cursor</button>
              <button type="button" className="ai-btn ai-btn-secondary" onClick={() => applyText("append")}>Append to end</button>
              <button type="button" className="ai-btn ai-btn-ghost" onClick={() => navigator.clipboard?.writeText(previewText)}>Copy</button>
              <button type="button" className="ai-btn ai-btn-ghost" onClick={handleGenerate} disabled={assistant.isLoading}>Regenerate</button>
              <button type="button" className="ai-btn ai-btn-ghost" onClick={handleUndo}>Undo AI insertion</button>
              <button type="button" className="ai-btn ai-btn-ghost" onClick={() => { setPreviewText(""); assistant.reset(); }}>Discard</button>
            </div>
          </div>
        ) : null}
      </div>
    </aside>
  );
}
