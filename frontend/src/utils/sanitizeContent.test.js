// @vitest-environment jsdom
import { describe, expect, it } from "vitest";

import {
  escapeHtml,
  htmlToPlainText,
  normalizeEditorHtml,
  plainTextToHtml,
  sanitizeContent,
} from "./sanitizeContent";

describe("sanitizeContent", () => {
  it("returns an empty string for empty values", () => {
    expect(sanitizeContent("")).toBe("");
    expect(sanitizeContent(null)).toBe("");
    expect(sanitizeContent(undefined)).toBe("");
    expect(sanitizeContent("   ")).toBe("");
  });

  it("normalizes browser-created div blocks into paragraphs", () => {
    const clean = normalizeEditorHtml(
      '<div>First line</div><div><br></div><div>Second line</div>'
    );

    expect(clean).toBe("<p>First line</p><p><br></p><p>Second line</p>");
  });

  it("removes scripts, event handlers, and unsafe elements while keeping formatting", () => {
    const clean = sanitizeContent(
      '<div onclick="alert(1)">Hello <strong>world</strong>' +
        '<script>alert("xss")</script></div>' +
        '<img src="x" onerror="alert(2)">' +
        '<iframe src="https://evil.test"></iframe>'
    );

    expect(clean).toContain("<p>");
    expect(clean).toContain("<strong>world</strong>");
    expect(clean).not.toMatch(/script|onclick|onerror|iframe|<img/i);
  });

  it("strips dangerous link protocols and preserves safe links", () => {
    const clean = sanitizeContent(
      '<p><a href="javascript:alert(1)">bad</a>' +
        '<a href="https://example.com/post" title="Example">good</a></p>'
    );

    expect(clean).not.toMatch(/javascript:/i);
    expect(clean).toContain('href="https://example.com/post"');
    expect(clean).toContain('title="Example"');
  });

  it("is idempotent", () => {
    const once = sanitizeContent("<div><p>One</p><p><em>Two</em></p></div>");
    expect(sanitizeContent(once)).toBe(once);
  });
});

describe("plainTextToHtml", () => {
  it("converts plain text into safe paragraphs and line breaks", () => {
    expect(plainTextToHtml("Hello world")).toBe("<p>Hello world</p>");
    expect(plainTextToHtml("Line one\nLine two")).toBe(
      "<p>Line one<br>Line two</p>"
    );
    expect(plainTextToHtml("First\n\nSecond")).toBe(
      "<p>First</p><p>Second</p>"
    );
  });

  it("escapes markup so generated text stays plain text", () => {
    const html = plainTextToHtml('<script>alert("x")</script> & <b>bold</b>');

    expect(html).toBe(
      '<p>&lt;script&gt;alert("x")&lt;/script&gt; &amp; &lt;b&gt;bold&lt;/b&gt;</p>'
    );
    expect(html).not.toMatch(/<script|<b>/i);
  });

  it("returns an empty string for empty or whitespace-only text", () => {
    expect(plainTextToHtml("")).toBe("");
    expect(plainTextToHtml("  \n\n ")).toBe("");
    expect(plainTextToHtml(null)).toBe("");
  });
});

describe("htmlToPlainText", () => {
  it("extracts readable text with block and line-break spacing", () => {
    expect(
      htmlToPlainText("<p>Hello <strong>world</strong></p><p>Second</p>")
    ).toBe("Hello world\nSecond");
    expect(htmlToPlainText("<p>Line one<br>Line two</p>")).toBe(
      "Line one\nLine two"
    );
    expect(htmlToPlainText("<div onclick='x'>One</div><div>Two</div>")).toBe(
      "One\nTwo"
    );
  });

  it("removes executable markup from extracted text", () => {
    const text = htmlToPlainText(
      '<p>Safe</p><script>alert("xss")</script><img src=x onerror=alert(1)>'
    );
    expect(text).toBe("Safe");
  });
});

describe("escapeHtml", () => {
  it("escapes all HTML-sensitive characters", () => {
    expect(escapeHtml(`<a href="x">'&'</a>`)).toBe(
      "&lt;a href=&quot;x&quot;&gt;&#39;&amp;&#39;&lt;/a&gt;"
    );
  });
});
