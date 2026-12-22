import { sanitizeHtml } from "./sanitize";

const BLOCK_TAGS = new Set([
  "address",
  "article",
  "aside",
  "blockquote",
  "dd",
  "div",
  "dl",
  "dt",
  "figcaption",
  "figure",
  "footer",
  "form",
  "h1",
  "h2",
  "h3",
  "h4",
  "h5",
  "h6",
  "header",
  "hr",
  "li",
  "main",
  "nav",
  "ol",
  "p",
  "pre",
  "section",
  "table",
  "td",
  "th",
  "tr",
  "ul",
]);

const HTML_ESCAPES = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#39;",
};

function getDomDocument() {
  return typeof document !== "undefined" ? document : null;
}

export function escapeHtml(value) {
  if (value === null || value === undefined) return "";
  return String(value).replace(/[&<>"']/g, (character) => HTML_ESCAPES[character]);
}

export function normalizeEditorHtml(value) {
  if (value === null || value === undefined) return "";
  const raw = String(value);
  if (!raw.trim()) return "";

  const doc = getDomDocument();
  if (!doc) return sanitizeHtml(raw);

  const template = doc.createElement("template");
  template.innerHTML = raw;
  const root = template.content;

  Array.from(root.querySelectorAll("div")).forEach((div) => {
    const paragraph = doc.createElement("p");
    while (div.firstChild) {
      paragraph.appendChild(div.firstChild);
    }
    div.replaceWith(paragraph);
  });

  return sanitizeHtml(template.innerHTML);
}

export function sanitizeContent(value) {
  return normalizeEditorHtml(value);
}

export function htmlToPlainText(html) {
  if (html === null || html === undefined) return "";
  const clean = normalizeEditorHtml(html);
  if (!clean) return "";

  const doc = getDomDocument();
  if (!doc) {
    return clean
      .replace(/<[^>]*>/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  }

  const template = doc.createElement("template");
  template.innerHTML = clean;
  const chunks = [];

  const appendNewline = () => {
    if (chunks.length > 0 && chunks[chunks.length - 1] !== "\n") {
      chunks.push("\n");
    }
  };

  const walk = (node) => {
    if (node.nodeType === 3) {
      chunks.push(node.nodeValue || "");
      return;
    }
    if (node.nodeType !== 1) return;

    const tag = node.tagName.toLowerCase();
    if (tag === "br") {
      chunks.push("\n");
      return;
    }

    const isBlock = BLOCK_TAGS.has(tag);
    if (isBlock) appendNewline();
    Array.from(node.childNodes).forEach(walk);
    if (isBlock) appendNewline();
  };

  Array.from(template.content.childNodes).forEach(walk);

  return chunks
    .join("")
    .replace(/\u00a0/g, " ")
    .replace(/[ \t]+\n/g, "\n")
    .replace(/\n[ \t]+/g, "\n")
    .replace(/[ \t]{2,}/g, " ")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

export function plainTextToHtml(text) {
  if (text === null || text === undefined) return "";
  const normalized = String(text).replace(/\r\n?/g, "\n");
  const trimmed = normalized.replace(/^\n+/, "").replace(/\n+$/, "");
  if (!trimmed.trim()) return "";

  const paragraphs = trimmed
    .split(/\n{2,}/)
    .filter((block) => block.trim() !== "")
    .map((block) => {
      const lines = block.split("\n").map((line) => escapeHtml(line));
      return `<p>${lines.join("<br>")}</p>`;
    });

  return sanitizeHtml(paragraphs.join(""));
}
