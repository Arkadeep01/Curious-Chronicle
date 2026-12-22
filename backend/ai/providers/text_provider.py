import hashlib

from ai.constants import MOCK_TEXT_MODEL
from ai.prompts.title_prompts import (
    TITLE_RESPONSE_MARKER,
    build_mock_title_response,
)
from ai.prompts.writing_prompts import (
    WRITING_RESPONSE_MARKER,
    build_mock_writing_response,
)
from ai.providers.base import (
    BaseProvider,
    HTTPProvider,
    MockFailureMixin,
    TextGenerationResult,
    TextProvider,
)
from ai.utils.response_parser import extract_chat_text, extract_chat_usage


class MockTextProvider(MockFailureMixin, TextProvider):
    name = "mock"

    def __init__(
        self,
        *,
        model=MOCK_TEXT_MODEL,
        timeout=5.0,
        max_retries=0,
        fail_mode=None,
        fail_times=0,
    ):
        BaseProvider.__init__(self, model=model, timeout=timeout, max_retries=max_retries)
        self._configure_failures(fail_mode=fail_mode, fail_times=fail_times)

    def generate(self, request):
        self._maybe_fail()
        if TITLE_RESPONSE_MARKER in request.system_prompt:
            text = build_mock_title_response(request.instruction)
        elif WRITING_RESPONSE_MARKER in request.system_prompt:
            text = build_mock_writing_response(request.instruction, request.context_block)
        else:
            digest = hashlib.sha256(request.instruction.encode("utf-8")).hexdigest()[:12]
            text = f"Mock response {digest}."
        input_tokens = max(1, (len(request.instruction) + len(request.context_block)) // 4)
        output_tokens = max(1, len(text) // 4)
        return TextGenerationResult(
            text=text,
            provider=self.name,
            model=self.model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )


class OpenAITextProvider(HTTPProvider, TextProvider):
    name = "openai"

    def __init__(self, *, api_key, model, base_url, timeout, max_retries):
        HTTPProvider.__init__(
            self,
            api_key=api_key,
            base_url=base_url,
            model=model,
            timeout=timeout,
            max_retries=max_retries,
        )

    def generate(self, request):
        messages = [{"role": "system", "content": request.system_prompt}]
        messages.append({"role": "user", "content": request.instruction})
        if request.context_block:
            messages.append({"role": "user", "content": request.context_block})
        payload = {"model": self.model, "messages": messages}
        if request.max_output_tokens:
            payload["max_tokens"] = request.max_output_tokens
        if request.json_mode:
            payload["response_format"] = {"type": "json_object"}
        data = self._post_json("/chat/completions", payload)
        text = extract_chat_text(data)
        input_tokens, output_tokens = extract_chat_usage(data)
        return TextGenerationResult(
            text=text,
            provider=self.name,
            model=self.model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )
