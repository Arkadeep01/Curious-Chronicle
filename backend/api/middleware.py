from django.conf import settings
from django.http import JsonResponse


class RequestBodySizeLimitMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method in {"POST", "PUT", "PATCH"}:
            raw_length = request.META.get("CONTENT_LENGTH")
            if raw_length:
                try:
                    content_length = int(raw_length)
                except (TypeError, ValueError):
                    content_length = None
                if (
                    content_length is not None
                    and content_length > settings.MAX_REQUEST_BODY_SIZE
                ):
                    return JsonResponse(
                        {"detail": "Request body too large."},
                        status=413,
                    )
        return self.get_response(request)
