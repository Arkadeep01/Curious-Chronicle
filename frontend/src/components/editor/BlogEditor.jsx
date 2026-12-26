import {
  forwardRef,
  useCallback,
  useEffect,
  useId,
  useImperativeHandle,
  useRef,
  useState,
} from "react";
import EditorToolbar from "./EditorToolbar";
import EditorSelectionMenu from "./EditorSelectionMenu";
import AIActionMenu from "../ai/AIActionMenu";
import useEditorSelection from "../../hooks/useEditorSelection";
import { safeExternalUrl } from "../../utils/sanitize";
import {
  applyRangeToSelection,
  captureSelectionSnapshot,
  createContentSignature,
  createHtmlNodes,
  createPlainTextNodes,
  createRangeAtEnd,
  executeEditorCommand,
  focusEditor,
  getNormalizedEditorContent,
  getPlainTextFromEditor,
  getWordCount,
  insertNodesAtEditorEnd,
  insertNodesAtRange,
  isRangeInsideEditor,
} from "../../utils/editorUtils";
import {
  htmlToPlainText,
  normalizeEditorHtml,
  plainTextToHtml,
  sanitizeContent,
} from "../../utils/sanitizeContent";

const BlogEditor = forwardRef(function BlogEditor(
  {
    value = "",
    onChange,
    onWordCountChange,
    onAIAssist,
    onBlur,
    placeholder = "Start writing...",
    ariaLabel = "Blog content editor",
    className = "",
    editorClassName = "",
    toolbarClassName = "editor-toolbar",
    showToolbar = true,
    editorId,
    readOnly = false,
    disabled = false,
    spellCheck = true,
    beforeEditor = null,
  },
  ref
) {
  const generatedId = useId();
  const resolvedEditorId =
    editorId || `blog-editor-${generatedId.replace(/[^a-zA-Z0-9_-]/g, "")}`;

  const editorElementRef = useRef(null);
  const lastEmittedContentRef = useRef(undefined);
  const undoStackRef = useRef([]);
  const canEdit = !readOnly && !disabled;
  const [linkModal, setLinkModal] = useState({ open: false, url: "", text: "", selection: null });
  const [activeFormats, setActiveFormats] = useState({ bold: false, italic: false, underline: false, h1: false, h2: false, p: false, ul: false, ol: false });

  const {
    selectionMenu,
    saveSelection: saveEditorSelection,
    refreshSelection,
    restoreSelection: restoreEditorSelection,
    clearSelection,
    getSelectionState,
    getSavedSelection,
  } = useEditorSelection(editorElementRef, {
    editorId: resolvedEditorId,
    menuEnabled: Boolean(onAIAssist),
  });

  const emitContentChange = useCallback(
    (editor) => {
      if (!editor) return "";
      const content = getNormalizedEditorContent(editor);
      const plainText = htmlToPlainText(content);
      const wordCount = getWordCount(plainText);
      lastEmittedContentRef.current = content;
      onChange?.(content, { plainText, wordCount });
      onWordCountChange?.(wordCount);
      return content;
    },
    [onChange, onWordCountChange]
  );

  const commitInsertion = useCallback(
    ({ editor, range, nodes, mode = "insert", recordUndo = true }) => {
      if (!editor || !nodes || nodes.length === 0) return false;
      if (mode !== "append" && !range) return false;

      const beforeHtml = editor.innerHTML;
      const caretRange =
        mode === "append"
          ? insertNodesAtEditorEnd(editor, nodes)
          : insertNodesAtRange(range, nodes);
      if (!caretRange) return false;

      focusEditor(editor);
      applyRangeToSelection(caretRange);
      refreshSelection();

      if (recordUndo) {
        undoStackRef.current.push({
          beforeHtml,
          afterSignature: createContentSignature(editor.innerHTML),
        });
      } else {
        undoStackRef.current = [];
      }

      emitContentChange(editor);
      return true;
    },
    [emitContentChange, refreshSelection]
  );

  const performInsertion = useCallback(
    ({ mode = "insert", content, format = "plain", recordUndo = true }) => {
      const editor = editorElementRef.current;
      if (!editor || !canEdit) return false;

      if (mode === "append") {
        const html =
          format === "html"
            ? sanitizeContent(content)
            : plainTextToHtml(content);
        const nodes = createHtmlNodes(editor.ownerDocument, html);
        if (nodes.length === 0) return false;
        return commitInsertion({
          editor,
          range: null,
          nodes,
          mode: "append",
          recordUndo,
        });
      }

      const liveSelection = captureSelectionSnapshot(
        editor,
        resolvedEditorId
      );
      const state = getSelectionState();
      let range = null;

      if (liveSelection) {
        range = liveSelection.range.cloneRange();
      } else if (state.status === "valid") {
        range = state.selection.range.cloneRange();
      } else if (state.status === "none") {
        if (mode === "replace") return false;
        range = createRangeAtEnd(editor);
      } else {
        return false;
      }

      if (mode === "replace" && range.collapsed) return false;

      const nodes =
        format === "html"
          ? createHtmlNodes(editor.ownerDocument, content)
          : createPlainTextNodes(editor.ownerDocument, content);
      if (nodes.length === 0) return false;

      return commitInsertion({
        editor,
        range,
        nodes,
        mode: "insert",
        recordUndo,
      });
    },
    [canEdit, commitInsertion, getSelectionState, resolvedEditorId]
  );

  const saveSelection = useCallback(
    () => saveEditorSelection(),
    [saveEditorSelection]
  );

  const restoreSelection = useCallback(
    (snapshot) => restoreEditorSelection(snapshot),
    [restoreEditorSelection]
  );

  const getContent = useCallback(
    () => getNormalizedEditorContent(editorElementRef.current),
    []
  );

  const getPlainText = useCallback(
    () => getPlainTextFromEditor(editorElementRef.current),
    []
  );

  const getSelectedText = useCallback(() => {
    const editor = editorElementRef.current;
    if (!editor) return "";
    const liveSelection = captureSelectionSnapshot(editor, resolvedEditorId);
    if (liveSelection) return liveSelection.text;
    const saved = getSavedSelection();
    return saved?.text || "";
  }, [getSavedSelection, resolvedEditorId]);

  const insertTextAtCursor = useCallback(
    (text) =>
      performInsertion({
        mode: "insert",
        content: text,
        format: "plain",
        recordUndo: true,
      }),
    [performInsertion]
  );

  const insertHtmlAtCursor = useCallback(
    (html) =>
      performInsertion({
        mode: "insert",
        content: html,
        format: "html",
        recordUndo: true,
      }),
    [performInsertion]
  );

  const replaceSelectedText = useCallback(
    (text) =>
      performInsertion({
        mode: "replace",
        content: text,
        format: "plain",
        recordUndo: true,
      }),
    [performInsertion]
  );

  const appendContent = useCallback(
    (content, options = {}) =>
      performInsertion({
        mode: "append",
        content,
        format: options?.format === "html" ? "html" : "plain",
        recordUndo: true,
      }),
    [performInsertion]
  );

  const undoLastInsertion = useCallback(() => {
    const editor = editorElementRef.current;
    if (!editor || !canEdit) return false;
    const stack = undoStackRef.current;
    if (stack.length === 0) return false;

    const record = stack[stack.length - 1];
    if (record.afterSignature !== createContentSignature(editor.innerHTML)) {
      undoStackRef.current = [];
      return false;
    }

    stack.pop();
    editor.innerHTML = record.beforeHtml;
    clearSelection();
    emitContentChange(editor);
    return true;
  }, [canEdit, clearSelection, emitContentChange]);

  const createAIContext = useCallback(
    (snapshot = null) => ({
      editorId: resolvedEditorId,
      editor: editorElementRef.current,
      selection: snapshot,
      selectedText: snapshot?.text || "",
      getContent,
      getPlainText,
      getSelectedText,
      saveSelection,
      restoreSelection,
      insertTextAtCursor,
      insertHtmlAtCursor,
      replaceSelectedText,
      appendContent,
      undoLastInsertion,
    }),
    [
      appendContent,
      getContent,
      getPlainText,
      getSelectedText,
      insertHtmlAtCursor,
      insertTextAtCursor,
      replaceSelectedText,
      resolvedEditorId,
      restoreSelection,
      saveSelection,
      undoLastInsertion,
    ]
  );

  const getRelevantSelection = useCallback(() => {
    const editor = editorElementRef.current;
    if (!editor) return { live: null, state: { status: "none", selection: null } };
    return {
      live: captureSelectionSnapshot(editor, resolvedEditorId),
      state: getSelectionState(),
    };
  }, [getSelectionState, resolvedEditorId]);


  const syncActiveFormats = useCallback(() => {
    const editor = editorElementRef.current;
    if (!editor || typeof document === "undefined") return;
    const selection = window.getSelection?.();
    const node = selection?.anchorNode;
    const inside = node ? editor.contains(node.nodeType === 1 ? node : node.parentNode) : false;
    if (!inside) {
      setActiveFormats((prev) => (prev.bold || prev.italic || prev.underline || prev.h1 || prev.h2 || prev.ul || prev.ol ? { bold:false, italic:false, underline:false, h1:false, h2:false, p:false, ul:false, ol:false } : prev));
      return;
    }
    let block = "p";
    try {
      const val = String(document.queryCommandValue("formatBlock") || "").toLowerCase();
      if (val.includes("h1")) block = "h1";
      else if (val.includes("h2")) block = "h2";
      else block = "p";
    } catch {
      block = "p";
    }
    const anchorNode = node?.nodeType === 1 ? node : node?.parentElement;
    const link = !!anchorNode?.closest?.("a");
    const next = {
      bold: !!document.queryCommandState?.("bold"),
      italic: !!document.queryCommandState?.("italic"),
      underline: !!document.queryCommandState?.("underline"),
      ul: !!document.queryCommandState?.("insertUnorderedList"),
      ol: !!document.queryCommandState?.("insertOrderedList"),
      h1: block === "h1",
      h2: block === "h2",
      p: block === "p",
      link,
    };
    setActiveFormats((prev) => JSON.stringify(prev) === JSON.stringify(next) ? prev : next);
  }, []);

  useEffect(() => {
    document.addEventListener("selectionchange", syncActiveFormats);
    return () => document.removeEventListener("selectionchange", syncActiveFormats);
  }, [syncActiveFormats]);

  const handleFormat = useCallback(
    (command, commandValue = null) => {
      const editor = editorElementRef.current;
      if (!editor || !canEdit) return false;

      const { live, state } = getRelevantSelection();
      const snapshot = live || (state.status === "valid" ? state.selection : null);
      if (!snapshot) return false;

      focusEditor(editor);
      applyRangeToSelection(snapshot.range.cloneRange());

      const executed = executeEditorCommand(editor, command, commandValue);
      if (!executed) return false;

      undoStackRef.current = [];
      refreshSelection();
      emitContentChange(editor);
      syncActiveFormats();
      return true;
    },
    [canEdit, emitContentChange, getRelevantSelection, refreshSelection, syncActiveFormats]
  );

  const handleLink = useCallback(() => {
    const editor = editorElementRef.current;
    if (!editor || !canEdit) return false;

    const { live, state } = getRelevantSelection();
    const snapshot = live || (state.status === "valid" ? state.selection : null);
    if (!snapshot) return false;

    let existingHref = "";
    try {
      const node = snapshot.range?.commonAncestorContainer;
      const el = node?.nodeType === 1 ? node : node?.parentElement;
      const anchor = el?.closest?.("a");
      if (anchor && editor.contains(anchor)) existingHref = anchor.getAttribute("href") || "";
    } catch {
      existingHref = "";
    }

    saveEditorSelection(snapshot);
    setLinkModal({
      open: true,
      url: existingHref,
      text: snapshot.text || "",
      selection: snapshot,
    });
    return true;
  }, [canEdit, getRelevantSelection, saveEditorSelection]);

  const closeLinkModal = useCallback(() => {
    setLinkModal({ open: false, url: "", text: "", selection: null });
    focusEditor(editorElementRef.current);
  }, []);

  const applyLinkFromModal = useCallback(() => {
    const editor = editorElementRef.current;
    if (!editor || !canEdit) return false;
    const url = safeExternalUrl(linkModal.url);
    if (!url) return false;

    const snapshot = linkModal.selection;
    focusEditor(editor);
    if (snapshot?.range) {
      applyRangeToSelection(snapshot.range.cloneRange());
    } else {
      restoreEditorSelection();
    }

    const executed = executeEditorCommand(editor, "createLink", url);
    if (!executed) return false;
    undoStackRef.current = [];
    refreshSelection();
    emitContentChange(editor);
    setLinkModal({ open: false, url: "", text: "", selection: null });
    return true;
  }, [canEdit, emitContentChange, linkModal.selection, linkModal.url, refreshSelection, restoreEditorSelection]);

  const removeLinkFromModal = useCallback(() => {
    const editor = editorElementRef.current;
    if (!editor || !canEdit) return false;
    const snapshot = linkModal.selection;
    focusEditor(editor);
    if (snapshot?.range) {
      applyRangeToSelection(snapshot.range.cloneRange());
    } else {
      restoreEditorSelection();
    }
    const executed = executeEditorCommand(editor, "unlink");
    if (!executed) return false;
    undoStackRef.current = [];
    refreshSelection();
    emitContentChange(editor);
    setLinkModal({ open: false, url: "", text: "", selection: null });
    return true;
  }, [canEdit, emitContentChange, linkModal.selection, refreshSelection, restoreEditorSelection]);

  const handleToolbarAIAssist = useCallback(() => {
    if (!onAIAssist) return;
    const { live, state } = getRelevantSelection();
    const snapshot = live || (state.status === "valid" ? state.selection : null);
    onAIAssist(createAIContext(snapshot));
  }, [createAIContext, getRelevantSelection, onAIAssist]);

  const getSelectionSnapshot = useCallback(() => {
    const { live, state } = getRelevantSelection();
    return (
      (live && !live.collapsed ? live : null) ||
      (state.status === "valid" ? state.selection : null) ||
      getSavedSelection() ||
      live
    );
  }, [getRelevantSelection, getSavedSelection]);

  const handleSelectionAIAssist = useCallback(() => {
    if (!onAIAssist) return;
    onAIAssist(createAIContext(getSelectionSnapshot()));
  }, [createAIContext, getSelectionSnapshot, onAIAssist]);

  const handleSelectionAction = useCallback(
    (action) => {
      if (!onAIAssist) return;
      const snapshot = getSelectionSnapshot();
      onAIAssist({ ...createAIContext(snapshot), action, source: "selection-menu" });
    },
    [createAIContext, getSelectionSnapshot, onAIAssist]
  );


  const handleInput = useCallback(
    (event) => {
      const editor = editorElementRef.current || event.currentTarget;
      if (!editor) return;
      undoStackRef.current = [];
      refreshSelection();
      emitContentChange(editor);
      syncActiveFormats();
    },
    [emitContentChange, refreshSelection, syncActiveFormats]
  );

  const resolveRangeForPasteOrDrop = useCallback(
    (editor) => {
      const { live, state } = getRelevantSelection();
      if (live) return live.range.cloneRange();
      if (state.status === "valid") return state.selection.range.cloneRange();
      if (state.status === "none") return createRangeAtEnd(editor);
      return null;
    },
    [getRelevantSelection]
  );

  const handlePaste = useCallback(
    (event) => {
      const editor = editorElementRef.current;
      if (!editor || !canEdit) return;

      const html = event.clipboardData?.getData("text/html");
      if (!html) return;
      event.preventDefault();

      const range = resolveRangeForPasteOrDrop(editor);
      if (!range) return;

      let nodes = createHtmlNodes(editor.ownerDocument, html);
      if (nodes.length === 0) {
        const plainText = event.clipboardData?.getData("text/plain") || "";
        nodes = createPlainTextNodes(editor.ownerDocument, plainText);
      }
      if (nodes.length === 0) return;

      commitInsertion({
        editor,
        range,
        nodes,
        recordUndo: false,
      });
    },
    [canEdit, commitInsertion, resolveRangeForPasteOrDrop]
  );

  const handleDrop = useCallback(
    (event) => {
      const editor = editorElementRef.current;
      if (!editor || !canEdit) return;

      const html = event.dataTransfer?.getData("text/html");
      if (!html) return;
      event.preventDefault();

      const doc = editor.ownerDocument;
      let range = null;
      try {
        if (typeof doc.caretRangeFromPoint === "function") {
          range = doc.caretRangeFromPoint(event.clientX, event.clientY);
        } else if (typeof doc.caretPositionFromPoint === "function") {
          const position = doc.caretPositionFromPoint(
            event.clientX,
            event.clientY
          );
          if (position) {
            range = doc.createRange();
            range.setStart(position.offsetNode, position.offset);
            range.collapse(true);
          }
        }
      } catch {
        range = null;
      }

      if (!range || !isRangeInsideEditor(editor, range)) {
        range = resolveRangeForPasteOrDrop(editor);
      }
      if (!range) return;

      let nodes = createHtmlNodes(editor.ownerDocument, html);
      if (nodes.length === 0) {
        const plainText = event.dataTransfer?.getData("text/plain") || "";
        nodes = createPlainTextNodes(editor.ownerDocument, plainText);
      }
      if (nodes.length === 0) return;

      commitInsertion({
        editor,
        range,
        nodes,
        recordUndo: false,
      });
    },
    [canEdit, commitInsertion, resolveRangeForPasteOrDrop]
  );

  const handleBlur = useCallback(
    (event) => {
      onBlur?.(event);
    },
    [onBlur]
  );

  useImperativeHandle(
    ref,
    () => ({
      getContent,
      getPlainText,
      getSelectedText,
      saveSelection,
      restoreSelection,
      insertTextAtCursor,
      insertHtmlAtCursor,
      replaceSelectedText,
      appendContent,
      undoLastInsertion,
      focus: () => {
        focusEditor(editorElementRef.current);
      },
    }),
    [
      appendContent,
      getContent,
      getPlainText,
      getSelectedText,
      insertHtmlAtCursor,
      insertTextAtCursor,
      replaceSelectedText,
      restoreSelection,
      saveSelection,
      undoLastInsertion,
    ]
  );

  useEffect(() => {
    try {
      if (
        typeof document !== "undefined" &&
        typeof document.execCommand === "function"
      ) {
        document.execCommand("styleWithCSS", false, false);
      }
    } catch {
      return;
    }
  }, []);

  useEffect(() => {
    const editor = editorElementRef.current;
    if (!editor) return;

    const incoming = normalizeEditorHtml(value ?? "");
    if (incoming === lastEmittedContentRef.current) return;

    const current = getNormalizedEditorContent(editor);
    if (incoming === current) {
      lastEmittedContentRef.current = incoming;
      return;
    }

    editor.innerHTML = incoming;
    lastEmittedContentRef.current = incoming;
    undoStackRef.current = [];
    clearSelection();
    onWordCountChange?.(getWordCount(htmlToPlainText(incoming)));
  }, [clearSelection, onWordCountChange, value]);

  const wrapperClassName = ["blog-editor", className]
    .filter(Boolean)
    .join(" ");

  return (
    <div className={wrapperClassName} data-blog-editor={resolvedEditorId}>
      {showToolbar ? (
        <EditorToolbar
          className={toolbarClassName}
          onFormat={handleFormat}
          onLink={handleLink}
          onAIAssist={onAIAssist ? handleToolbarAIAssist : undefined}
          disabled={!canEdit}
          activeFormats={activeFormats}
        />
      ) : null}

      {beforeEditor}

      <div
        ref={editorElementRef}
        id={resolvedEditorId}
        data-editor-id={resolvedEditorId}
        className={["blog-editor-surface", editorClassName]
          .filter(Boolean)
          .join(" ")}
        contentEditable={canEdit}
        suppressContentEditableWarning
        role="textbox"
        aria-multiline="true"
        aria-label={ariaLabel}
        aria-placeholder={placeholder}
        data-placeholder={placeholder}
        spellCheck={spellCheck}
        onInput={handleInput}
        onPaste={handlePaste}
        onDrop={handleDrop}
        onBlur={handleBlur}
      />

      {onAIAssist ? (
        <AIActionMenu
          menu={selectionMenu}
          onOpen={handleSelectionAIAssist}
          onAction={handleSelectionAction}
        />
      ) : null}

      {linkModal.open ? (
        <div className="editor-link-modal-backdrop" role="presentation" onMouseDown={(e)=>{ if(e.target===e.currentTarget) closeLinkModal(); }}>
          <div className="editor-link-modal" role="dialog" aria-modal="true" aria-label="Insert link">
            <h3 className="editor-link-modal-title">Insert link</h3>
            {linkModal.text ? <p className="editor-link-modal-hint">Selected text: <strong>{linkModal.text}</strong></p> : null}
            <label className="editor-link-modal-label">
              URL
              <input
                type="url"
                className="setting-input"
                placeholder="https://example.com"
                value={linkModal.url}
                onChange={(e)=>setLinkModal((prev)=>({ ...prev, url: e.target.value }))}
                onKeyDown={(e)=>{ if(e.key==='Enter'){ e.preventDefault(); applyLinkFromModal(); } if(e.key==='Escape'){ e.preventDefault(); closeLinkModal(); } }}
                autoFocus
              />
            </label>
            <p className="editor-link-modal-help">Use a safe http(s) link.</p>
            <div className="editor-link-modal-actions">
              <button type="button" className="ai-btn ai-btn-secondary" onMouseDown={(e)=>e.preventDefault()} onClick={removeLinkFromModal}>Remove link</button>
              <div style={{display:'flex', gap:8}}>
                <button type="button" className="ai-btn ai-btn-secondary" onMouseDown={(e)=>e.preventDefault()} onClick={closeLinkModal}>Cancel</button>
                <button type="button" className="publish-btn" style={{height:38}} onMouseDown={(e)=>e.preventDefault()} onClick={applyLinkFromModal}>Apply link</button>
              </div>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
});

export default BlogEditor;
