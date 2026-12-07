"""Staff screens. Django's admin log records every add/change/delete (approval app 11)."""
from django import forms
from django.contrib import admin
from . import radius
from .models import Account, Customer, ProvisionJob, Ticket, TicketNote

PW = forms.RegexField(regex=r"^[A-Za-z0-9!#%+,./:=?@^_~-]{4,64}$", required=False, widget=forms.PasswordInput(render_value=False),
                      help_text="dial-up, mail and FTP password (4-64 of A-Z a-z 0-9 !#%+,./:=?@^_~-); blank keeps the current one")

class AccountForm(forms.ModelForm):
    password = PW

    class Meta:
        model = Account
        fields = "__all__"

    def clean(self):
        d = super().clean()
        if not self.instance.pk and not d.get("password"):
            self.add_error("password", "required for a new account")
        return d

class AccountInline(admin.TabularInline):
    model = Account
    fields = ("username", "plan", "mailbox", "webspace", "active")
    readonly_fields = fields
    extra = 0
    show_change_link = True
    can_delete = False

    def has_add_permission(self, request, obj):
        return False  # accounts need a password: added on the Account screen

@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "status", "created")
    list_filter = ("status",)
    search_fields = ("name", "phone", "accounts__username")
    inlines = [AccountInline]

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        for a in obj.accounts.all():
            radius.sync(a)  # suspended/closed customers can't log in

@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    form = AccountForm
    list_display = ("username", "customer", "plan", "mailbox", "webspace", "active")
    list_filter = ("plan", "active")
    search_fields = ("username", "customer__name")

    def get_readonly_fields(self, request, obj=None):
        return ("username",) if obj else ()  # a rename would orphan radacct history and the mailbox

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        radius.sync(obj, form.cleaned_data.get("password"))
        if obj.webspace and obj.active:
            ProvisionJob.objects.create(username=obj.username, action="web")

    def delete_model(self, request, obj):
        radius.remove(obj.username)
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        for a in queryset:
            radius.remove(a.username)
        super().delete_queryset(request, queryset)

@admin.register(ProvisionJob)
class ProvisionJobAdmin(admin.ModelAdmin):
    list_display = ("username", "action", "created", "done_at", "result")
    readonly_fields = list_display

    def has_add_permission(self, request):
        return False

class NoteInline(admin.StackedInline):
    model = TicketNote
    fields = ("text", "author", "created")
    readonly_fields = ("author", "created")
    extra = 1

@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("id", "subject", "customer", "status", "assigned", "updated")
    list_filter = ("status", "assigned")
    search_fields = ("subject", "customer__name", "notes__text")
    inlines = [NoteInline]

    def save_formset(self, request, form, formset, change):
        for note in formset.save(commit=False):
            note.author = note.author or request.user
            note.save()
        formset.save_m2m()
        for gone in formset.deleted_objects:
            gone.delete()
