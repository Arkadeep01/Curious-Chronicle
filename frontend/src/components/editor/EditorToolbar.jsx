import { Link2, Sparkles } from "lucide-react";

function EditorToolbar({
  className = "editor-toolbar",
  onFormat,
  onLink,
  onAIAssist,
  disabled = false,
}) {
  const keepSelection = (event) => {
    event.preventDefault();
  };

  const format = (command, value = null) => {
    if (!disabled) onFormat?.(command, value);
  };

  return (
    <div
      className={className}
      role="toolbar"
      aria-label="Formatting toolbar"
    >
      <button
        type="button"
        className="toolbar-btn"
        title="Heading 1"
        aria-label="Heading 1"
        disabled={disabled}
        onMouseDown={keepSelection}
        onClick={() => format("formatBlock", "h1")}
      >
        H1
      </button>
      <button
        type="button"
        className="toolbar-btn"
        title="Heading 2"
        aria-label="Heading 2"
        disabled={disabled}
        onMouseDown={keepSelection}
        onClick={() => format("formatBlock", "h2")}
      >
        H2
      </button>
      <button
        type="button"
        className="toolbar-btn"
        title="Paragraph"
        aria-label="Paragraph"
        disabled={disabled}
        onMouseDown={keepSelection}
        onClick={() => format("formatBlock", "p")}
      >
        P
      </button>
      <button
        type="button"
        className="toolbar-btn"
        title="Bold"
        aria-label="Bold"
        disabled={disabled}
        onMouseDown={keepSelection}
        onClick={() => format("bold")}
      >
        B
      </button>
      <button
        type="button"
        className="toolbar-btn"
        title="Italic"
        aria-label="Italic"
        disabled={disabled}
        onMouseDown={keepSelection}
        onClick={() => format("italic")}
      >
        I
      </button>
      <button
        type="button"
        className="toolbar-btn"
        title="Underline"
        aria-label="Underline"
        disabled={disabled}
        onMouseDown={keepSelection}
        onClick={() => format("underline")}
      >
        U
      </button>
      <button
        type="button"
        className="toolbar-btn"
        title="Bulleted list"
        aria-label="Bulleted list"
        disabled={disabled}
        onMouseDown={keepSelection}
        onClick={() => format("insertUnorderedList")}
      >
        •
      </button>
      <button
        type="button"
        className="toolbar-btn"
        title="Numbered list"
        aria-label="Numbered list"
        disabled={disabled}
        onMouseDown={keepSelection}
        onClick={() => format("insertOrderedList")}
      >
        1.
      </button>
      <button
        type="button"
        className="toolbar-btn"
        title="Insert link"
        aria-label="Insert link"
        disabled={disabled}
        onMouseDown={keepSelection}
        onClick={() => {
          if (!disabled) onLink?.();
        }}
      >
        <Link2 aria-hidden="true" />
      </button>
      <button
        type="button"
        className="ai-btn"
        onMouseDown={keepSelection}
        disabled={disabled}
        onClick={() => {
          if (!disabled) onAIAssist?.();
        }}
      >
        <Sparkles aria-hidden="true" /> AI assist
      </button>
    </div>
  );
}

export default EditorToolbar;
