"""Pin the dev server to port 8010.

Port 8000 (Django's default) is permanently taken on this machine by the
Deep Weaver uvicorn app, so bare ``python manage.py runserver`` used to fail
with "You don't have permission to access that port." Overriding the default
port here makes the bare command always use 8010; an explicit addrport
argument (e.g. ``runserver 127.0.0.1:9000``) still takes precedence.
"""

from django.contrib.staticfiles.management.commands.runserver import (
    Command as RunserverCommand,
)


class Command(RunserverCommand):
    default_port = "8010"
