from django.apps import AppConfig


class ApiConfig(AppConfig):
    name = "api"

    def ready(self):
        from django.db.models.signals import post_delete, post_save, m2m_changed

        from api.cache_utils import bump_post_list_cache

        def _bump(*args, **kwargs):
            bump_post_list_cache()

        try:
            from api.models import Category, Comment, Post
            post_save.connect(_bump, sender=Post, dispatch_uid="post_list_bump_post_save")
            post_delete.connect(_bump, sender=Post, dispatch_uid="post_list_bump_post_delete")
            post_save.connect(_bump, sender=Comment, dispatch_uid="post_list_bump_comment_save")
            post_delete.connect(_bump, sender=Comment, dispatch_uid="post_list_bump_comment_delete")
            post_save.connect(_bump, sender=Category, dispatch_uid="post_list_bump_category_save")
            post_delete.connect(_bump, sender=Category, dispatch_uid="post_list_bump_category_delete")
            m2m_changed.connect(_bump, sender=Post.Likes.through, dispatch_uid="post_list_bump_likes")
        except Exception:
            # Cache invalidation is best-effort; never block app startup.
            pass
