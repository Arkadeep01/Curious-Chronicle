from django.core.cache import cache

POST_LIST_VERSION_KEY = "post_list_version"


def get_post_list_version():
    v = cache.get(POST_LIST_VERSION_KEY)
    if v is None:
        v = 1
        cache.set(POST_LIST_VERSION_KEY, v, None)
    return v


def bump_post_list_cache():
    try:
        cache.incr(POST_LIST_VERSION_KEY)
    except Exception:
        cache.set(POST_LIST_VERSION_KEY, 1, None)
    # also clear common keys if backend doesn't support versioned invalidation
    return None
