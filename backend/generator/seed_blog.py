"""
Create demo users, categories, and blog posts for Curious Chronicle.

Usage (from backend/):
    python manage.py seed_blog --password '<strong-password>'
    python manage.py seed_blog --clear --password '<strong-password>'

The password may instead be supplied through the SEED_BLOG_PASSWORD
environment variable. Seeding when DEBUG=False also requires the explicit
--allow-production flag.
"""

from datetime import timedelta
import random
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from api.models import Category, Post, Profile, User

from generator.data import (
    SEED_CATEGORIES,
    SEED_EMAIL_DOMAIN,
    SEED_POST_IMAGE_FILES,
    SEED_POSTS,
    SEED_USERS,
)


def _write(stdout, message, style=None):
    if stdout is None:
        return
    if style:
        stdout.write(style(message))
    else:
        stdout.write(message)


def clear_seed_data(stdout=None):
    """Remove demo users (and their posts via CASCADE) created by this seeder."""
    deleted_users, _ = User.objects.filter(email__iendswith=f"@{SEED_EMAIL_DOMAIN}").delete()
    _write(stdout, f"Removed {deleted_users} seed-related object(s).")


def _ensure_categories():
    categories = {}
    for item in SEED_CATEGORIES:
        category, _ = Category.objects.get_or_create(
            slug=item["slug"],
            defaults={"title": item["title"]},
        )
        if category.title != item["title"]:
            category.title = item["title"]
            category.save(update_fields=["title"])
        categories[item["slug"]] = category
    return categories


def _ensure_users(password):
    users = {}
    profile_images_assigned = 0
    for item in SEED_USERS:
        user, created = User.objects.get_or_create(
            email=item["email"],
            defaults={
                "username": item["username"],
                "full_name": item["full_name"],
            },
        )
        if created:
            user.set_password(password)
            user.save()
        else:
            updated = False
            if user.username != item["username"]:
                user.username = item["username"]
                updated = True
            if user.full_name != item["full_name"]:
                user.full_name = item["full_name"]
                updated = True
            if updated:
                user.save()

        profile, _ = Profile.objects.get_or_create(user=user)
        profile_data = item["profile"]
        if not profile.full_name:
            profile.full_name = item["full_name"]
        if not profile.bio:
            profile.bio = profile_data.get("bio")
        if not profile.country:
            profile.country = profile_data.get("country")
        if profile.author is False and profile_data.get("author", True):
            profile.author = True
        if _assign_profile_avatar(profile, item["email"]):
            profile_images_assigned += 1
        profile.save()

        users[item["email"]] = user
    return users, profile_images_assigned


def _spread_post_dates(posts_created):
    """Stagger publish dates so the homepage feels lived-in."""
    now = timezone.now()
    for index, post in enumerate(posts_created):
        days_ago = random.randint(1, 90) + index % 7
        post.date = now - timedelta(days=days_ago, hours=random.randint(0, 12))
        post.save(update_fields=["date"])


# Original seed media lives under MEDIA_ROOT/image/seed/. The seeder only
# references files that already exist there; it never downloads, generates,
# or overwrites existing valid media files. Missing files are reported.
DEFAULT_PROFILE_IMAGE = Profile._meta.get_field("image").default


def _media_file_exists(relative_name):
    if not relative_name:
        return False
    return (Path(settings.MEDIA_ROOT) / relative_name).exists()


def _assign_profile_avatar(profile, user_email):
    """Use an existing custom avatar when present; otherwise ensure the backend default.

    Never overwrite a genuine custom uploaded profile image and never point at a
    missing seed avatar file.
    """
    current = (profile.image.name or "").strip()
    if current and current != DEFAULT_PROFILE_IMAGE and _media_file_exists(current):
        return False

    username = user_email.split("@")[0].replace(".", "_")
    for ext in ("jpg", "jpeg", "png", "webp", "avif"):
        avatar_rel = f"image/seed/avatar/{username}.{ext}"
        if _media_file_exists(avatar_rel):
            profile.image.name = avatar_rel
            return True

    if current != DEFAULT_PROFILE_IMAGE:
        profile.image.name = DEFAULT_PROFILE_IMAGE
        return True
    return False


