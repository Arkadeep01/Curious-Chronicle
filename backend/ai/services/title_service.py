import json
import re
import unicodedata
from dataclasses import dataclass

from ai.config import get_config
from ai.constants import GenerationType
from ai.exceptions import (
    AIDisabledError,
    AIPermissionDenied,
    AIProviderResponseError,
    AIValidationError,
)
from ai.prompts.title_prompts import (
    TITLE_SYSTEM_PROMPT,
    TITLE_TONES,
    build_title_context_block,
    build_title_instruction,
)
from ai.services.ai_service import AIService
from ai.services.usage_service import QuotaReservation, get_quota_snapshot
from ai.utils.sanitizers import strip_control_characters

DEFAULT_SUGGESTION_COUNT = 5

TITLE_LANGUAGES = {
    "en": "English",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
    "pt": "Portuguese",
    "it": "Italian",
    "nl": "Dutch",
    "hi": "Hindi",
    "ur": "Urdu",
    "ar": "Arabic",
    "zh": "Chinese",
    "ja": "Japanese",
    "ko": "Korean",
    "ru": "Russian",
    "tr": "Turkish",
    "id": "Indonesian",
    "vi": "Vietnamese",
    "bn": "Bengali",
}

_LANGUAGE_ALIASES = {
    "en": "en",
    "english": "en",
    "es": "es",
    "spanish": "es",
    "español": "es",
    "espanol": "es",
    "fr": "fr",
    "french": "fr",
    "français": "fr",
    "francais": "fr",
    "de": "de",
    "german": "de",
    "deutsch": "de",
    "pt": "pt",
    "portuguese": "pt",
    "português": "pt",
    "portugues": "pt",
    "it": "it",
    "italian": "it",
    "italiano": "it",
    "nl": "nl",
    "dutch": "nl",
    "nederlands": "nl",
    "hi": "hi",
    "hindi": "hi",
    "हिन्दी": "hi",
    "ur": "ur",
    "urdu": "ur",
    "اردو": "ur",
    "ar": "ar",
    "arabic": "ar",
    "العربية": "ar",
    "zh": "zh",
    "chinese": "zh",
    "中文": "zh",
    "ja": "ja",
    "japanese": "ja",
    "日本語": "ja",
    "ko": "ko",
    "korean": "ko",
    "한국어": "ko",
    "ru": "ru",
    "russian": "ru",
    "русский": "ru",
    "tr": "tr",
    "turkish": "tr",
    "türkçe": "tr",
    "turkce": "tr",
    "id": "id",
    "indonesian": "id",
    "bahasa indonesia": "id",
    "vi": "vi",
    "vietnamese": "vi",
    "tiếng việt": "vi",
    "tieng viet": "vi",
    "bn": "bn",
    "bengali": "bn",
    "বাংলা": "bn",
}

_TONE_ALIASES = {key: key for key in TITLE_TONES}
for _tone_key, _tone_info in TITLE_TONES.items():
    _TONE_ALIASES[_tone_info["label"].casefold()] = _tone_key


@dataclass(frozen=True)
class ValidatedTitleRequest:
    topic: str
    existing_title: str
    content: str
    category: str
    keywords: tuple[str, ...]
    target_audience: str
    language_code: str
    language_name: str
    tone: str
    number_of_suggestions: int


@dataclass(frozen=True)
class TitleGenerationOutcome:
    generation: object
    suggestions: tuple[dict, ...]
    quota: QuotaReservation
    language: str
    language_code: str
    tone: str


def _clean_single_line(value, field, max_length, *, required=False):
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise AIValidationError(
            f"The {field} field must be text.",
            code="invalid_input",
            details={"field": field},
        )
    cleaned = " ".join(strip_control_characters(value, allow_newlines=False).split())
    if required and not cleaned:
        raise AIValidationError(
            f"The {field} field is required.",
            code="empty_input",
            details={"field": field},
        )
    if len(cleaned) > max_length:
        raise AIValidationError(
            f"The {field} field exceeds the maximum length of {max_length} characters.",
            code="input_too_long",
            details={"field": field, "max_length": max_length},
        )
    return cleaned


