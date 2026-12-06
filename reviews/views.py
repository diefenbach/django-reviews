from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ObjectDoesNotExist
from django.db.models import Model
from django.forms import ModelForm
from django.forms.utils import ErrorList
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import render
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from reviews import signals as reviews_signals
from reviews import utils as reviews_utils
from reviews.models import Review
from reviews.settings import SCORE_CHOICES


class ReviewAddForm(ModelForm):
    """Form to add a review."""

    class Meta:
        model = Review
        fields = ("user_name", "user_email", "comment", "score")

    def clean(self) -> dict:
        """Requires the name and the e-mail address of an anonymous reviewer if the settings
        ``REVIEWS_IS_NAME_REQUIRED`` and ``REVIEWS_IS_EMAIL_REQUIRED`` say so. Needs the request attached to the form
        as ``form.request``.
        """
        # For an anonymous user the name is required. Please note that the
        # request has to be passed explicitly to the form object (see add_form)
        msg = _("This field is required")

        if self.request.user.is_anonymous:
            if settings.REVIEWS_IS_NAME_REQUIRED:
                if self.cleaned_data.get("user_name", "") == "":
                    self._errors["user_name"] = ErrorList([msg])
            if settings.REVIEWS_IS_EMAIL_REQUIRED:
                if self.cleaned_data.get("user_email", "") == "":
                    self._errors["user_email"] = ErrorList([msg])

        return self.cleaned_data


def _get_reviewable_object(
    request: HttpRequest, content_type_id: str | int | None, content_id: str | int | None
) -> Model:
    """Returns the object with ``content_id`` of the content type ``content_type_id``. Raises Http404 if the content
    type is unknown, its model is not listed in the setting ``REVIEWS_MODELS`` (``"app_label.model"``; nothing is
    reviewable without it), the object does not exist, or the hook ``REVIEWS_IS_REVIEWABLE`` refuses it (see
    ``reviews_utils.is_reviewable``).
    """
    try:
        model = ContentType.objects.get_for_id(content_type_id).model_class()
    except (ObjectDoesNotExist, ValueError, TypeError):
        raise Http404
    if model is None or model._meta.label_lower not in reviews_utils.reviewable_labels():
        raise Http404
    try:
        obj = model._default_manager.get(pk=content_id)
    except (ObjectDoesNotExist, ValueError, TypeError):
        raise Http404
    if not reviews_utils.is_reviewable(request, obj):
        raise Http404
    return obj


def add_form(
    request: HttpRequest, content_type_id: str, content_id: str, template_name: str = "reviews/review_form.html"
) -> HttpResponse:
    """Displays the form to add a review. Dispatches the POST request of the form to save or preview. Raises Http404
    if the object is not reviewable or the POST names another object than the URL.
    """
    obj = _get_reviewable_object(request, content_type_id, content_id)

    if reviews_utils.has_rated(request, obj):
        return HttpResponseRedirect(reverse("reviews_already_rated"))

    scores = []
    for i, score in enumerate(SCORE_CHOICES):
        scores.append(
            {
                "title": score[0],
                "value": score[0],
                "z_index": 10 - i,
                "width": (i + 1) * 25,
            }
        )

    if request.method == "POST":
        # save and preview load the object from the POST; it must be the object checked above.
        posted = (request.POST.get("content_type_id"), request.POST.get("content_id"))
        if posted != (str(content_type_id), str(content_id)):
            raise Http404
        form = ReviewAddForm(data=request.POST)
        # "Attach" the request to the form instance in order to get the user
        # out of the request within the clean method of the form (see above).
        form.request = request
        if form.is_valid():
            if settings.REVIEWS_SHOW_PREVIEW:
                return preview(request)
            else:
                return save(request)
    else:
        form = ReviewAddForm()

    return render(
        request,
        template_name,
        {
            "content_type_id": content_type_id,
            "content_id": content_id,
            "object": obj,
            "form": form,
            "scores": scores,
            "show_preview": settings.REVIEWS_SHOW_PREVIEW,
        },
    )


