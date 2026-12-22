export const AI_CONTEXT_LIMITS = {
  before: 2500,
  after: 1200,
  selection: 4000,
};

const clamp = (value = "", max = 0) => {
  const text = String(value || "");
  if (!max || text.length <= max) return text;
  return text.slice(text.length - max);
};

const clampForward = (value = "", max = 0) => {
  const text = String(value || "");
  if (!max || text.length <= max) return text;
  return text.slice(0, max);
};

export function buildEditorAIContext({
  action = "phrase",
  editor,
  selection = null,
  instruction = "",
  title = "",
  category = "",
  language = "en",
  tone = "professional",
  outputLength = "medium",
  mode = "paragraph",
} = {}) {
  const liveSelection = selection || null;
  const selectedText = clampForward(
    (liveSelection?.text || editor?.getSelectedText?.() || ""),
    AI_CONTEXT_LIMITS.selection,
  );

  const fullText = String(editor?.getPlainText?.() || "");
  let beforeText = "";
  let afterText = "";

  if (selectedText && fullText) {
    const index = fullText.indexOf(selectedText);
    if (index >= 0) {
      beforeText = clamp(fullText.slice(0, index), AI_CONTEXT_LIMITS.before);
      afterText = clampForward(
        fullText.slice(index + selectedText.length),
        AI_CONTEXT_LIMITS.after,
      );
    } else {
      beforeText = clamp(fullText, AI_CONTEXT_LIMITS.before);
    }
  } else {
    beforeText = clamp(fullText, AI_CONTEXT_LIMITS.before);
  }

  return {
    action,
    mode,
    tone,
    language,
    output_length: outputLength,
    instruction: String(instruction || "").trim(),
    title: String(title || "").trim(),
    category: String(category || "").trim(),
    selected_text: selectedText,
    before_text: beforeText,
    after_text: afterText,
  };
}

export function selectionIsStale(editor, selection) {
  if (!selection) return true;
  const current = String(editor?.getSelectedText?.() || "").trim();
  const expected = String(selection.text || "").trim();
  if (!expected) return true;
  return current !== expected;
}
