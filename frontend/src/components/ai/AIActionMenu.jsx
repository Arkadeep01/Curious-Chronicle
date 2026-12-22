import { Sparkles } from "lucide-react";

const ACTIONS = [
  { action: "rewrite", label: "Rewrite" },
  { action: "expand", label: "Expand" },
  { action: "shorten", label: "Shorten" },
  { action: "grammar", label: "Fix grammar" },
  { action: "tone", label: "Change tone" },
  { action: "continue", label: "Continue" },
];

function AIActionMenu({ menu, onAction, onOpen }) {
  if (!menu) return null;

  return (
    <div
      className="editor-selection-menu ai-action-menu"
      role="menu"
      aria-label="AI writing actions"
      data-selected-text={menu.text}
      style={{ top: menu.top, left: menu.left }}
      onMouseDown={(event) => event.preventDefault()}
    >
      <button
        type="button"
        className="editor-selection-btn"
        role="menuitem"
        onMouseDown={(event) => event.preventDefault()}
        onClick={() => onOpen?.()}
        title="Open AI writing assistant"
      >
        <Sparkles aria-hidden="true" /> AI
      </button>
      {ACTIONS.map((item) => (
        <button
          key={item.action}
          type="button"
          className="editor-selection-btn ai-action-menu-btn"
          role="menuitem"
          onMouseDown={(event) => event.preventDefault()}
          onClick={() => onAction?.(item.action)}
        >
          {item.label}
        </button>
      ))}
    </div>
  );
}

export default AIActionMenu;
