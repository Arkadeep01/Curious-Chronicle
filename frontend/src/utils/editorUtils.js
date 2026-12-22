import { safeExternalUrl } from "./sanitize";
import {
  htmlToPlainText,
  normalizeEditorHtml,
  sanitizeContent,
} from "./sanitizeContent";

const BLOCK_FORMAT_TAGS = new Set([
  "p",
  "h1",
  "h2",
  "h3",
  "h4",
  "h5",
  "h6",
  "blockquote",
  "pre",
]);

const BLOCK_SELECTOR_TAGS = new Set([
  ...BLOCK_FORMAT_TAGS,
  "div",
  "li",
]);

export function createContentSignature(content) {
  const value = content === null || content === undefined ? "" : String(content);
  let hash = 2166136261;
  for (let index = 0; index < value.length; index += 1) {
    hash ^= value.charCodeAt(index);
    hash = Math.imul(hash, 16777619);
  }
  return `${value.length}:${(hash >>> 0).toString(16)}`;
}

export function getWordCount(text = "") {
  const cleanText = String(text ?? "").replace(/\s+/g, " ").trim();
  return cleanText === "" ? 0 : cleanText.split(" ").length;
}

export function isRangeInsideEditor(editor, range) {
  if (!editor || !range) return false;
  try {
    return (
      editor.contains(range.startContainer) && editor.contains(range.endContainer)
    );
  } catch {
    return false;
  }
}

export function getEditorIdentifier(editor, fallback = "") {
  if (!editor) return fallback;
  return (
    editor.getAttribute?.("data-editor-id") ||
    editor.id ||
    fallback ||
    ""
  );
}

export function createSelectionSnapshot(editor, range, editorId = "") {
  if (!editor || !range || !isRangeInsideEditor(editor, range)) return null;
  return {
    editorId: editorId || getEditorIdentifier(editor),
    range: range.cloneRange(),
    text: range.toString(),
    collapsed: range.collapsed,
    contentSignature: createContentSignature(editor.innerHTML),
  };
}

export function captureSelectionSnapshot(editor, expectedEditorId = "") {
  if (!editor || typeof window === "undefined") return null;
  const selection = window.getSelection?.();
  if (!selection || selection.rangeCount === 0) return null;
  const range = selection.getRangeAt(0);
  if (!isRangeInsideEditor(editor, range)) return null;

  const actualEditorId = getEditorIdentifier(editor, expectedEditorId);
  if (expectedEditorId && actualEditorId !== expectedEditorId) return null;

  return createSelectionSnapshot(editor, range, expectedEditorId || actualEditorId);
}

export function isSelectionSnapshotValid(
  snapshot,
  editor,
  expectedEditorId = ""
) {
  if (!snapshot || !editor || !snapshot.range) return false;
  if (
    expectedEditorId &&
    snapshot.editorId &&
    snapshot.editorId !== expectedEditorId
  ) {
    return false;
  }
  if (snapshot.editorId && snapshot.editorId !== getEditorIdentifier(editor, expectedEditorId)) {
    return false;
  }
  if (!isRangeInsideEditor(editor, snapshot.range)) return false;
  return (
    snapshot.contentSignature === createContentSignature(editor.innerHTML)
  );
}

export function focusEditor(editor) {
  if (!editor || typeof editor.focus !== "function") return;
  try {
    editor.focus({ preventScroll: true });
  } catch {
    try {
      editor.focus();
    } catch {
      return;
    }
  }
}

export function applyRangeToSelection(range) {
  if (!range || typeof window === "undefined") return false;
  const selection = window.getSelection?.();
  if (!selection) return false;
  selection.removeAllRanges();
  selection.addRange(range);
  return true;
}

export function createRangeAtEnd(editor) {
  if (!editor) return null;
  const doc = editor.ownerDocument;
  const range = doc.createRange();
  range.selectNodeContents(editor);
  range.collapse(false);
  return range;
}

export function createPlainTextNodes(doc, text) {
  if (!doc || text === null || text === undefined) return [];
  const normalized = String(text).replace(/\r\n?/g, "\n");
  if (normalized === "") return [];

  const nodes = [];
  normalized.split("\n").forEach((line, index) => {
    if (index > 0) nodes.push(doc.createElement("br"));
    if (line !== "") nodes.push(doc.createTextNode(line));
  });
  return nodes;
}

export function createHtmlNodes(doc, html) {
  if (!doc) return [];
  const clean = sanitizeContent(html);
  if (!clean) return [];
  const template = doc.createElement("template");
  template.innerHTML = clean;
  return Array.from(template.content.childNodes);
}

export function insertNodesAtRange(range, nodes) {
  if (!range || !Array.isArray(nodes) || nodes.length === 0) return null;
  const doc = range.startContainer.ownerDocument;
  if (!doc) return null;

  range.deleteContents();
  const fragment = doc.createDocumentFragment();
  nodes.forEach((node) => fragment.appendChild(node));
  const lastNode = nodes[nodes.length - 1];
  range.insertNode(fragment);

  const caret = doc.createRange();
  if (lastNode.nodeType === 3) {
    const length = lastNode.nodeValue?.length || 0;
    if (length > 0) {
      caret.setStart(lastNode, length);
    } else {
      caret.setStartAfter(lastNode);
    }
  } else {
    caret.setStartAfter(lastNode);
  }
  caret.collapse(true);
  return caret;
}

