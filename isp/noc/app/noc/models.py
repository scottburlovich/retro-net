"""NOC tables (noc_*) in Phase 5's radius DB. Passwords and plans live in FreeRADIUS's own tables (radius.py)."""
from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models

PLANS = [("hobbyist", "Hobbyist: $9.95, 20 h, then $1.50/h"), ("unlimited", "Unlimited: $19.95")]

class Customer(models.Model):
    STATUS = [("active", "active"), ("suspended", "suspended"), ("closed", "closed")]
    name = models.CharField(max_length=80)
    address = models.CharField(max_length=160, help_text="fictional")
    phone = models.CharField(max_length=12, validators=[RegexValidator(r"^\d{3}-555-01\d\d$", "fictional 555-01xx number, e.g. 312-555-0142")])
    status = models.CharField(max_length=10, choices=STATUS, default="active")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "noc_customer"
        ordering = ["name"]

    def __str__(self):
        return self.name

class Account(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="accounts")
    # nginx ~user pages and FTP need [a-z0-9]; Win98 DUN user names are case-insensitive anyway
    username = models.CharField(max_length=16, unique=True, validators=[RegexValidator(r"^[a-z][a-z0-9]{0,15}$", "a-z then a-z/0-9, up to 16")])
    plan = models.CharField(max_length=10, choices=PLANS, default="hobbyist")
    mailbox = models.BooleanField(default=True, help_text="username@retronet.test (POP3/IMAP)")
    webspace = models.BooleanField(default=True, help_text="http://www.retronet.test/~username/ and FTP upload")
    active = models.BooleanField(default=True, help_text="off: the next login is rejected (RADIUS Auth-Type Reject)")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "noc_account"
        ordering = ["username"]

    def __str__(self):
        return self.username

class ProvisionJob(models.Model):
    """Queue read by retro-provision on the NAS (web space + FTP in the WWW container)."""
    username = models.CharField(max_length=16)
    action = models.CharField(max_length=20, default="web")
    created = models.DateTimeField(auto_now_add=True)
    done_at = models.DateTimeField(null=True, blank=True)
    result = models.CharField(max_length=80, blank=True)

    class Meta:
        db_table = "noc_provisionjob"
        ordering = ["-created"]

class Ticket(models.Model):
    STATUS = [("open", "open"), ("pending", "pending customer"), ("closed", "closed")]
    customer = models.ForeignKey(Customer, null=True, blank=True, on_delete=models.SET_NULL)
    subject = models.CharField(max_length=120)
    status = models.CharField(max_length=10, choices=STATUS, default="open")
    assigned = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "noc_ticket"
        ordering = ["status", "-updated"]

    def __str__(self):
        return f"#{self.pk} {self.subject}"

class TicketNote(models.Model):
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="notes")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    text = models.TextField()
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "noc_ticketnote"
        ordering = ["created"]
