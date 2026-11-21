from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import AdminUserCreationForm, UserChangeForm
from django.core.exceptions import PermissionDenied
from rest_framework.authtoken.models import Token

from .models import AuditLog, StaffProfile, StudentProfile, User


def admin_gate(request):
    return request.user.is_authenticated and request.user.records_admin


admin.site.has_permission = admin_gate
admin.site.site_header = "University Records Management"
admin.site.site_title = "Records Management"
admin.site.index_title = "Administration"
admin.site.site_url = "/"


class AdminAccess:
    def has_module_permission(self, request):
        return admin_gate(request)

    def has_view_permission(self, request, obj=None):
        return admin_gate(request)

    def has_change_permission(self, request, obj=None):
        return admin_gate(request)

    def has_add_permission(self, request):
        return admin_gate(request)

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        AuditLog.objects.create(actor=request.user, action=f"save_{obj._meta.model_name}",
                                target=str(obj.pk))


class StaffInline(admin.StackedInline):
    model = StaffProfile
    extra = 0
    max_num = 1
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return admin_gate(request) and bool(obj and obj.role == User.Role.RECORDS)

    def has_change_permission(self, request, obj=None):
        return admin_gate(request) and (obj is None or obj.role == User.Role.RECORDS)

    def has_view_permission(self, request, obj=None):
        return self.has_change_permission(request, obj)


class ManagedUserForm(UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"

    def clean_role(self):
        role = self.cleaned_data["role"]
        if self.instance.pk and self.instance.role != role:
            if hasattr(self.instance, "student_profile") or self.instance.assigned_requests.exists():
                raise forms.ValidationError("Accounts with student profiles or request assignments retain their role.")
        return role


class ManagedUserCreationForm(AdminUserCreationForm):
    role = forms.ChoiceField(
        choices=[(role.value, role.label) for role in (User.Role.RECORDS, User.Role.ADMIN)],
        initial=User.Role.RECORDS,
    )


@admin.register(User)
class UniversityUserAdmin(AdminAccess, UserAdmin):
    form = ManagedUserForm
    add_form = ManagedUserCreationForm
    list_display = ("username", "get_full_name", "email", "role", "is_active")
    list_filter = ("role", "is_active")
    ordering = ("username",)
    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("Identity", {"fields": ("first_name", "last_name", "email")}),
        ("Access", {"fields": ("role", "is_active")}),
    )
    add_fieldsets = ((None, {"classes": ("wide",), "fields": (
        "username", "usable_password", "password1", "password2", "first_name", "last_name", "email", "role", "is_active",
    )}),)
    inlines = (StaffInline,)

    def get_inlines(self, request, obj):
        return self.inlines if obj and obj.role == User.Role.RECORDS else ()

    def has_change_permission(self, request, obj=None):
        return admin_gate(request) and (obj is None or not obj.is_superuser or request.user.is_superuser)

    def get_readonly_fields(self, request, obj=None):
        return ("role", "is_active") if obj and obj.pk == request.user.pk else ()

    def save_model(self, request, obj, form, change):
        if obj.is_superuser and not request.user.is_superuser:
            raise PermissionDenied
        if not change and obj.role == User.Role.STUDENT:
            raise PermissionDenied("Students register through the student app.")
        super().save_model(request, obj, form, change)
        if obj.role == User.Role.RECORDS:
            StaffProfile.objects.get_or_create(user=obj)
        if change and {"is_active", "role"}.intersection(form.changed_data):
            Token.objects.filter(user=obj).delete()

    def save_formset(self, request, form, formset, change):
        for instance in formset.save(commit=False):
            super().save_model(request, instance, form, change)
        formset.save_m2m()

    def user_change_password(self, request, id, form_url=""):
        user = self.get_object(request, id)
        response = super().user_change_password(request, id, form_url)
        if request.method == "POST" and response.status_code == 302 and user:
            Token.objects.filter(user=user).delete()
            AuditLog.objects.create(actor=request.user, action="reset_password", target=str(user.pk))
        return response


@admin.register(StudentProfile)
class StudentProfileAdmin(AdminAccess, admin.ModelAdmin):
    list_display = ("student_id", "user", "program", "year_level", "department")
    search_fields = ("student_id", "user__username", "user__first_name", "user__last_name")
    readonly_fields = ("user",)

    def has_add_permission(self, request):
        return False


class ReadOnlyAudit(AdminAccess):
    def has_change_permission(self, request, obj=None):
        return False

    def has_add_permission(self, request):
        return False


@admin.register(AuditLog)
class AuditLogAdmin(ReadOnlyAudit, admin.ModelAdmin):
    list_display = ("created_at", "actor", "action", "target")
    search_fields = ("actor__username", "action", "target")
    list_filter = ("action",)
