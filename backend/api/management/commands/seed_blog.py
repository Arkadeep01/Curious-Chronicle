import os

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.management.base import BaseCommand, CommandError

from generator.seed_blog import run_seed


class Command(BaseCommand):
    help = "Seed 5 demo user accounts and 30 blog posts across categories."

    def add_arguments(self, parser):
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Delete existing demo users (@demo.curiouschronicle.app) before seeding.",
        )
        parser.add_argument(
            "--password",
            default=None,
            help=(
                "Password for demo accounts. Required via this option or the "
                "SEED_BLOG_PASSWORD environment variable."
            ),
        )
        parser.add_argument(
            "--allow-production",
            action="store_true",
            help="Permit seeding demo accounts when DEBUG=False.",
        )

    def handle(self, *args, **options):
        password = options["password"] or os.environ.get("SEED_BLOG_PASSWORD")
        if not password:
            raise CommandError(
                "An explicit demo password is required. Supply --password or set "
                "SEED_BLOG_PASSWORD."
            )
        try:
            validate_password(password)
        except DjangoValidationError as exc:
            raise CommandError(" ".join(exc.messages)) from exc
        if not settings.DEBUG and not options["allow_production"]:
            raise CommandError(
                "Refusing to seed demo accounts while DEBUG=False. Pass "
                "--allow-production only after confirming demo accounts are intended."
            )
        run_seed(
            clear=options["clear"],
            password=password,
            stdout=self.stdout,
        )
