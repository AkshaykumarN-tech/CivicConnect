from django.utils.cache import add_never_cache_headers


def private_responses(get_response):
    def middleware(request):
        response = get_response(request)
        if request.path_info.startswith(("/api/", "/admin/")):
            add_never_cache_headers(response)
        return response
    return middleware