def reedit(request: HttpRequest, template_name: str = "reviews/review_form.html") -> HttpResponse:
    """Displays a form to edit a review. This is used if a reviewer re-edits
    a review after she has previewed it.
    """
    # get object
    content_type_id = request.POST.get("content_type_id")
    content_id = request.POST.get("content_id")
    obj = _get_reviewable_object(request, content_type_id, content_id)

    if reviews_utils.has_rated(request, obj):
        return HttpResponseRedirect(reverse("reviews_already_rated"))

    scores = []
    for i, score in enumerate(SCORE_CHOICES):
        scores.append(
            {
                "title": score[0],
                "value": score[0],
                "current": str(score[0]) == request.POST.get("score"),
                "z_index": 10 - i,
                "width": (i + 1) * 25,
            }
        )

    form = ReviewAddForm(data=request.POST)
    form.request = request
    return render(
        request,
        template_name,
        {
            "content_type_id": content_type_id,
            "content_id": content_id,
            "form": form,
            "scores": scores,
            "object": obj,
            "show_preview": settings.REVIEWS_SHOW_PREVIEW,
        },
    )


def reedit_or_save(request: HttpRequest) -> HttpResponse:
    """Edits or saves a review dependent on which button has been pressed."""
    if request.POST.get("edit"):
        return reedit(request)
    else:
        return save(request)


def save(request: HttpRequest) -> HttpResponse:
    """Saves a review of the object named by the POST fields ``content_type_id`` and ``content_id`` and redirects to
    the thank-you page; shows the form with its errors again if the review is invalid. Redirects to the
    already-rated page if the visitor has rated the object before. Raises Http404 if that object is not reviewable
    (see ``_get_reviewable_object``).
    """
    obj = _get_reviewable_object(request, request.POST.get("content_type_id"), request.POST.get("content_id"))
    if reviews_utils.has_rated(request, obj):
        return HttpResponseRedirect(reverse("reviews_already_rated"))
    form = ReviewAddForm(data=request.POST)
    form.request = request
    if form.is_valid():
        if not request.session.session_key:
            request.session.create()

        new_review = form.save(commit=False)
        new_review.content = obj
        new_review.session_id = request.session.session_key
        new_review.ip_address = request.META.get("REMOTE_ADDR")
        if request.user.is_authenticated:
            new_review.user = request.user
        new_review.active = not settings.REVIEWS_IS_MODERATED
        new_review.save()

        # Fire up signal
        reviews_signals.review_added.send(new_review)

        # Save data of the rated object within session (for thank-you page)
        request.session["last-rated-object"] = [new_review.content_type_id, new_review.content_id]

        return HttpResponseRedirect(reverse("reviews_thank_you"))

    return reedit(request)


def preview(request: HttpRequest, template_name: str = "reviews/review_preview.html") -> HttpResponse:
    """Displays a preview of the review; shows the form with its errors again if the review is invalid. Raises
    Http404 if the object named by the POST fields is not reviewable (see ``_get_reviewable_object``).
    """
    content_type_id = request.POST.get("content_type_id")
    content_id = request.POST.get("content_id")
    obj = _get_reviewable_object(request, content_type_id, content_id)
    form = ReviewAddForm(data=request.POST)
    form.request = request
    if not form.is_valid():
        return reedit(request)

    if request.user.is_authenticated:
        name = request.user.get_full_name()
        email = request.user.email
    else:
        name = request.POST.get("user_name")
        email = request.POST.get("user_email")

    return render(
        request,
        template_name,
        {
            "score": form.cleaned_data["score"],
            "object": obj,
            "name": name,
            "email": email,
        },
    )


def thank_you(request: HttpRequest, template_name: str = "reviews/thank_you.html") -> HttpResponse:
    """Displays a thank you page."""
    if "last-rated-object" in request.session:
        content_type_id, content_id = request.session.get("last-rated-object")
        obj = _get_reviewable_object(request, content_type_id, content_id)
        del request.session["last-rated-object"]
    else:
        obj = None

    return render(
        request,
        template_name,
        {
            "object": obj,
        },
    )


def already_rated(request, template_name="reviews/already_rated.html"):
    """Displays a already rated page."""
    return render(request, template_name)