export function insertNodesAtEditorEnd(editor, nodes) {
  const range = createRangeAtEnd(editor);
  if (!range) return null;
  return insertNodesAtRange(range, nodes);
}

export function getNormalizedEditorContent(editor) {
  return normalizeEditorHtml(editor?.innerHTML || "");
}

export function getPlainTextFromEditor(editor) {
  return htmlToPlainText(getNormalizedEditorContent(editor));
}

function getActiveEditorRange(editor) {
  if (!editor || typeof window === "undefined") return null;
  const selection = window.getSelection?.();
  if (!selection || selection.rangeCount === 0) return null;
  const range = selection.getRangeAt(0);
  return isRangeInsideEditor(editor, range) ? range : null;
}

function getTextOffsetWithin(root, node, offset) {
  const doc = root.ownerDocument;
  const preRange = doc.createRange();
  preRange.selectNodeContents(root);
  try {
    preRange.setEnd(node, offset);
  } catch {
    return preRange.toString().length;
  }
  return preRange.toString().length;
}

function resolveTextOffset(root, targetOffset) {
  const doc = root.ownerDocument;
  const offset = Math.max(0, targetOffset || 0);
  if (typeof doc.createTreeWalker === "function") {
    const walker = doc.createTreeWalker(root, 4);
    let remaining = offset;
    let lastText = null;
    let node = walker.nextNode();
    while (node) {
      const length = node.nodeValue?.length || 0;
      if (remaining <= length) return { node, offset: remaining };
      remaining -= length;
      lastText = node;
      node = walker.nextNode();
    }
    if (lastText) {
      return {
        node: lastText,
        offset: lastText.nodeValue?.length || 0,
      };
    }
  }
  return { node: root, offset: root.childNodes.length };
}

function restoreOffsets(root, startOffset, endOffset) {
  const doc = root.ownerDocument;
  const startPoint = resolveTextOffset(root, startOffset);
  const endPoint = resolveTextOffset(root, endOffset);
  const range = doc.createRange();
  range.setStart(startPoint.node, startPoint.offset);
  range.setEnd(endPoint.node, endPoint.offset);
  applyRangeToSelection(range);
  return range;
}

function getClosestBlock(node, editor) {
  let current = node?.nodeType === 3 ? node.parentNode : node;
  while (current && current !== editor) {
    if (current.nodeType === 1) {
      const tag = current.tagName.toLowerCase();
      if (BLOCK_SELECTOR_TAGS.has(tag)) return current;
    }
    current = current.parentNode;
  }
  return null;
}

function getClosestTag(node, editor, tagName) {
  let current = node?.nodeType === 3 ? node.parentNode : node;
  while (current && current !== editor) {
    if (
      current.nodeType === 1 &&
      current.tagName.toLowerCase() === tagName
    ) {
      return current;
    }
    current = current.parentNode;
  }
  return null;
}

function replaceElementTag(element, tagName) {
  const doc = element.ownerDocument;
  const replacement = doc.createElement(tagName);
  while (element.firstChild) {
    replacement.appendChild(element.firstChild);
  }
  element.replaceWith(replacement);
  return replacement;
}

function applyBlockFormatFallback(editor, value) {
  const tagName = String(value || "")
    .replace(/[<>]/g, "")
    .toLowerCase();
  if (!BLOCK_FORMAT_TAGS.has(tagName)) return false;
  const range = getActiveEditorRange(editor);
  if (!range) return false;
  const doc = editor.ownerDocument;

  let block = getClosestBlock(range.startContainer, editor);
  if (!block && range.startContainer === editor) {
    const candidate =
      editor.childNodes[range.startOffset] ||
      editor.childNodes[Math.max(0, range.startOffset - 1)];
    if (candidate?.nodeType === 1) block = candidate;
  }

  if (block) {
    const startOffset = getTextOffsetWithin(
      block,
      range.startContainer,
      range.startOffset
    );
    const endOffset = getTextOffsetWithin(
      block,
      range.endContainer,
      range.endOffset
    );
    if (block.tagName.toLowerCase() === tagName) {
      restoreOffsets(block, startOffset, endOffset);
      return true;
    }
    const replacement = replaceElementTag(block, tagName);
    restoreOffsets(replacement, startOffset, endOffset);
    return true;
  }

  if (range.collapsed) {
    const emptyBlock = doc.createElement(tagName);
    range.insertNode(emptyBlock);
    const caret = doc.createRange();
    caret.setStart(emptyBlock, 0);
    caret.collapse(true);
    applyRangeToSelection(caret);
    return true;
  }

  const contents = range.extractContents();
  const wrapper = doc.createElement(tagName);
  wrapper.appendChild(contents);
  range.insertNode(wrapper);
  const selectionRange = doc.createRange();
  selectionRange.selectNodeContents(wrapper);
  applyRangeToSelection(selectionRange);
  return true;
}