def _assign_post_image(post, image_file_name, stdout=None):
    if not image_file_name:
        return False

    image_rel = f"image/seed/post/{image_file_name}"
    image_path = Path(settings.MEDIA_ROOT) / image_rel
    if not image_path.exists():
        _write(
            stdout,
            f"  WARNING: seed image missing for post '{post.title}': {image_rel}",
        )
        return False

    current = (post.image.name or "").strip()
    if current == image_rel and _media_file_exists(current):
        return False
    if current and _media_file_exists(current):
        # Do not overwrite a valid existing image reference.
        return False

    post.image.name = image_rel
    return True


def _create_posts(users, categories, stdout=None):
    created_posts = []
    updated_posts = 0
    post_images_assigned = 0
    skipped = 0

    for index, entry in enumerate(SEED_POSTS):
        user = users.get(entry["author_email"])
        category = categories.get(entry["category_slug"])
        image_name = SEED_POST_IMAGE_FILES[index] if index < len(SEED_POST_IMAGE_FILES) else None
        if not user or not category:
            _write(
                stdout,
                f"Skipping post (missing user/category): {entry['title']}",
            )
            skipped += 1
            continue

        profile = Profile.objects.get(user=user)
        post, created = Post.objects.get_or_create(
            user=user,
            title=entry["title"],
            defaults={
                "profile": profile,
                "category": category,
                "description": entry["description"],
                "tags": entry["tags"],
                "status": "Active",
                "views": entry.get("views", 0),
                "slug": slugify(entry["title"]),
            },
        )

        if created:
            created_posts.append(post)
            if _assign_post_image(post, image_name, stdout=stdout):
                post_images_assigned += 1
            post.save()
        else:
            # Preserve existing content/identity/metrics; only fill missing safe fields.
            changed_fields = []
            if not post.profile_id:
                post.profile = profile
                changed_fields.append("profile")
            if not post.category_id:
                post.category = category
                changed_fields.append("category")
            if not post.slug:
                post.slug = slugify(entry["title"])
                changed_fields.append("slug")
            if _assign_post_image(post, image_name, stdout=stdout):
                post_images_assigned += 1
                changed_fields.append("image")
            if changed_fields:
                post.save(update_fields=changed_fields)
                updated_posts += 1

    _spread_post_dates(created_posts)
    return created_posts, updated_posts, skipped, post_images_assigned


@transaction.atomic
def run_seed(clear=False, password=None, stdout=None):
    """
    Seed 5 demo accounts and up to 30 Active blog posts.

    Returns a dict summary for tests or programmatic use.
    """
    if not password:
        raise ValueError("An explicit password is required to seed demo accounts.")

    if clear:
        clear_seed_data(stdout=stdout)

    categories = _ensure_categories()
    users, profile_images_assigned = _ensure_users(password)
    created_posts, updated_posts, skipped, post_images_assigned = _create_posts(
        users, categories, stdout=stdout
    )

    summary = {
        "users": len(users),
        "categories": len(categories),
        "posts_created": len(created_posts),
        "posts_updated": updated_posts,
        "posts_skipped": skipped,
        "profile_images_assigned": profile_images_assigned,
        "post_images_assigned": post_images_assigned,
        "email_domain": SEED_EMAIL_DOMAIN,
    }

    _write(stdout, "")
    _write(stdout, "Seed complete:")
    _write(stdout, f"  Demo users: {summary['users']}")
    _write(stdout, f"  Categories: {summary['categories']}")
    _write(stdout, f"  Posts created: {summary['posts_created']}")
    _write(stdout, f"  Posts updated: {summary['posts_updated']}")
    _write(stdout, f"  Posts skipped (missing deps): {summary['posts_skipped']}")
    _write(stdout, f"  Profile images assigned: {summary['profile_images_assigned']}")
    _write(stdout, f"  Post images assigned: {summary['post_images_assigned']}")
    _write(stdout, "  Use the explicitly supplied password to sign in to the demo accounts.")
    _write(stdout, "")
    _write(stdout, "Demo accounts (email is the login):")
    for item in SEED_USERS:
        _write(stdout, f"  - {item['email']} ({item['full_name']})")

    return summary