def _clean_content(value, max_length):
    if value is None:
        return ""
    if not isinstance(value, str):
        raise AIValidationError(
            "The content field must be text.",
            code="invalid_input",
            details={"field": "content"},
        )
    cleaned = strip_control_characters(value, allow_newlines=True).strip()
    if len(cleaned) > max_length:
        raise AIValidationError(
            f"The content field exceeds the maximum length of {max_length} characters.",
            code="input_too_long",
            details={"field": "content", "max_length": max_length},
        )
    return cleaned


def _normalize_keywords(value, max_count, max_length):
    if value is None:
        return ()
    if isinstance(value, str):
        raw_items = re.split(r"[,;\n]+", value)
    elif isinstance(value, (list, tuple)):
        raw_items = list(value)
    else:
        raise AIValidationError(
            "Keywords must be a comma-separated string or a list of strings.",
            code="invalid_input",
            details={"field": "keywords"},
        )

    cleaned = []
    seen = set()
    for item in raw_items:
        if not isinstance(item, str):
            raise AIValidationError(
                "Each keyword must be text.",
                code="invalid_input",
                details={"field": "keywords"},
            )
        keyword = _clean_single_line(item, "keywords", max_length)
        if not keyword:
            continue
        key = keyword.casefold()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(keyword)
        if len(cleaned) > max_count:
            raise AIValidationError(
                f"Keywords cannot contain more than {max_count} unique entries.",
                code="invalid_input",
                details={"field": "keywords", "max_items": max_count},
            )

    joined = ", ".join(cleaned)
    if len(joined) > max_length:
        raise AIValidationError(
            f"The keywords field exceeds the maximum length of {max_length} characters.",
            code="input_too_long",
            details={"field": "keywords", "max_length": max_length},
        )
    return tuple(cleaned)


def _normalize_language(value):
    cleaned = _clean_single_line(value, "language", 40)
    if not cleaned:
        return "en", TITLE_LANGUAGES["en"]
    key = " ".join(cleaned.casefold().split())
    code = _LANGUAGE_ALIASES.get(key)
    if code is None and "-" in key:
        code = _LANGUAGE_ALIASES.get(key.split("-", 1)[0])
    if code is None:
        raise AIValidationError(
            "The requested language is not supported.",
            code="invalid_input",
            details={
                "field": "language",
                "supported_languages": list(TITLE_LANGUAGES.keys()),
            },
        )
    return code, TITLE_LANGUAGES[code]


def _normalize_tone(value):
    cleaned = _clean_single_line(value, "tone", 40)
    if not cleaned:
        return "professional"
    key = _TONE_ALIASES.get(cleaned.casefold())
    if key is None:
        raise AIValidationError(
            "The requested tone is not supported.",
            code="invalid_input",
            details={
                "field": "tone",
                "supported_tones": list(TITLE_TONES.keys()),
            },
        )
    return key


def _normalize_suggestion_count(value, max_count):
    if isinstance(value, bool) or not isinstance(value, int):
        raise AIValidationError(
            "The number of suggestions must be an integer.",
            code="invalid_input",
            details={"field": "number_of_suggestions"},
        )
    if value < 1 or value > max_count:
        raise AIValidationError(
            f"The number of suggestions must be between 1 and {max_count}.",
            code="invalid_input",
            details={
                "field": "number_of_suggestions",
                "min": 1,
                "max": max_count,
            },
        )
    return value


def validate_title_request(data, config=None):
    config = config or get_config()
    topic = _clean_single_line(
        data.get("topic"),
        "topic",
        config.title_max_topic_length,
        required=True,
    )
    existing_title = _clean_single_line(
        data.get("existing_title"),
        "existing_title",
        config.title_max_existing_title_length,
    )
    content = _clean_content(
        data.get("content"),
        config.title_max_content_length,
    )
    category = _clean_single_line(
        data.get("category"),
        "category",
        config.title_max_category_length,
    )
    keywords = _normalize_keywords(
        data.get("keywords"),
        config.title_max_keywords,
        config.title_max_keywords_length,
    )
    target_audience = _clean_single_line(
        data.get("target_audience"),
        "target_audience",
        config.title_max_audience_length,
    )
    language_code, language_name = _normalize_language(data.get("language"))
    tone = _normalize_tone(data.get("tone"))
    number_of_suggestions = _normalize_suggestion_count(
        data.get("number_of_suggestions", DEFAULT_SUGGESTION_COUNT),
        config.title_max_suggestions,
    )
    return ValidatedTitleRequest(
        topic=topic,
        existing_title=existing_title,
        content=content,
        category=category,
        keywords=keywords,
        target_audience=target_audience,
        language_code=language_code,
        language_name=language_name,
        tone=tone,
        number_of_suggestions=number_of_suggestions,
    )


