"""Shared writing assistant service."""

from dataclasses import dataclass
import re

from ai.config import get_config
from ai.constants import GenerationType
from ai.exceptions import AIDisabledError, AIPermissionDenied, AIProviderResponseError, AIValidationError
from ai.prompts.writing_prompts import (
    WRITING_ACTIONS,
    WRITING_LANGUAGES,
    WRITING_LENGTHS,
    WRITING_MODES,
    WRITING_SYSTEM_PROMPT,
    WRITING_TONES,
    build_writing_context_block,
    build_writing_instruction,
    normalize_language,
    normalize_tone,
)
from ai.services.ai_service import AIService
from ai.services.usage_service import get_quota_snapshot
from ai.utils.sanitizers import strip_control_characters

MAX_WRITING_INSTRUCTION = 2000
MAX_WRITING_TITLE = 200
MAX_WRITING_CATEGORY = 100
MAX_WRITING_CONTEXT = 4000
MAX_WRITING_SELECTED = 4000
MAX_WRITING_OUTPUT_CHARS = 8000


@dataclass(frozen=True)
class WritingRequest:
    action: str
    mode: str
    tone: str
    language_code: str
    language_name: str
    output_length: str
    instruction: str
    title: str
    category: str
    selected_text: str
    before_text: str
    after_text: str
    post: object = None


@dataclass(frozen=True)
class WritingOutcome:
    generation: object
    action: str
    mode: str
    tone: str
    language: str
    language_code: str
    output: str
    word_count: int
    quota: object


def _clean_text(value, field, max_length, *, required=False, allow_newlines=False):
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise AIValidationError(f"The {field} field must be text.", code="invalid_input", details={"field": field})
    cleaned = strip_control_characters(value, allow_newlines=allow_newlines)
    cleaned = cleaned.strip() if allow_newlines else " ".join(cleaned.split()).strip()
    if required and not cleaned:
        raise AIValidationError(f"The {field} field is required.", code="empty_input", details={"field": field})
    if len(cleaned) > max_length:
        raise AIValidationError(
            f"The {field} field exceeds the maximum length of {max_length} characters.",
            code="input_too_long",
            details={"field": field, "max_length": max_length},
        )
    return cleaned


def _normalize_action(action):
    value = _clean_text(action, "action", 40, required=True)
    key = value.casefold()
    if key not in WRITING_ACTIONS:
        raise AIValidationError("The requested writing action is not supported.", code="invalid_input", details={"field": "action", "supported_actions": list(WRITING_ACTIONS.keys())})
    return key


def _normalize_mode(action, mode):
    if action != "phrase":
        return ""
    value = _clean_text(mode, "mode", 40) or "paragraph"
    key = value.casefold()
    if key not in WRITING_MODES:
        raise AIValidationError("The requested writing mode is not supported.", code="invalid_input", details={"field": "mode", "supported_modes": list(WRITING_MODES.keys())})
    return key


def _normalize_length(value):
    cleaned = _clean_text(value, "output_length", 20) or "medium"
    key = cleaned.casefold()
    if key not in WRITING_LENGTHS:
        raise AIValidationError("The requested output length is not supported.", code="invalid_input", details={"field": "output_length", "supported_lengths": list(WRITING_LENGTHS.keys())})
    return key


def _normalize_post(user, post_id):
    if post_id in (None, ""):
        return None
    try:
        post_pk = int(post_id)
    except (TypeError, ValueError) as exc:
        raise AIValidationError("The post_id field must be a valid integer.", code="invalid_input", details={"field": "post_id"}) from exc
    from api.models import Post

    post = Post.objects.filter(id=post_pk).first()
    if post is None or post.user_id != getattr(user, "id", None):
        raise AIPermissionDenied("You do not have access to this post.")
    return post