function applyInlineFormatFallback(editor, tagName) {
  const range = getActiveEditorRange(editor);
  if (!range) return false;
  const doc = editor.ownerDocument;

  const existingWrapper = getClosestTag(range.startContainer, editor, tagName);
  if (
    existingWrapper &&
    range.collapsed &&
    existingWrapper.contains(range.endContainer)
  ) {
    return true;
  }

  if (range.collapsed) {
    const wrapper = doc.createElement(tagName);
    range.insertNode(wrapper);
    const caret = doc.createRange();
    caret.setStart(wrapper, 0);
    caret.collapse(true);
    applyRangeToSelection(caret);
    return true;
  }

  const contents = range.extractContents();
  const wrapper = doc.createElement(tagName);
  wrapper.appendChild(contents);
  range.insertNode(wrapper);
  const selectionRange = doc.createRange();
  selectionRange.selectNodeContents(wrapper);
  applyRangeToSelection(selectionRange);
  return true;
}

function applyListFallback(editor, listTag) {
  const range = getActiveEditorRange(editor);
  if (!range) return false;
  const doc = editor.ownerDocument;
  const block = getClosestBlock(range.startContainer, editor);

  if (!block && range.startContainer !== editor) return false;

  if (block && block.tagName.toLowerCase() === "li") {
    const parentList = block.parentElement;
    if (!parentList) return false;
    const parentTag = parentList.tagName.toLowerCase();

    if (parentTag === listTag) {
      const paragraph = doc.createElement("p");
      const startOffset = getTextOffsetWithin(
        block,
        range.startContainer,
        range.startOffset
      );
      const endOffset = getTextOffsetWithin(
        block,
        range.endContainer,
        range.endOffset
      );
      while (block.firstChild) paragraph.appendChild(block.firstChild);
      block.replaceWith(paragraph);
      if (parentList.children.length === 0) parentList.remove();
      restoreOffsets(paragraph, startOffset, endOffset);
      return true;
    }

    if (parentTag === "ul" || parentTag === "ol") {
      const replacement = doc.createElement(listTag);
      while (parentList.firstChild) {
        replacement.appendChild(parentList.firstChild);
      }
      parentList.replaceWith(replacement);
      const startOffset = getTextOffsetWithin(
        block,
        range.startContainer,
        range.startOffset
      );
      restoreOffsets(block, startOffset, startOffset);
      return true;
    }
  }

  if (block && block.parentElement === editor) {
    const list = doc.createElement(listTag);
    const listItem = doc.createElement("li");
    const startOffset = getTextOffsetWithin(
      block,
      range.startContainer,
      range.startOffset
    );
    while (block.firstChild) listItem.appendChild(block.firstChild);
    list.appendChild(listItem);
    block.replaceWith(list);
    restoreOffsets(listItem, startOffset, startOffset);
    return true;
  }

  return false;
}

function applyLinkFallback(editor, url) {
  const range = getActiveEditorRange(editor);
  if (!range || range.collapsed) return false;
  const doc = editor.ownerDocument;
  const existingAnchor = getClosestTag(range.startContainer, editor, "a");
  if (existingAnchor && existingAnchor.contains(range.endContainer)) {
    existingAnchor.setAttribute("href", url);
    existingAnchor.setAttribute("rel", "noopener noreferrer nofollow");
    return true;
  }

  const contents = range.extractContents();
  const anchor = doc.createElement("a");
  anchor.setAttribute("href", url);
  anchor.setAttribute("rel", "noopener noreferrer nofollow");
  anchor.appendChild(contents);
  range.insertNode(anchor);
  const selectionRange = doc.createRange();
  selectionRange.selectNodeContents(anchor);
  applyRangeToSelection(selectionRange);
  return true;
}

export function executeEditorCommand(editor, command, value = null) {
  if (!editor) return false;

  let commandValue = value;
  if (command === "createLink") {
    commandValue = safeExternalUrl(value);
    if (!commandValue) return false;
  }

  focusEditor(editor);

  let executed = false;
  try {
    if (
      typeof document !== "undefined" &&
      typeof document.execCommand === "function"
    ) {
      executed = Boolean(document.execCommand(command, false, commandValue));
    }
  } catch {
    executed = false;
  }
  if (executed) return true;

  switch (command) {
    case "formatBlock":
      return applyBlockFormatFallback(editor, commandValue);
    case "bold":
      return applyInlineFormatFallback(editor, "strong");
    case "italic":
      return applyInlineFormatFallback(editor, "em");
    case "underline":
      return applyInlineFormatFallback(editor, "u");
    case "insertUnorderedList":
      return applyListFallback(editor, "ul");
    case "insertOrderedList":
      return applyListFallback(editor, "ol");
    case "createLink":
      return applyLinkFallback(editor, commandValue);
    default:
      return false;
  }
}
