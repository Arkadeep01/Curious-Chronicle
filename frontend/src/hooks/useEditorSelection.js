import { useCallback, useEffect, useRef, useState } from "react";
import {
  applyRangeToSelection,
  captureSelectionSnapshot,
  focusEditor,
  isSelectionSnapshotValid,
} from "../utils/editorUtils";

function buildSelectionMenuState(snapshot) {
  if (!snapshot || snapshot.collapsed || !snapshot.text.trim()) return null;
  const rect = snapshot.range.getBoundingClientRect?.() || {
    top: 0,
    left: 0,
    width: 0,
  };
  const viewportW = typeof window !== "undefined" ? window.innerWidth : 1200;
  const viewportH = typeof window !== "undefined" ? window.innerHeight : 800;
  const approxHalfWidth = 260;
  const desiredTop = rect.top > 96 ? rect.top - 52 : rect.bottom + 10;
  const top = Math.min(Math.max(8, desiredTop), Math.max(8, viewportH - 56));
  const left = Math.min(
    Math.max(approxHalfWidth, rect.left + rect.width / 2),
    Math.max(approxHalfWidth, viewportW - approxHalfWidth)
  );
  return {
    text: snapshot.text,
    top,
    left,
  };
}

export default function useEditorSelection(
  editorRef,
  { editorId = "", menuEnabled = true } = {}
) {
  const savedSelectionRef = useRef(null);
  const selectionMenuRef = useRef(null);
  const [selectionMenu, setSelectionMenu] = useState(null);

  const getEditor = useCallback(
    () => editorRef?.current || null,
    [editorRef]
  );

  const updateMenu = useCallback(
    (snapshot) => {
      const nextMenu = menuEnabled
        ? buildSelectionMenuState(snapshot)
        : null;
      const previous = selectionMenuRef.current;
      if (
        (previous === null && nextMenu === null) ||
        (previous &&
          nextMenu &&
          previous.text === nextMenu.text &&
          previous.top === nextMenu.top &&
          previous.left === nextMenu.left)
      ) {
        return;
      }
      selectionMenuRef.current = nextMenu;
      setSelectionMenu(nextMenu);
    },
    [menuEnabled]
  );

  const getSelectionState = useCallback(() => {
    const editor = getEditor();
    const saved = savedSelectionRef.current;
    if (!saved) return { status: "none", selection: null };
    if (!editor || !isSelectionSnapshotValid(saved, editor, editorId)) {
      return { status: "stale", selection: null };
    }
    return { status: "valid", selection: saved };
  }, [editorId, getEditor]);

  const getSavedSelection = useCallback(() => {
    return getSelectionState().selection;
  }, [getSelectionState]);

  const saveSelection = useCallback(() => {
    const editor = getEditor();
    const snapshot = captureSelectionSnapshot(editor, editorId);
    if (!snapshot) return null;
    savedSelectionRef.current = snapshot;
    updateMenu(snapshot);
    return snapshot;
  }, [editorId, getEditor, updateMenu]);

  const refreshSelection = useCallback(() => {
    const editor = getEditor();
    const snapshot = captureSelectionSnapshot(editor, editorId);
    savedSelectionRef.current = snapshot;
    updateMenu(snapshot);
    return snapshot;
  }, [editorId, getEditor, updateMenu]);

  const restoreSelection = useCallback(
    (snapshot) => {
      const editor = getEditor();
      const candidate = snapshot || savedSelectionRef.current;
      if (!editor || !isSelectionSnapshotValid(candidate, editor, editorId)) {
        return false;
      }

      focusEditor(editor);
      const range = candidate.range.cloneRange();
      if (!applyRangeToSelection(range)) return false;

      const restored = {
        ...candidate,
        range: range.cloneRange(),
      };
      savedSelectionRef.current = restored;
      updateMenu(restored);
      return true;
    },
    [editorId, getEditor, updateMenu]
  );

  const clearSelection = useCallback(() => {
    savedSelectionRef.current = null;
    if (selectionMenuRef.current !== null) {
      selectionMenuRef.current = null;
      setSelectionMenu(null);
    }
  }, []);

  useEffect(() => {
    if (typeof document === "undefined") return undefined;

    const handleSelectionChange = () => {
      const editor = getEditor();
      if (!editor) return;
      const snapshot = captureSelectionSnapshot(editor, editorId);
      if (snapshot) {
        savedSelectionRef.current = snapshot;
        updateMenu(snapshot);
      } else {
        updateMenu(null);
      }
    };

    const handleViewportChange = () => {
      const editor = getEditor();
      if (!editor) return;
      const snapshot = captureSelectionSnapshot(editor, editorId) || savedSelectionRef.current;
      if (snapshot && isSelectionSnapshotValid(snapshot, editor, editorId)) {
        updateMenu(snapshot);
      }
    };

    document.addEventListener("selectionchange", handleSelectionChange);
    window.addEventListener("resize", handleViewportChange);
    document.addEventListener("scroll", handleViewportChange, true);
    return () => {
      document.removeEventListener("selectionchange", handleSelectionChange);
      window.removeEventListener("resize", handleViewportChange);
      document.removeEventListener("scroll", handleViewportChange, true);
    };
  }, [editorId, getEditor, updateMenu]);

  return {
    selectionMenu,
    saveSelection,
    refreshSelection,
    restoreSelection,
    clearSelection,
    getSelectionState,
    getSavedSelection,
  };
}
