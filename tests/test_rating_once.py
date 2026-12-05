"""A visitor may review an object only once: every way to save a review must refuse a second one."""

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


def test_saving_a_second_review_through_re_edit_is_refused(client, page):
    client.post(reverse("reviews_reedit"), {**ids(page), "score": "4.0", "save": "Submit"})

    response = client.post(reverse("reviews_reedit"), {**ids(page), "score": "5.0", "save": "Submit"})

    assert response.status_code == 302
    assert response["Location"] == reverse("reviews_already_rated")
    assert Review.objects.count() == 1


def test_posting_another_reviewable_object_to_the_form_of_another_saves_no_review(client, page):
    """The form posts the object's ids again as hidden fields; the URL's object is the one checked for a rating, so
    the review must not go to another object named in the POST (that would bypass the already-rated check)."""
    other = FlatPage.objects.create(url="/other/", title="Other")
    url = reverse("reviews_add", args=[ContentType.objects.get_for_model(page).pk, page.pk])

    response = client.post(url, {**ids(other), "score": "5.0"})

    assert response.status_code == 404
    assert not Review.objects.exists()
