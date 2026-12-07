"""migrate, then the synthetic staff users from NOC_STAFF ("user:password ..."): ops is superuser, the rest are staff
with every noc.* permission. Runs before each gunicorn start (noc-web.service)."""
from django.conf import settings
from django.contrib.auth.models import Permission, User
from django.core.management import call_command
from django.core.management.base import BaseCommand

class Command(BaseCommand):
    def handle(self, *args, **opts):
        call_command("migrate", interactive=False, verbosity=0)
        perms = list(Permission.objects.filter(content_type__app_label="noc"))
        for pair in settings.NOC.get("NOC_STAFF", "").split():
            name, pw = pair.split(":", 1)
            u, _ = User.objects.get_or_create(username=name)
            u.is_staff, u.is_superuser = True, name == "ops"
            u.set_password(pw)
            u.save()
            u.user_permissions.set(perms)
        self.stdout.write(f"bootstrap: {User.objects.filter(is_staff=True).count()} staff")
