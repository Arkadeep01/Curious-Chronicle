from django.core.management.base import BaseCommand
from django.db import transaction

from api.models import Comment, Post, Profile
from api.utils.links import safe_social_url
from api.utils.sanitize import sanitize_html, sanitize_plain_text


class Command(BaseCommand):
    help = "Audit and sanitize stored post HTML, comment text, and profile social URLs."

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Persist sanitized values. Without this flag the command is a dry run.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        apply_changes = options["apply"]
        changes = {"posts": 0, "comments": 0, "profiles": 0}

        for post in Post.objects.all().iterator():
            cleaned = sanitize_html(post.description)
            if cleaned != (post.description or ""):
                changes["posts"] += 1
                if apply_changes:
                    Post.objects.filter(pk=post.pk).update(description=cleaned)

        for comment in Comment.objects.all().iterator():
            cleaned_comment = sanitize_plain_text(comment.comment)
            cleaned_reply = sanitize_plain_text(comment.reply)
            update_fields = {}
            if cleaned_comment != (comment.comment or ""):
                update_fields["comment"] = cleaned_comment
            if cleaned_reply != (comment.reply or ""):
                update_fields["reply"] = cleaned_reply
            if update_fields:
                changes["comments"] += 1
                if apply_changes:
                    Comment.objects.filter(pk=comment.pk).update(**update_fields)

        for profile in Profile.objects.all().iterator():
            update_fields = {}
            facebook = safe_social_url(profile.facebook)
            twitter = safe_social_url(profile.twitter)
            if facebook != (profile.facebook or ""):
                update_fields["facebook"] = facebook
            if twitter != (profile.twitter or ""):
                update_fields["twitter"] = twitter
            if update_fields:
                changes["profiles"] += 1
                if apply_changes:
                    Profile.objects.filter(pk=profile.pk).update(**update_fields)

        mode = "Updated" if apply_changes else "Would update"
        self.stdout.write(
            f"{mode} {changes['posts']} post(s), {changes['comments']} comment(s), "
            f"and {changes['profiles']} profile(s)."
        )
        if not apply_changes and any(changes.values()):
            self.stdout.write("Dry run only. Re-run with --apply to persist changes.")
