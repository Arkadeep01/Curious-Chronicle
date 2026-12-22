"""Image prompt templates for Curious Chronicle."""

from ai.utils.sanitizers import strip_control_characters

IMAGE_STYLES = {
    "photorealistic": "Photorealistic, natural lighting, detailed, editorial photography",
    "editorial": "Editorial magazine style, clean composition, professional",
    "digital_illustration": "Digital illustration, modern, clean shapes",
    "minimalist": "Minimalist, simple composition, ample negative space",
    "cinematic": "Cinematic lighting, dramatic but natural, high quality",
    "abstract": "Abstract conceptual art, tasteful, non-chaotic",
    "flat_illustration": "Flat illustration, vector-like, friendly, modern",
    "watercolor": "Watercolor illustration, soft textured artistic style",
    "concept_art": "Concept art, polished, imaginative but clear",
}

ASPECT_RATIOS = {
    "16:9": (16, 9),
    "4:3": (4, 3),
    "1:1": (1, 1),
    "3:2": (3, 2),
    "9:16": (9, 16),
}

# OpenAI-compatible size mapping (safe defaults)
ASPECT_RATIO_SIZES = {
    "1:1": "1024x1024",
    "16:9": "1792x1024",
    "4:3": "1536x1024" if False else "1024x1024",
    "3:2": "1536x1024" if False else "1024x1024",
    "9:16": "1024x1792",
}


def normalize_style(value):
    v = " ".join(strip_control_characters(str(value or ""), allow_newlines=False).split()).lower().replace(" ", "_").replace("-", "_")
    if not v:
        return "editorial"
    return v if v in IMAGE_STYLES else None


def normalize_aspect_ratio(value):
    v = " ".join(strip_control_characters(str(value or ""), allow_newlines=False).split()).lower().replace(" ", "")
    if not v:
        return "16:9"
    return v if v in ASPECT_RATIOS else None


def build_image_prompt(*, prompt="", title="", category="", summary="", style="editorial", aspect_ratio="16:9"):
    parts = []
    base = " ".join(strip_control_characters(str(prompt or ""), allow_newlines=True).split()).strip()
    title = " ".join(strip_control_characters(str(title or ""), allow_newlines=False).split()).strip()
    category = " ".join(strip_control_characters(str(category or ""), allow_newlines=False).split()).strip()
    summary = " ".join(strip_control_characters(str(summary or ""), allow_newlines=True).split()).strip()

    if base:
        parts.append(f"Create a blog cover image: {base}")
    elif title:
        parts.append(f"Create a blog cover image for an article titled '{title}'.")
    else:
        parts.append("Create a professional blog cover image.")

    if title and base:
        parts.append(f"Article title context: {title}.")
    if category:
        parts.append(f"Category: {category}.")
    if summary:
        parts.append(f"Content summary: {summary}")
    style_text = IMAGE_STYLES.get(style, IMAGE_STYLES["editorial"])
    parts.append(f"Style: {style_text}.")
    parts.append(f"Aspect ratio: {aspect_ratio}.")
    parts.append("No text, no logos, no watermarks, no brand marks, no UI screenshots unless explicitly requested.")
    parts.append("Safe for general audiences.")
    return " ".join(parts)
