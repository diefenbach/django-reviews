"""The preview shows a review before it is saved; its form posts the review on to the save view."""

import re

import pytest
from django.contrib.contenttypes.models import ContentType
from django.contrib.flatpages.models import FlatPage
from django.db import models
from django.test import Client
from django.urls import reverse

from reviews.models import Review

pytestmark = pytest.mark.django_db


@pytest.fixture
def page() -> FlatPage:
    """A reviewable object: flat pages are listed in REVIEWS_MODELS of the test settings."""
    return FlatPage.objects.create(url="/page/", title="Page")


def ids(obj: models.Model) -> dict[str, int]:
    """The POST fields that name ``obj``."""
    return {"content_type_id": ContentType.objects.get_for_model(obj).pk, "content_id": obj.pk}


def test_the_preview_of_a_review_with_an_invalid_score_shows_the_form_again(client, page):
    response = client.post(reverse("reviews_preview"), {**ids(page), "score": "abc"})

    assert response.status_code == 200
    assert "Select a valid choice" in response.content.decode()
    assert not Review.objects.exists()


def test_a_review_submitted_from_the_preview_is_saved_with_csrf_checks(page, settings):
    """The browser posts the form of the preview page, so that page must carry the CSRF token."""
    settings.MIDDLEWARE = [*settings.MIDDLEWARE, "django.middleware.csrf.CsrfViewMiddleware"]
    client = Client(enforce_csrf_checks=True)
    client.get(reverse("reviews_add", args=list(ids(page).values())))
    data = {**ids(page), "score": "4.0", "comment": "Fine"}
    preview = client.post(
        reverse("reviews_preview"), {**data, "csrfmiddlewaretoken": client.cookies["csrftoken"].value}
    )
    token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', preview.content.decode())
    assert token, "the preview form has no CSRF token"

    response = client.post(reverse("reviews_reedit"), {**data, "save": "Submit", "csrfmiddlewaretoken": token[1]})

    assert response.status_code == 302
    assert Review.objects.get().content == page
