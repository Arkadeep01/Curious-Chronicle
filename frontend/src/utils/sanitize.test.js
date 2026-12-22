// @vitest-environment jsdom
import { describe, expect, it } from "vitest";

import { safeExternalUrl, sanitizeHtml } from "./sanitize";

describe("sanitizeHtml", () => {
  it("returns an empty string for empty input", () => {
    expect(sanitizeHtml("")).toBe("");
    expect(sanitizeHtml(null)).toBe("");
    expect(sanitizeHtml(undefined)).toBe("");
  });

  it("preserves allowlisted formatting and safe links", () => {
    const clean = sanitizeHtml(
      '<h2>Title</h2><p>Hello <strong>world</strong> and <em>friends</em></p>' +
        '<ul><li>One</li></ul><blockquote>Quote</blockquote>' +
        '<a href="https://example.com/post" title="Example">link</a>'
    );

    expect(clean).toContain("<h2>Title</h2>");
    expect(clean).toContain("<strong>world</strong>");
    expect(clean).toContain("<em>friends</em>");
    expect(clean).toContain("<li>One</li>");
    expect(clean).toContain("<blockquote>Quote</blockquote>");
    expect(clean).toContain('href="https://example.com/post"');
    expect(clean).toContain('title="Example"');
  });

  it("removes script tags and event handler attributes", () => {
    const clean = sanitizeHtml(
      '<p onclick="alert(1)">Safe</p><script>alert("xss")</script>' +
        '<img src="x" onerror="alert(2)"><div onmouseover="alert(3)">hover</div>'
    );

    expect(clean).not.toMatch(/script/i);
    expect(clean).not.toMatch(/onclick|onerror|onmouseover/i);
    expect(clean).not.toContain("<img");
    expect(clean).toContain("<p>Safe</p>");
  });

  it("removes dangerous embedded content and SVG/MathML payloads", () => {
    const clean = sanitizeHtml(
      '<iframe src="https://evil.test"></iframe>' +
        '<object data="x"></object><embed src="x">' +
        '<style>body{display:none}</style>' +
        '<svg onload="alert(1)"><script>alert(2)</script></svg>' +
        '<math><mtext><img src=x onerror=alert(3)></mtext></math>'
    );

    expect(clean).not.toMatch(/iframe|object|embed|style|svg|math|script/i);
    expect(clean).not.toMatch(/onload|onerror/i);
    expect(clean).not.toContain("<img");
  });

  it("strips javascript, data, and vbscript URLs", () => {
    const clean = sanitizeHtml(
      '<a href="javascript:alert(1)">one</a>' +
        '<a href="JaVaScRiPt:alert(2)">two</a>' +
        '<a href="data:text/html,<script>alert(3)</script>">three</a>' +
        '<a href="vbscript:msgbox(1)">four</a>'
    );

    expect(clean).not.toMatch(/javascript:|data:|vbscript:/i);
    expect(clean).not.toContain("<script");
  });

  it("does not execute or preserve encoded script markup as HTML", () => {
    const clean = sanitizeHtml("&lt;script&gt;alert(1)&lt;/script&gt;");
    expect(clean).not.toContain("<script");
    expect(clean).toContain("&lt;script&gt;");
  });

  it("removes target, style, and data attributes", () => {
    const clean = sanitizeHtml(
      '<a href="https://example.com" target="_blank" style="color:red" data-x="1">link</a>'
    );

    expect(clean).toContain('href="https://example.com"');
    expect(clean).not.toMatch(/target=|style=|data-x=/i);
    expect(clean).not.toContain("_blank");
  });

  it("is idempotent", () => {
    const once = sanitizeHtml(
      '<p>Hello <a href="https://example.com">link</a><script>alert(1)</script></p>'
    );
    expect(sanitizeHtml(once)).toBe(once);
  });
});

describe("safeExternalUrl", () => {
  it("allows only http and https URLs", () => {
    expect(safeExternalUrl("https://example.com/profile")).toBe(
      "https://example.com/profile"
    );
    expect(safeExternalUrl("http://example.com/profile")).toBe(
      "http://example.com/profile"
    );
    expect(safeExternalUrl("example.com/profile")).toBe(
      "https://example.com/profile"
    );
  });

  it.each([
    "javascript:alert(1)",
    "JaVaScRiPt:alert(1)",
    "data:text/html,<script>alert(1)</script>",
    "vbscript:msgbox(1)",
    "file:///etc/passwd",
    "ftp://example.com/file",
    "//evil.example",
    "https://user:password@example.com",
    "https://example.com/has space",
    "java\nscript:alert(1)",
    "",
    "   ",
    null,
    undefined,
    12345,
  ])("rejects unsafe value %p", (value) => {
    expect(safeExternalUrl(value)).toBe("");
  });
});
