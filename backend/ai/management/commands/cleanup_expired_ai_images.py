from django.core.management.base import BaseCommand
from django.utils import timezone
from ai.models import AIGeneratedImage

class Command(BaseCommand):
    help = \"Delete expired, unaccepted AI-generated images not referenced by accepted posts.\"

    def handle(self, *args, **options):
        qs = AIGeneratedImage.objects.filter(is_accepted=False, expires_at__lt=timezone.now())
        deleted = 0
        for img in qs.select_related('generation'):
            # preserve if file is referenced by a post image path
            from api.models import Post
            name = img.image.name if img.image else ''
            if name and Post.objects.filter(image=name).exists():
                continue
            if img.image:
                img.image.delete(save=False)
            img.delete()
            deleted += 1
        self.stdout.write(self.style.SUCCESS(f\"Deleted {deleted} expired AI image(s).\"))
