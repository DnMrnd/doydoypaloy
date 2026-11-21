from django.core.validators import MinValueValidator
from django.db import models


class DocumentType(models.Model):
    name = models.CharField(max_length=160, unique=True)
    description = models.TextField()
    guidelines = models.TextField(blank=True)
    processing_days = models.PositiveSmallIntegerField(default=5, validators=[MinValueValidator(1)])
    fee = models.DecimalField(max_digits=9, decimal_places=2, null=True, blank=True,
                              validators=[MinValueValidator(0)])
    max_copies = models.PositiveSmallIntegerField(default=5, validators=[MinValueValidator(1)])
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ("name",)
        constraints = [
            models.CheckConstraint(condition=models.Q(max_copies__gte=1), name="catalog_positive_copies"),
            models.CheckConstraint(condition=models.Q(processing_days__gte=1), name="catalog_positive_days"),
            models.CheckConstraint(condition=models.Q(fee__gte=0) | models.Q(fee__isnull=True),
                                   name="catalog_nonnegative_fee"),
        ]

    def __str__(self):
        return self.name


class DocumentRequirement(models.Model):
    document = models.ForeignKey(DocumentType, on_delete=models.CASCADE, related_name="requirements")
    name = models.CharField(max_length=150)
    instructions = models.TextField(blank=True)
    attachment_required = models.BooleanField(default=True)

    class Meta:
        ordering = ("pk",)
        constraints = [models.UniqueConstraint(fields=("document", "name"), name="requirement_unique_name")]

    def __str__(self):
        return self.name


class ReleaseMethod(models.Model):
    name = models.CharField(max_length=100, unique=True)
    instructions = models.TextField(blank=True)
    identification_required = models.BooleanField(default=False)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ("name",)

    def __str__(self):
        return self.name
