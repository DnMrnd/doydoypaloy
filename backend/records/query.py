from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q
from django.db.models.functions import TruncMonth, TruncYear
from django.utils.dateparse import parse_date

from .models import Status


def filter_requests(queryset, params):
    search = params.get("q", "").strip()
    if search:
        queryset = queryset.filter(Q(request_number__icontains=search) | Q(document__name__icontains=search))
    if params.get("status") in Status.values:
        queryset = queryset.filter(status=params["status"])
    document = params.get("document", "")
    if document.isascii() and document.isdigit() and len(document) <= 18:
        queryset = queryset.filter(document_id=int(document))
    for key, lookup in (("start", "submitted_at__date__gte"), ("end", "submitted_at__date__lte")):
        try:
            date = parse_date(params.get(key, ""))
        except ValueError:
            date = None
        if date:
            queryset = queryset.filter(**{lookup: date})
    return queryset


def breakdown(queryset, group):
    return list(queryset.order_by().values(group).annotate(total=Count("pk")).order_by(group))


def totals(queryset):
    values = dict.fromkeys(Status.values, 0)
    values.update((row["status"], row["total"]) for row in breakdown(queryset, "status"))
    return values


def timing(queryset):
    elapsed = ExpressionWrapper(F("release__released_at") - F("submitted_at"), output_field=DurationField())
    released = queryset.filter(status=Status.RELEASED)
    average = released.aggregate(average=Avg(elapsed))["average"]
    return {"released_count": released.count(),
            "average_processing_hours": round(average.total_seconds() / 3600, 2) if average else 0}


def workload(queryset):
    return list(queryset.order_by().values("assignee__username").annotate(
        total=Count("pk"),
        active=Count("pk", filter=~Q(status__in=(Status.RELEASED, Status.REJECTED))),
        released=Count("pk", filter=Q(status=Status.RELEASED)),
        rejected=Count("pk", filter=Q(status=Status.REJECTED)),
    ).order_by("assignee__username"))


def statistics(queryset):
    return {
        "total": queryset.count(), "statuses": totals(queryset), **timing(queryset),
        "document_types": breakdown(queryset, "document__name"),
        "months": breakdown(queryset.annotate(period=TruncMonth("submitted_at")), "period"),
        "years": breakdown(queryset.annotate(period=TruncYear("submitted_at")), "period"),
        "workload": workload(queryset),
    }
