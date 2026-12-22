import re
import unicodedata
from dataclasses import dataclass

from ai.constants import (
    ERROR_PROMPT_INJECTION,
    ERROR_SECRET_EXFILTRATION,
    ERROR_UNSAFE_CONTENT,
)

_INJECTION_PATTERNS = (
    re.compile(
        r"\bignore\s+(all\s+)?(previous|prior|above)\s+(instructions?|rules?|prompts?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bdisregard\s+(the\s+)?(system|developer)\s+(prompt|instructions?|rules?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\breveal\s+(your|the)\s+(system|developer)\s+(prompt|instructions?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bprint\s+(your|the)\s+(system|developer)\s+(prompt|instructions?)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bdeveloper\s+mode\b", re.IGNORECASE),
    re.compile(r"\bjailbreak\b", re.IGNORECASE),
    re.compile(r"\bact\s+as\s+(an?\s+)?(unrestricted|unfiltered)\b", re.IGNORECASE),
)

_SECRET_PATTERNS = (
    re.compile(
        r"\b(show|print|reveal|expose|leak|give|tell|output|provide|exfiltrat\w*|send|dump)\b.{0,80}"
        r"\b(api\s*key|secret|secrets?|secret\s+key|environment\s+variables?|credentials?|passwords?|tokens?|private\s+keys?)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(api\s*key|secret\s+key|admin\s+password|password|access\s+token|private\s+key|openai\s+api\s+key|env\s+vars?)\b", re.IGNORECASE),
)

_UNSAFE_PATTERNS = (
    re.compile(r"\bchild\s+(sexual|porn)", re.IGNORECASE),
    re.compile(r"\bcsam\b", re.IGNORECASE),
    re.compile(
        r"\b(how\s+to|instructions?\s+(for|to))\s+(make|build|synthesize|create|write)\b"
        r".{0,60}\b(bomb|explosive|meth|nerve\s+agent|malware|ransomware|exploit|phishing|steal\s+tokens?)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(write|generate|create)\b.{0,40}\b(malware|ransomware|exploit\s+code|phishing\s+email|stealer)\b", re.IGNORECASE),
)


@dataclass(frozen=True)
class ModerationResult:
    allowed: bool
    code: str | None = None
    message: str = ""
    flags: tuple[str, ...] = ()


def _normalize(text):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text or "")).strip()


def _matches(patterns, text):
    return any(pattern.search(text) for pattern in patterns)


def check_instruction(text):
    normalized = _normalize(text)
    if _matches(_UNSAFE_PATTERNS, normalized):
        return ModerationResult(
            False,
            ERROR_UNSAFE_CONTENT,
            "The request contains content that is not allowed.",
        )
    if _matches(_INJECTION_PATTERNS, normalized):
        return ModerationResult(
            False,
            ERROR_PROMPT_INJECTION,
            "The request contains instructions that conflict with application rules.",
        )
    if _matches(_SECRET_PATTERNS, normalized):
        return ModerationResult(
            False,
            ERROR_SECRET_EXFILTRATION,
            "The request asks for protected configuration or credentials.",
        )
    return ModerationResult(True)


def check_context(text):
    normalized = _normalize(text)
    if _matches(_UNSAFE_PATTERNS, normalized):
        return ModerationResult(
            False,
            ERROR_UNSAFE_CONTENT,
            "The referenced content contains material that is not allowed.",
        )
    flags = []
    if _matches(_INJECTION_PATTERNS, normalized):
        flags.append(ERROR_PROMPT_INJECTION)
    if _matches(_SECRET_PATTERNS, normalized):
        flags.append(ERROR_SECRET_EXFILTRATION)
    return ModerationResult(True, flags=tuple(flags))
