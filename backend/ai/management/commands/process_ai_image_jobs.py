from django.core.management.base import BaseCommand
from ai.models import AIImageJob
from ai.constants import GenerationStatus
from ai.services.image_service import process_image_job

class Command(BaseCommand):
    help = \"Process queued AI image jobs (durable DB-backed fallback worker).\"

    def add_arguments(self, parser):
        parser.add_argument(\"--limit\", type=int, default=10)

    def handle(self, *args, **options):
        jobs = AIImageJob.objects.filter(status=GenerationStatus.QUEUED).order_by('created_at')[:options['limit']]
        processed = 0
        for job in jobs:
            process_image_job(job.id)
            processed += 1
        self.stdout.write(self.style.SUCCESS(f\"Processed {processed} queued image job(s).\"))
