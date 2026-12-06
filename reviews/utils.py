# django imports
from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ObjectDoesNotExist
from django.db import connection
from django.db.models import Avg, Count, Model, Q
from django.http import HttpRequest
from django.utils.module_loading import import_string

# review imports
from reviews.models import Review


def reviewable_labels() -> set[str]:
    """Returns the lower-case labels (``"app_label.model"``) of the models listed in the setting ``REVIEWS_MODELS``;
    only their objects can be reviewed. Empty without the setting.
    """
    return {label.lower() for label in getattr(settings, "REVIEWS_MODELS", ())}


def is_reviewable(request: HttpRequest, obj: Model) -> bool:
    """Returns whether ``obj`` (an object of a model in ``REVIEWS_MODELS``) may be reviewed in ``request``. The
    setting ``REVIEWS_IS_REVIEWABLE`` names a callable ``(request, obj) -> bool`` by its dotted path, so the host
    project can refuse e.g. unpublished objects; without the setting every object is reviewable. Raises ImportError
    if the setting names no importable callable.
    """
    path = getattr(settings, "REVIEWS_IS_REVIEWABLE", None)
    if path is None:
        return True
    return bool(import_string(path)(request, obj))


def get_best_rated() -> tuple[Model, float] | None:
    """Returns the best rated instance and its average score over all reviewable models (see
    ``reviewable_labels``), or None if there is none.
    """
    reviewable = Q(pk__in=[])
    for label in reviewable_labels():
        app_label, _, model = label.partition(".")
        reviewable |= Q(content_type__app_label=app_label, content_type__model=model)
    result = (
        Review.objects.filter(reviewable, active=True)
        .values("content_type_id", "content_id")
        .annotate(Avg("score"))
        .order_by("-score__avg")
        .first()
    )

    try:
        ctype = ContentType.objects.get_for_id(result["content_type_id"])
        content = ctype.model_class().objects.get(pk=result["content_id"])
        return content, result["score__avg"]
    except (TypeError, ObjectDoesNotExist):
        return None


def get_best_rated_for_model(instance: Model | type[Model]) -> tuple[Model, float] | None:
    """Returns the best rated instance and its average score for the given model or instance of a model, or None if
    there is none or the model is not reviewable (see ``reviewable_labels``).
    """
    if instance._meta.label_lower not in reviewable_labels():
        return None
    ctype = ContentType.objects.get_for_model(instance)

    result = (
        Review.objects.filter(content_type=ctype.id, active=True)
        .values("content_id")
        .annotate(Avg("score"))
        .order_by("-score__avg")
        .first()
    )

    try:
        content = ctype.model_class().objects.get(pk=result["content_id"])
        return content, result["score__avg"]
    except (TypeError, ObjectDoesNotExist):
        return None


def get_reviews_for_instance(instance):
    """Returns active reviews for given instance."""
    ctype = ContentType.objects.get_for_model(instance)
    return Review.objects.active().filter(content_type=ctype.id, content_id=instance.id)


def get_average_for_instance(instance):
    """Returns the average score and the amount of reviews for the given
    instance. Takes only active reviews into account.

    Returns (average, amount)
    """
    content_type = ContentType.objects.get_for_model(instance)
    query = Review.objects.filter(content_type=content_type.id, content_id=instance.id, active=True).aggregate(
        Avg("score"), Count("id")
    )

    return query.get("score__avg"), query.get("id__count")


def has_rated(request, instance):
    """Returns True if the current user has already rated for the given
    instance.
    """
    ctype = ContentType.objects.get_for_model(instance)

    try:
        if request.user.is_authenticated:
            Review.objects.get(content_type=ctype.id, content_id=instance.id, user=request.user)
        else:
            Review.objects.get(content_type=ctype.id, content_id=instance.id, session_id=request.session.session_key)
    except ObjectDoesNotExist:
        return False
    else:
        return True
