"""Shared HTML sanitization helpers for user-authored blog content.

The allowlist intentionally matches the blog editor's semantic formatting
controls. Inline styles, classes, embedded media, forms and scripts are removed.
"""

from html import unescape

import nh3

ALLOWED_HTML_TAGS = {
    "a",
    "abbr",
    "b",
    "blockquote",
    "br",
    "code",
    "em",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "hr",
    "i",
    "li",
    "ol",
    "p",
    "pre",
    "s",
    "strong",
    "sub",
    "sup",
    "u",
    "ul",
}

ALLOWED_HTML_ATTRIBUTES = {
    "a": {"href", "title"},
    "abbr": {"title"},
}

ALLOWED_URL_SCHEMES = {"http", "https", "mailto"}

DANGEROUS_CONTENT_TAGS = {
    "applet",
    "audio",
    "base",
    "button",
    "canvas",
    "embed",
    "form",
    "frame",
    "frameset",
    "head",
    "iframe",
    "img",
    "input",
    "link",
    "math",
    "meta",
    "noscript",
    "object",
    "option",
    "script",
    "select",
    "source",
    "style",
    "svg",
    "template",
    "textarea",
    "title",
    "track",
    "video",
}


def sanitize_html(value):
    """Return allowlisted, XSS-safe HTML for blog descriptions."""
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    return nh3.clean(
        value,
        tags=ALLOWED_HTML_TAGS,
        attributes=ALLOWED_HTML_ATTRIBUTES,
        clean_content_tags=DANGEROUS_CONTENT_TAGS,
        url_schemes=ALLOWED_URL_SCHEMES,
        link_rel="noopener noreferrer nofollow",
        strip_comments=True,
    )


def sanitize_plain_text(value):
    """Strip markup for fields that are rendered as plain text."""
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    cleaned = nh3.clean(
        value,
        tags=set(),
        attributes={},
        clean_content_tags=DANGEROUS_CONTENT_TAGS,
        url_schemes=set(),
        strip_comments=True,
    )
    return unescape(cleaned)
