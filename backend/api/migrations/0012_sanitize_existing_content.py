from django.db import migrations

from api.utils.links import safe_social_url
from api.utils.sanitize import sanitize_html, sanitize_plain_text


def sanitize_existing_content(apps, schema_editor):
    Post = apps.get_model("api", "Post")
    Comment = apps.get_model("api", "Comment")
    Profile = apps.get_model("api", "Profile")

    for post in Post.objects.all().iterator():
        cleaned = sanitize_html(post.description)
        if cleaned != (post.description or ""):
            post.description = cleaned
            post.save(update_fields=["description"])

    for comment in Comment.objects.all().iterator():
        cleaned_comment = sanitize_plain_text(comment.comment)
        cleaned_reply = sanitize_plain_text(comment.reply)
        changed = []
        if cleaned_comment != (comment.comment or ""):
            comment.comment = cleaned_comment
            changed.append("comment")
        if cleaned_reply != (comment.reply or ""):
            comment.reply = cleaned_reply
            changed.append("reply")
        if changed:
            comment.save(update_fields=changed)

    for profile in Profile.objects.all().iterator():
        facebook = safe_social_url(profile.facebook)
        twitter = safe_social_url(profile.twitter)
        changed = []
        if facebook != (profile.facebook or ""):
            profile.facebook = facebook
            changed.append("facebook")
        if twitter != (profile.twitter or ""):
            profile.twitter = twitter
            changed.append("twitter")
        if changed:
            profile.save(update_fields=changed)


class Migration(migrations.Migration):

    dependencies = [
        ("api", "0011_security_hardening"),
    ]

    operations = [
        migrations.RunPython(sanitize_existing_content, migrations.RunPython.noop),
    ]
