// @vitest-environment jsdom
import { createRef } from "react";
import { act } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import BlogEditor from "./BlogEditor";
import {
  clickElement,
  renderElement,
} from "../../test-utils";

const mounted = [];

function mount(element) {
  const result = renderElement(element);
  mounted.push(result.unmount);
  return result;
}

function selectText(node, start, end = start) {
  const range = document.createRange();
  range.setStart(node, start);
  range.setEnd(node, end);
  const selection = window.getSelection();
  selection.removeAllRanges();
  selection.addRange(range);
  act(() => {
    document.dispatchEvent(new Event("selectionchange"));
  });
  return range;
}

const originalExecCommand = document.execCommand;

afterEach(() => {
  while (mounted.length > 0) {
    const unmount = mounted.pop();
    unmount();
  }
  window.getSelection()?.removeAllRanges();
  vi.restoreAllMocks();
  if (originalExecCommand === undefined) {
    delete document.execCommand;
  } else {
    document.execCommand = originalExecCommand;
  }
});

describe("BlogEditor", () => {
  it("exposes the AI-compatible imperative API and supports selection-safe insertion/replacement", () => {
    const ref = createRef();
    const onChange = vi.fn();
    const { container } = mount(
      <BlogEditor
        ref={ref}
        editorId="test-editor"
        value="<p>Hello <strong>world</strong></p>"
        onChange={onChange}
      />
    );

    for (const method of [
      "getContent",
      "getPlainText",
      "getSelectedText",
      "saveSelection",
      "restoreSelection",
      "insertTextAtCursor",
      "replaceSelectedText",
      "appendContent",
      "undoLastInsertion",
    ]) {
      expect(typeof ref.current[method]).toBe("function");
    }

    expect(ref.current.getContent()).toBe("<p>Hello <strong>world</strong></p>");
    expect(ref.current.getPlainText()).toBe("Hello world");

    const strongText = container.querySelector("strong").firstChild;
    selectText(strongText, 0, 5);
    expect(ref.current.getSelectedText()).toBe("world");

    const snapshot = ref.current.saveSelection();
    expect(snapshot.text).toBe("world");

    window.getSelection().removeAllRanges();
    act(() => {
      document.dispatchEvent(new Event("selectionchange"));
    });

    expect(ref.current.restoreSelection()).toBe(true);
    expect(window.getSelection().toString()).toBe("world");

    expect(ref.current.replaceSelectedText("there")).toBe(true);
    expect(ref.current.getContent()).toBe("<p>Hello <strong>there</strong></p>");

    expect(ref.current.insertTextAtCursor("!")).toBe(true);
    expect(ref.current.getPlainText()).toBe("Hello there!");

    expect(ref.current.insertTextAtCursor("<b>literal</b>")).toBe(true);
    expect(container.querySelector("b")).toBeNull();
    expect(ref.current.getPlainText()).toContain("<b>literal</b>");
    expect(onChange).toHaveBeenCalled();

    expect(ref.current.undoLastInsertion()).toBe(true);
    expect(ref.current.getPlainText()).toBe("Hello there!");
    expect(ref.current.undoLastInsertion()).toBe(true);
    expect(ref.current.getPlainText()).toBe("Hello there");
    expect(ref.current.undoLastInsertion()).toBe(true);
    expect(ref.current.getContent()).toBe("<p>Hello <strong>world</strong></p>");
    expect(ref.current.undoLastInsertion()).toBe(false);
  });

  it("rejects stale selections after content changes", () => {
    const ref = createRef();
    const { container } = mount(
      <BlogEditor
        ref={ref}
        editorId="stale-editor"
        value="<p>Original text</p>"
      />
    );

    const editor = container.querySelector("[data-editor-id]");
    selectText(editor.querySelector("p").firstChild, 9, 13);
    const snapshot = ref.current.saveSelection();
    expect(snapshot.text).toBe("text");

    window.getSelection().removeAllRanges();
    act(() => {
      document.dispatchEvent(new Event("selectionchange"));
      editor.innerHTML = "<p>Changed content</p>";
    });

    expect(ref.current.restoreSelection(snapshot)).toBe(false);
    expect(ref.current.replaceSelectedText("replacement")).toBe(false);
    expect(ref.current.insertTextAtCursor("extra")).toBe(false);
    expect(ref.current.getContent()).toBe("<p>Changed content</p>");
  });

  it("does not restore a selection snapshot into a different editor", () => {
    const firstRef = createRef();
    const secondRef = createRef();
    const first = mount(
      <BlogEditor
        ref={firstRef}
        editorId="first-editor"
        value="<p>First editor</p>"
      />
    );
    mount(
      <BlogEditor
        ref={secondRef}
        editorId="second-editor"
        value="<p>Second editor</p>"
      />
    );

    selectText(first.container.querySelector("p").firstChild, 0, 5);
    const snapshot = firstRef.current.saveSelection();
    expect(snapshot.text).toBe("First");

    expect(secondRef.current.restoreSelection(snapshot)).toBe(false);
    expect(secondRef.current.getContent()).toBe("<p>Second editor</p>");
  });

  it("inserts/appends plain text safely, supports explicit sanitized HTML, and undoes insertions", () => {
    const ref = createRef();
    const { container } = mount(
      <BlogEditor ref={ref} editorId="append-editor" value="<p>Start</p>" />
    );

    const editor = container.querySelector("[data-editor-id]");
    selectText(editor.querySelector("p").firstChild, 5);
    expect(ref.current.saveSelection()).not.toBeNull();

    expect(ref.current.appendContent("Plain <script>alert(1)</script>")).toBe(
      true
    );
    expect(ref.current.getContent()).toContain(
      "<p>Plain &lt;script&gt;alert(1)&lt;/script&gt;</p>"
    );
    expect(container.querySelector("script")).toBeNull();

    expect(
      ref.current.appendContent("<p><em>Safe HTML</em><script>x</script></p>", {
        format: "html",
      })
    ).toBe(true);
    expect(ref.current.getContent()).toContain("<p><em>Safe HTML</em></p>");
    expect(container.querySelector("script")).toBeNull();

    expect(
      ref.current.insertHtmlAtCursor(
        '<img src="x" onerror="alert(1)"><strong>Bold AI</strong>'
      )
    ).toBe(true);
    expect(container.querySelector("img")).toBeNull();
    expect(ref.current.getContent()).toContain("<strong>Bold AI</strong>");

    expect(ref.current.undoLastInsertion()).toBe(true);
    expect(ref.current.getContent()).not.toContain("Bold AI");
    expect(ref.current.appendContent("")).toBe(false);
  });

  it("does not allow undo when content changed after an insertion", () => {
    const ref = createRef();
    const { container } = mount(
      <BlogEditor ref={ref} editorId="undo-editor" value="<p>Base</p>" />
    );
    const editor = container.querySelector("[data-editor-id]");
    selectText(editor.querySelector("p").firstChild, 4);

    expect(ref.current.insertTextAtCursor(" plus")).toBe(true);
    editor.innerHTML = "<p>Base plus edited by user</p>";

    expect(ref.current.undoLastInsertion()).toBe(false);
    expect(ref.current.getContent()).toBe("<p>Base plus edited by user</p>");
  });

  it("sanitizes rich HTML pasted into the editor", () => {
    const ref = createRef();
    const { container } = mount(
      <BlogEditor ref={ref} editorId="paste-editor" value="<p>Hello</p>" />
    );
    const editor = container.querySelector("[data-editor-id]");
    const textNode = editor.querySelector("p").firstChild;
    selectText(textNode, textNode.length);

    const pasteEvent = new Event("paste", { bubbles: true, cancelable: true });
    Object.defineProperty(pasteEvent, "clipboardData", {
      value: {
        getData: (type) =>
          type === "text/html"
            ? '<p>Pasted <strong>safe</strong><script>alert("xss")</script></p>'
            : "Pasted safe",
      },
    });

    act(() => {
      editor.dispatchEvent(pasteEvent);
    });

    expect(pasteEvent.defaultPrevented).toBe(true);
    expect(ref.current.getContent()).toContain("Pasted");
    expect(ref.current.getContent()).toContain("<strong>safe</strong>");
    expect(container.querySelector("script")).toBeNull();
    expect(ref.current.getContent()).not.toMatch(/script|onerror/i);
  });

  it("supports toolbar formatting and link validation", () => {
    const ref = createRef();
    const onChange = vi.fn();
    document.execCommand = vi.fn(() => true);
    const { container } = mount(
      <BlogEditor
        ref={ref}
        editorId="format-editor"
        value="<p>Hello world</p>"
        onChange={onChange}
      />
    );
    document.execCommand.mockClear();

    const editor = container.querySelector("[data-editor-id]");
    selectText(editor.querySelector("p").firstChild, 0, 5);

    clickElement(container.querySelector('[aria-label="Heading 1"]'));
    expect(document.execCommand).toHaveBeenCalledWith("formatBlock", false, "h1");
    expect(onChange).toHaveBeenCalled();

    clickElement(container.querySelector('[aria-label="Bold"]'));
    expect(document.execCommand).toHaveBeenCalledWith("bold", false, null);

    clickElement(container.querySelector('[aria-label="Insert link"]'));
    let linkInput = container.querySelector('.editor-link-modal input[type="url"]');
    expect(linkInput).not.toBeNull();

    // Unsafe URL should be rejected (no createLink call).
    act(() => {
      const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
      setter.call(linkInput, "javascript:alert(1)");
      linkInput.dispatchEvent(new Event("input", { bubbles: true }));
      linkInput.dispatchEvent(new Event("change", { bubbles: true }));
    });
    const applyBtn = () => Array.from(container.querySelectorAll("button")).find((b) => b.textContent === "Apply link");
    clickElement(applyBtn());
    expect(document.execCommand).not.toHaveBeenCalledWith(
      "createLink",
      false,
      expect.anything()
    );

    // Valid URL should be normalized and applied.
    act(() => {
      const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
      setter.call(linkInput, "example.com/post");
      linkInput.dispatchEvent(new Event("input", { bubbles: true }));
      linkInput.dispatchEvent(new Event("change", { bubbles: true }));
    });
    clickElement(applyBtn());
    expect(document.execCommand).toHaveBeenCalledWith(
      "createLink",
      false,
      "https://example.com/post"
    );
  });

  it("falls back to semantic DOM formatting when execCommand is unavailable", () => {
    const ref = createRef();
    const onChange = vi.fn();
    const { container } = mount(
      <BlogEditor
        ref={ref}
        editorId="fallback-editor"
        value="<p>Hello world</p>"
        onChange={onChange}
      />
    );
    const editor = container.querySelector("[data-editor-id]");
    selectText(editor.querySelector("p").firstChild, 0, 5);

    clickElement(container.querySelector('[aria-label="Heading 1"]'));
    expect(editor.querySelector("h1").textContent).toBe("Hello world");

    clickElement(container.querySelector('[aria-label="Bold"]'));
    expect(editor.querySelector("h1 strong").textContent).toBe("Hello");

    clickElement(container.querySelector('[aria-label="Bulleted list"]'));
    expect(editor.querySelector("ul > li strong").textContent).toBe("Hello");

    clickElement(container.querySelector('[aria-label="Numbered list"]'));
    expect(editor.querySelector("ol > li strong").textContent).toBe("Hello");
    expect(onChange).toHaveBeenCalled();
  });

  it("shows a selection menu only when AI assist is provided and preserves selection", () => {
    const ref = createRef();
    const onAIAssist = vi.fn();
    const { container, rerender } = mount(
      <BlogEditor ref={ref} editorId="ai-editor" value="<p>Hello world</p>" />
    );
    const editor = container.querySelector("[data-editor-id]");
    selectText(editor.querySelector("p").firstChild, 6, 11);

    expect(container.querySelector(".editor-selection-menu")).toBeNull();

    rerender(
      <BlogEditor
        ref={ref}
        editorId="ai-editor"
        value="<p>Hello world</p>"
        onAIAssist={onAIAssist}
      />
    );

    act(() => {
      document.dispatchEvent(new Event("selectionchange"));
    });

    const menu = container.querySelector(".editor-selection-menu");
    expect(menu).not.toBeNull();
    expect(menu.dataset.selectedText).toBe("world");

    const menuButton = menu.querySelector(".editor-selection-btn");
    clickElement(menuButton);

    expect(onAIAssist).toHaveBeenCalledTimes(1);
    const context = onAIAssist.mock.calls[0][0];
    expect(context.editorId).toBe("ai-editor");
    expect(context.selectedText).toBe("world");
    expect(context.selection.text).toBe("world");
    expect(typeof context.insertTextAtCursor).toBe("function");
    expect(window.getSelection().toString()).toBe("world");
  });

  it("invokes AI assist from the toolbar with the editor API context", () => {
    const ref = createRef();
    const onAIAssist = vi.fn();
    const { container } = mount(
      <BlogEditor
        ref={ref}
        editorId="toolbar-ai-editor"
        value="<p>Hello world</p>"
        onAIAssist={onAIAssist}
      />
    );
    const editor = container.querySelector("[data-editor-id]");
    selectText(editor.querySelector("p").firstChild, 0, 5);

    clickElement(container.querySelector(".ai-btn"));

    expect(onAIAssist).toHaveBeenCalledTimes(1);
    expect(onAIAssist.mock.calls[0][0].selectedText).toBe("Hello");
  });

  it("renders without initialization errors (syncActiveFormats TDZ regression)", () => {
    const ref = createRef();
    const { container } = mount(
      <BlogEditor
        ref={ref}
        editorId="regression-editor"
        value="<p>Hello <strong>world</strong></p>"
      />
    );
    expect(container.querySelector('[data-editor-id="regression-editor"]')).not.toBeNull();
    expect(container.querySelector('.editor-toolbar')).not.toBeNull();
    expect(ref.current.getPlainText()).toBe("Hello world");
  });

  it("emits sanitized content and word counts for user input and external value updates", () => {
    const ref = createRef();
    const onChange = vi.fn();
    const onWordCountChange = vi.fn();
    const { container, rerender } = mount(
      <BlogEditor
        ref={ref}
        editorId="input-editor"
        value=""
        onChange={onChange}
        onWordCountChange={onWordCountChange}
      />
    );
    const editor = container.querySelector("[data-editor-id]");

    act(() => {
      editor.innerHTML =
        '<div onclick="alert(1)">One two three</div><script>alert("x")</script>';
      editor.dispatchEvent(new Event("input", { bubbles: true }));
    });

    expect(onChange).toHaveBeenCalledTimes(1);
    expect(onChange.mock.calls[0][0]).toBe("<p>One two three</p>");
    expect(onChange.mock.calls[0][1].wordCount).toBe(3);
    expect(onWordCountChange).toHaveBeenLastCalledWith(3);

    rerender(
      <BlogEditor
        ref={ref}
        editorId="input-editor"
        value="<p>Updated value</p>"
        onChange={onChange}
        onWordCountChange={onWordCountChange}
      />
    );

    expect(ref.current.getContent()).toBe("<p>Updated value</p>");
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(onWordCountChange).toHaveBeenLastCalledWith(2);
  });
});
