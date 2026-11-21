from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        STUDENT = "student", "Student"
        RECORDS = "records", "Records personnel"
        ADMIN = "admin", "Administrator"

    role = models.CharField(max_length=12, choices=Role, default=Role.STUDENT)

    @property
    def records_admin(self):
        return self.is_active and (self.is_superuser or self.role == self.Role.ADMIN)

    @property
    def records_staff(self):
        return self.is_active and (self.records_admin or self.role == self.Role.RECORDS)

    @property
    def student(self):
        return self.is_active and not self.records_staff and self.role == self.Role.STUDENT


class StudentProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.PROTECT, related_name="student_profile")
    student_id = models.CharField(max_length=40, unique=True)
    middle_name = models.CharField(max_length=150, blank=True)
    contact_number = models.CharField(max_length=40, blank=True)
    program = models.CharField(max_length=120)
    year_level = models.PositiveSmallIntegerField()
    department = models.CharField(max_length=120)


class StaffProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.PROTECT, related_name="staff_profile")
    can_assign = models.BooleanField(default=False)
    can_review_queue = models.BooleanField(default=False)


class AuditLog(models.Model):
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=60)
    target = models.CharField(max_length=120)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ("-created_at", "-pk")
