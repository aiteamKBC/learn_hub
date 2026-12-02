"""Private learning responses, including errors, must not enter shared caches."""

from django.utils.cache import patch_vary_headers


class LmsPrivacyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.path_info.startswith(
            (
                "/api/v1/learning/lms",
                "/api/v1/console/lms-sources",
                "/api/v1/console/lms-work",
                "/api/v1/console/lms-coaches",
            )
        ):
            response["Cache-Control"] = "private, no-store"
            patch_vary_headers(response, ("Cookie",))
        return response
