import { Sparkles } from "lucide-react";

function EditorSelectionMenu({ menu, onAIAssist }) {
  if (!menu) return null;

  return (
    <div
      className="editor-selection-menu"
      role="menu"
      aria-label="Selection actions"
      data-selected-text={menu.text}
      style={{ top: menu.top, left: menu.left }}
      onMouseDown={(event) => event.preventDefault()}
    >
      <button
        type="button"
        className="editor-selection-btn"
        role="menuitem"
        onMouseDown={(event) => event.preventDefault()}
        onClick={() => onAIAssist?.()}
      >
        <Sparkles aria-hidden="true" /> AI assist
      </button>
    </div>
  );
}

export default EditorSelectionMenu;
