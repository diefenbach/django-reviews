"""The preview shows a review before it is saved; its form posts the review on to the save view."""

import pytest
from django.contrib.contenttypes.models import ContentType
from django.contrib.flatpages.models import FlatPage
from django.db import models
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