def validate_writing_request(user, data, *, action_override=None):
    action = _normalize_action(action_override or data.get("action"))
    mode = _normalize_mode(action, data.get("mode"))
    output_length = _normalize_length(data.get("output_length", "medium"))

    language_code, language_name = normalize_language(data.get("language", "en"))
    if language_code is None:
        raise AIValidationError("The requested language is not supported.", code="invalid_input", details={"field": "language", "supported_languages": list(WRITING_LANGUAGES.keys())})

    default_tone = "neutral" if action == "grammar" else "professional"
    tone = normalize_tone(data.get("tone"), default=default_tone)
    if tone is None:
        raise AIValidationError("The requested tone is not supported.", code="invalid_input", details={"field": "tone", "supported_tones": list(WRITING_TONES.keys())})

    instruction = _clean_text(data.get("instruction") or data.get("prompt") or "", "instruction", MAX_WRITING_INSTRUCTION, allow_newlines=True)
    title = _clean_text(data.get("title"), "title", MAX_WRITING_TITLE)
    category = _clean_text(data.get("category"), "category", MAX_WRITING_CATEGORY)
    selected_text = _clean_text(data.get("selected_text"), "selected_text", MAX_WRITING_SELECTED, allow_newlines=True)
    before_text = _clean_text(data.get("before_text") or data.get("context_before"), "before_text", MAX_WRITING_CONTEXT, allow_newlines=True)
    after_text = _clean_text(data.get("after_text") or data.get("context_after"), "after_text", MAX_WRITING_CONTEXT, allow_newlines=True)
    post = _normalize_post(user, data.get("post_id"))

    if action == "phrase" and not any([instruction, title, selected_text, before_text, after_text, post]):
        raise AIValidationError("Provide a topic, instruction, or editor context for phrase generation.", code="empty_input", details={"field": "instruction"})
    if action in {"rewrite", "expand", "shorten", "grammar", "tone"} and not selected_text:
        raise AIValidationError("Select the text you want to update before using this action.", code="empty_input", details={"field": "selected_text"})
    if action == "continue" and not any([before_text, selected_text, title, post]):
        raise AIValidationError("Place your cursor in the editor or provide context before continuing.", code="empty_input", details={"field": "before_text"})

    # avoid sending massive combined context
    total_context = len(before_text) + len(after_text) + len(selected_text)
    if total_context > (MAX_WRITING_CONTEXT * 2 + MAX_WRITING_SELECTED):
        raise AIValidationError("The selected editor context is too large.", code="input_too_long", details={"field": "context"})

    return WritingRequest(
        action=action,
        mode=mode,
        tone=tone,
        language_code=language_code,
        language_name=language_name,
        output_length=output_length,
        instruction=instruction,
        title=title,
        category=category,
        selected_text=selected_text,
        before_text=before_text,
        after_text=after_text,
        post=post,
    )


def parse_writing_output(text):
    if not isinstance(text, str):
        raise AIProviderResponseError("The AI provider returned an invalid writing response.")
    cleaned = strip_control_characters(text, allow_newlines=True).strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if len(lines) >= 2 and lines[-1].strip().startswith("```"):
            cleaned = "\n".join(lines[1:-1]).strip()
    # remove common preambles
    cleaned = re.sub(r"^(here(?:'| i)s .*?:|output:|response:)\s*", "", cleaned, flags=re.IGNORECASE).strip()
    if not cleaned:
        raise AIProviderResponseError("The AI provider returned an empty writing response.")
    if len(cleaned) > MAX_WRITING_OUTPUT_CHARS:
        cleaned = cleaned[:MAX_WRITING_OUTPUT_CHARS].rstrip()
    return cleaned


def generate_writing(user, data, *, action_override=None):
    if not getattr(user, "is_authenticated", False):
        raise AIPermissionDenied("Authentication is required.")
    config = get_config()
    if not config.enabled or not config.writing_enabled:
        raise AIDisabledError()
    validated = validate_writing_request(user, data, action_override=action_override)
    instruction = build_writing_instruction(
        action=validated.action,
        mode=validated.mode,
        tone=validated.tone,
        language=validated.language_name,
        output_length=validated.output_length,
        instruction=validated.instruction,
    )
    context_block = build_writing_context_block(
        title=validated.title,
        category=validated.category,
        selected_text=validated.selected_text,
        before_text=validated.before_text,
        after_text=validated.after_text,
    )

    def parse(result):
        return parse_writing_output(result.text)

    outcome = AIService.generate_text(
        user,
        instruction,
        post=validated.post,
        system_prompt=WRITING_SYSTEM_PROMPT,
        context_block=context_block,
        result_parser=parse,
        max_output_tokens=config.writing_max_output_tokens,
        json_mode=False,
    )
    output = outcome.data or ""
    quota = get_quota_snapshot(user, GenerationType.TEXT)
    word_count = len(re.findall(r"\S+", output))
    return WritingOutcome(
        generation=outcome.generation,
        action=validated.action,
        mode=validated.mode,
        tone=validated.tone,
        language=validated.language_name,
        language_code=validated.language_code,
        output=output,
        word_count=word_count,
        quota=quota,
    )
