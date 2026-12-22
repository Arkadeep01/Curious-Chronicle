from ai.constants import ERROR_INTERNAL


class AIError(Exception):
    code = ERROR_INTERNAL
    default_message = "The AI request could not be completed."

    def __init__(self, message=None, *, code=None, details=None):
        self.message = message or self.default_message
        self.code = code or self.code
        self.details = details or {}
        super().__init__(self.message)

    def as_dict(self):
        payload = {"code": self.code, "message": self.message}
        if self.details:
            payload["details"] = self.details
        return payload


class AIDisabledError(AIError):
    code = "ai_disabled"
    default_message = "AI features are not enabled."


class AIConfigurationError(AIError):
    code = "provider_not_configured"
    default_message = "The AI provider is not configured."

    def __init__(self, reason=None, message=None):
        self.reason = reason or self.code
        super().__init__(message or self.default_message, code=self.reason)


class AIValidationError(AIError):
    code = "invalid_input"
    default_message = "The AI request is invalid."


class AIPermissionDenied(AIError):
    code = "permission_denied"
    default_message = "You do not have access to this resource."


class AIQuotaExceeded(AIError):
    code = "quota_exceeded"
    default_message = "The daily AI quota has been reached."

    def __init__(self, *, generation_type, limit, used, reset_date=None):
        self.generation_type = generation_type
        self.limit = limit
        self.used = used
        self.reset_date = reset_date
        details = {
            "generation_type": generation_type,
            "limit": limit,
            "used": used,
        }
        if reset_date is not None:
            details["reset_date"] = (
                reset_date.isoformat() if hasattr(reset_date, "isoformat") else str(reset_date)
            )
        super().__init__(self.default_message, details=details)


class AIProviderError(AIError):
    code = "provider_error"
    default_message = "The AI provider request failed."
    retryable = False

    def __init__(self, message=None, *, provider=None, http_status=None, code=None, retryable=None):
        self.provider = provider
        self.http_status = http_status
        if retryable is not None:
            self.retryable = retryable
        super().__init__(message or self.default_message, code=code or self.code)


class AIProviderTimeout(AIProviderError):
    code = "provider_timeout"
    default_message = "The AI provider timed out."
    retryable = True


class AIProviderRateLimited(AIProviderError):
    code = "provider_rate_limited"
    default_message = "The AI provider is rate limiting requests."
    retryable = True


class AIProviderAuthError(AIProviderError):
    code = "provider_auth_error"
    default_message = "The AI provider rejected the configured credentials."


class AIProviderUnavailable(AIProviderError):
    code = "provider_unavailable"
    default_message = "The AI provider is currently unavailable."
    retryable = True


class AIProviderResponseError(AIProviderError):
    code = "provider_response_error"
    default_message = "The AI provider returned an invalid response."


class AIProviderRequestError(AIProviderError):
    code = "provider_request_error"
    default_message = "The AI provider rejected the request."
