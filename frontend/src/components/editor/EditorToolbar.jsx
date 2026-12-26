import { Bold, Heading1, Heading2, Italic, Link2, List, ListOrdered, Pilcrow, Sparkles, Underline } from "lucide-react";

function ToolbarButton({ title, disabled, onMouseDown, onClick, active = false, children }) {
  return (
    <button
      type="button"
      className={`toolbar-btn${active ? " is-active" : ""}`}
      title={title}
      aria-label={title}
      aria-pressed={active}
      disabled={disabled}
      onMouseDown={onMouseDown}
      onClick={onClick}
    >
      {children}
    </button>
  );
}

function EditorToolbar({
  className = "editor-toolbar",
  onFormat,
  onLink,
  onAIAssist,
  disabled = false,
  activeFormats = {},
}) {
  const keepSelection = (event) => {
    event.preventDefault();
  };

  const format = (command, value = null) => {
    if (!disabled) onFormat?.(command, value);
  };

  return (
    <div className={className} role="toolbar" aria-label="Formatting toolbar">
      <ToolbarButton title="Heading 1" disabled={disabled} active={!!activeFormats.h1} onMouseDown={keepSelection} onClick={() => format("formatBlock", "h1")}><Heading1 size={18} aria-hidden="true" /></ToolbarButton>
      <ToolbarButton title="Heading 2" disabled={disabled} active={!!activeFormats.h2} onMouseDown={keepSelection} onClick={() => format("formatBlock", "h2")}><Heading2 size={18} aria-hidden="true" /></ToolbarButton>
      <ToolbarButton title="Paragraph" disabled={disabled} active={!!activeFormats.p} onMouseDown={keepSelection} onClick={() => format("formatBlock", "p")}><Pilcrow size={18} aria-hidden="true" /></ToolbarButton>
      <span className="toolbar-divider" aria-hidden="true" />
      <ToolbarButton title="Bold" disabled={disabled} active={!!activeFormats.bold} onMouseDown={keepSelection} onClick={() => format("bold")}><Bold size={18} aria-hidden="true" /></ToolbarButton>
      <ToolbarButton title="Italic" disabled={disabled} active={!!activeFormats.italic} onMouseDown={keepSelection} onClick={() => format("italic")}><Italic size={18} aria-hidden="true" /></ToolbarButton>
      <ToolbarButton title="Underline" disabled={disabled} active={!!activeFormats.underline} onMouseDown={keepSelection} onClick={() => format("underline")}><Underline size={18} aria-hidden="true" /></ToolbarButton>
      <span className="toolbar-divider" aria-hidden="true" />
      <ToolbarButton title="Bulleted list" disabled={disabled} active={!!activeFormats.ul} onMouseDown={keepSelection} onClick={() => format("insertUnorderedList")}><List size={18} aria-hidden="true" /></ToolbarButton>
      <ToolbarButton title="Numbered list" disabled={disabled} active={!!activeFormats.ol} onMouseDown={keepSelection} onClick={() => format("insertOrderedList")}><ListOrdered size={18} aria-hidden="true" /></ToolbarButton>
      <ToolbarButton title="Insert link" disabled={disabled} active={!!activeFormats.link} onMouseDown={keepSelection} onClick={() => { if (!disabled) onLink?.(); }}><Link2 size={18} aria-hidden="true" /></ToolbarButton>
      <button
        type="button"
        className="ai-btn"
        onMouseDown={keepSelection}
        disabled={disabled}
        onClick={() => { if (!disabled) onAIAssist?.(); }}
      >
        <Sparkles size={16} aria-hidden="true" /> AI assist
      </button>
    </div>
  );
}

export default EditorToolbar;