def _strip_json_fence(text):
    cleaned = (text or "").strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if len(lines) >= 2 and lines[-1].strip().startswith("```"):
            return "\n".join(lines[1:-1]).strip()
    return cleaned


def _normalize_title_text(value):
    cleaned = " ".join(
        strip_control_characters(value, allow_newlines=False).split()
    ).strip()
    if len(cleaned) >= 2:
        if cleaned[0] == cleaned[-1] and cleaned[0] in {'"', "'"}:
            cleaned = cleaned[1:-1].strip()
        elif cleaned[0] == "“" and cleaned[-1] == "”":
            cleaned = cleaned[1:-1].strip()
    return cleaned


def parse_title_suggestions(
    text,
    *,
    tone,
    max_title_length,
    max_suggestions,
):
    cleaned = _strip_json_fence(text)
    try:
        payload = json.loads(cleaned)
    except (TypeError, ValueError) as exc:
        raise AIProviderResponseError(
            "The AI provider returned an invalid title response."
        ) from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("titles"), list):
        raise AIProviderResponseError(
            "The AI provider returned an unexpected title response structure."
        )

    suggestions = []
    seen = set()
    for item in payload["titles"]:
        if not isinstance(item, str):
            raise AIProviderResponseError(
                "The AI provider returned an invalid title suggestion."
            )
        title = _normalize_title_text(item)
        if not title or len(title) > max_title_length:
            continue
        key = " ".join(unicodedata.normalize("NFKC", title).casefold().split())
        if key in seen:
            continue
        seen.add(key)
        suggestions.append(
            {
                "title": title,
                "tone": tone,
                "character_count": len(title),
            }
        )
        if len(suggestions) >= max_suggestions:
            break

    if not suggestions:
        raise AIProviderResponseError(
            "The AI provider returned no usable title suggestions."
        )
    return suggestions


def generate_titles(
    user,
    *,
    topic,
    existing_title="",
    content="",
    category="",
    keywords="",
    target_audience="",
    language="en",
    tone="professional",
    number_of_suggestions=DEFAULT_SUGGESTION_COUNT,
):
    if not getattr(user, "is_authenticated", False):
        raise AIPermissionDenied("Authentication is required.")
    config = get_config()
    if not config.enabled or not config.title_enabled:
        raise AIDisabledError()

    validated = validate_title_request(
        {
            "topic": topic,
            "existing_title": existing_title,
            "content": content,
            "category": category,
            "keywords": keywords,
            "target_audience": target_audience,
            "language": language,
            "tone": tone,
            "number_of_suggestions": number_of_suggestions,
        },
        config,
    )
    instruction = build_title_instruction(
        topic=validated.topic,
        existing_title=validated.existing_title,
        category=validated.category,
        keywords=validated.keywords,
        target_audience=validated.target_audience,
        language=validated.language_name,
        tone=validated.tone,
        number_of_suggestions=validated.number_of_suggestions,
        max_title_length=config.title_max_length,
    )
    context_block = (
        build_title_context_block(validated.content) if validated.content else ""
    )

    def parse_provider_result(provider_result):
        return parse_title_suggestions(
            provider_result.text,
            tone=validated.tone,
            max_title_length=config.title_max_length,
            max_suggestions=validated.number_of_suggestions,
        )

    outcome = AIService.generate_text(
        user,
        instruction,
        system_prompt=TITLE_SYSTEM_PROMPT,
        context_block=context_block,
        result_parser=parse_provider_result,
        max_output_tokens=config.title_max_output_tokens,
        json_mode=True,
    )
    quota = get_quota_snapshot(user, GenerationType.TEXT)
    return TitleGenerationOutcome(
        generation=outcome.generation,
        suggestions=tuple(outcome.data or ()),
        quota=quota,
        language=validated.language_name,
        language_code=validated.language_code,
        tone=validated.tone,
    )
