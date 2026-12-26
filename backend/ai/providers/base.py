import time
from abc import ABC, abstractmethod
from dataclasses import dataclass

import requests

from ai.constants import MAX_PROVIDER_RESPONSE_BYTES
from ai.exceptions import (
    AIProviderAuthError,
    AIProviderRateLimited,
    AIProviderRequestError,
    AIProviderResponseError,
    AIProviderTimeout,
    AIProviderUnavailable,
)


@dataclass(frozen=True)
class TextGenerationRequest:
    instruction: str
    system_prompt: str
    context_block: str = ""
    max_output_tokens: int | None = None
    json_mode: bool = False


@dataclass(frozen=True)
class TextGenerationResult:
    text: str
    provider: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None


class BaseProvider(ABC):
    name = "base"

    def __init__(self, *, model, timeout, max_retries):
        self.model = model
        self.timeout = timeout
        self.max_retries = max(0, int(max_retries))

    def __repr__(self):
        return f"{self.__class__.__name__}(model={self.model!r})"


class TextProvider(BaseProvider, ABC):
    @abstractmethod
    def generate(self, request):
        raise NotImplementedError


class HTTPProvider(BaseProvider):
    def __init__(self, *, api_key, base_url, model, timeout, max_retries):
        super().__init__(model=model, timeout=timeout, max_retries=max_retries)
        self._api_key = api_key
        self.base_url = base_url.rstrip("/")

    def _post_json(self, path, payload, *, max_response_bytes=MAX_PROVIDER_RESPONSE_BYTES):
        url = f"{self.base_url}{path}"
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        for attempt in range(self.max_retries + 1):
            try:
                response = requests.post(url, json=payload, headers=headers, timeout=self.timeout)
            except requests.Timeout as exc:
                if attempt < self.max_retries:
                    self._sleep(attempt)
                    continue
                raise AIProviderTimeout(provider=self.name) from exc
            except requests.RequestException as exc:
                if attempt < self.max_retries:
                    self._sleep(attempt)
                    continue
                raise AIProviderUnavailable(provider=self.name) from exc

            status_code = response.status_code
            if status_code in (401, 403):
                raise AIProviderAuthError(provider=self.name, http_status=status_code)
            if status_code == 429:
                if attempt < self.max_retries:
                    self._sleep(attempt, response.headers.get("Retry-After"))
                    continue
                raise AIProviderRateLimited(provider=self.name, http_status=status_code)
            if 500 <= status_code < 600:
                if attempt < self.max_retries:
                    self._sleep(attempt, response.headers.get("Retry-After"))
                    continue
                raise AIProviderUnavailable(provider=self.name, http_status=status_code)
            if status_code >= 400:
                if status_code in (408, 409) and attempt < self.max_retries:
                    self._sleep(attempt)
                    continue
                raise AIProviderRequestError(provider=self.name, http_status=status_code)
            if len(response.content) > max_response_bytes:
                raise AIProviderResponseError(
                    "The AI provider response exceeded the allowed size.",
                    provider=self.name,
                )
            try:
                return response.json()
            except ValueError as exc:
                raise AIProviderResponseError(
                    "The AI provider returned invalid JSON.",
                    provider=self.name,
                ) from exc
        raise AIProviderUnavailable(provider=self.name)

    def _sleep(self, attempt, retry_after=None):
        delay = min(0.25 * (2 ** attempt), 2.0)
        if retry_after:
            try:
                delay = min(max(float(retry_after), 0.0), 2.0)
            except (TypeError, ValueError):
                pass
        time.sleep(delay)


class MockFailureMixin:
    def _configure_failures(self, fail_mode=None, fail_times=0):
        self.fail_mode = fail_mode
        self.fail_times = fail_times
        self._attempts = 0

    def _maybe_fail(self):
        self._attempts += 1
        if not self.fail_mode:
            return
        if self.fail_times is not None and self._attempts > self.fail_times:
            return
        if self.fail_mode == "timeout":
            raise AIProviderTimeout(provider=self.name)
        if self.fail_mode == "rate_limit":
            raise AIProviderRateLimited(provider=self.name)
        if self.fail_mode == "auth":
            raise AIProviderAuthError(provider=self.name)
        if self.fail_mode == "unavailable":
            raise AIProviderUnavailable(provider=self.name)
        raise AIProviderResponseError(provider=self.name)
