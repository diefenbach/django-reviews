"""The review views load an object by content type and id from the request. Only objects of the models listed in
``REVIEWS_MODELS`` may be loaded; everything else (a user account, an order, an unknown content type) is a 404, so a
visitor can neither read foreign objects through the review pages nor attach a review to them."""

import pytest
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.contrib.flatpages.models import FlatPage
from django.db import models
from django.http import HttpRequest
from django.urls import reverse

from reviews.models import Review

pytestmark = pytest.mark.django_db

UNKNOWN_CONTENT_TYPE_ID = 99999


@pytest.fixture
def page() -> FlatPage:
    """A reviewable object: flat pages are listed in REVIEWS_MODELS of the test settings."""
    return FlatPage.objects.create(url="/page/", title="Page")


@pytest.fixture
def victim() -> User:
    """An account whose e-mail address must not leak through the review pages."""
    return User.objects.create_user("victim", "victim@example.com", "secret", first_name="Victim")


def ids(obj: models.Model) -> dict[str, int]:
    """The POST fields that name ``obj``."""
    return {"content_type_id": ContentType.objects.get_for_model(obj).pk, "content_id": obj.pk}


def add_url(obj: models.Model) -> str:
    """The URL of the review form for ``obj``."""
    return reverse("reviews_add", args=[ContentType.objects.get_for_model(obj).pk, obj.pk])


def test_the_form_of_an_object_that_is_not_reviewable_is_not_found(client, victim):
    response = client.get(add_url(victim))

    assert response.status_code == 404
    assert "victim@example.com" not in response.content.decode()


def test_the_form_of_an_unknown_content_type_is_not_found(client):
    response = client.get(reverse("reviews_add", args=[UNKNOWN_CONTENT_TYPE_ID, 1]))

    assert response.status_code == 404


def test_without_the_setting_nothing_is_reviewable(client, page, settings):
    del settings.REVIEWS_MODELS

    response = client.get(add_url(page))

    assert response.status_code == 404


def test_a_review_of_a_reviewable_object_is_saved(client, page):
    response = client.post(add_url(page), {**ids(page), "score": "4.0", "comment": "Fine"})

    assert response.status_code == 302
    assert response["Location"] == reverse("reviews_thank_you")
    assert Review.objects.get().content == page


def test_posting_another_object_to_the_form_of_a_reviewable_one_saves_no_review(client, page, victim):
    """The form posts the object's ids again as hidden fields; the review must not go to the object they name."""
    response = client.post(add_url(page), {**ids(victim), "score": "5.0", "comment": "hacked"})

    assert response.status_code == 404
    assert not Review.objects.filter(content_type=ContentType.objects.get_for_model(User)).exists()


def test_saving_a_review_of_an_object_that_is_not_reviewable_is_not_found(client, victim):
    response = client.post(reverse("reviews_reedit"), {**ids(victim), "score": "5.0", "comment": "hacked"})

    assert response.status_code == 404
    assert not Review.objects.exists()


def test_saving_a_review_of_an_unknown_content_type_is_not_found(client):
    data = {"content_type_id": UNKNOWN_CONTENT_TYPE_ID, "content_id": 1, "score": "5.0"}

    response = client.post(reverse("reviews_reedit"), data)

    assert response.status_code == 404
    assert not Review.objects.exists()


def test_re_editing_a_review_of_an_object_that_is_not_reviewable_is_not_found(client, victim):
    response = client.post(reverse("reviews_reedit"), {**ids(victim), "score": "5.0", "edit": "Edit"})

    assert response.status_code == 404
    assert "victim@example.com" not in response.content.decode()


def test_the_preview_of_an_object_that_is_not_reviewable_is_not_found(client, victim):
    response = client.post(reverse("reviews_preview"), {**ids(victim), "score": "5.0"})

    assert response.status_code == 404


def test_the_preview_of_a_reviewable_object_shows_the_review(client, page):
    data = {**ids(page), "score": "4.0", "user_name": "Jane", "comment": "Fine"}

    response = client.post(reverse("reviews_preview"), data)

    assert response.status_code == 200
    assert "Jane" in response.content.decode()


def test_the_thank_you_page_does_not_load_an_object_that_is_not_reviewable(client, victim):
    """The page loads the last rated object from the session; the setting may have changed since it was saved."""
    session = client.session
    session["last-rated-object"] = list(ids(victim).values())
    session.save()

    response = client.get(reverse("reviews_thank_you"))

    assert response.status_code == 404


def test_re_editing_a_review_passes_the_reviewed_object_to_the_form(client, page):
    """Themes show the reviewed object on the form (django-lfs: its name and breadcrumbs)."""
    response = client.post(reverse("reviews_reedit"), {**ids(page), "score": "4.0", "edit": "Edit"})

    assert response.status_code == 200
    assert response.context["object"] == page


def test_saving_an_invalid_review_shows_the_form_again(client, page, settings):
    settings.REVIEWS_IS_NAME_REQUIRED = True

    response = client.post(reverse("reviews_reedit"), {**ids(page), "score": "4.0", "save": "Submit"})

    assert response.status_code == 200
    assert "This field is required" in response.content.decode()
    assert not Review.objects.exists()


def page_is_reviewable(request: HttpRequest, obj: models.Model) -> bool:
    """A REVIEWS_IS_REVIEWABLE hook for the tests: only flat pages that are not "hidden" may be reviewed."""
    return obj.title != "hidden"


@pytest.fixture
def hook(settings) -> None:
    """Lets the host project decide through ``page_is_reviewable``."""
    settings.REVIEWS_IS_REVIEWABLE = "tests.test_reviewable_objects.page_is_reviewable"


@pytest.fixture
def hidden_page() -> FlatPage:
    """A flat page of a reviewable model that the hook refuses."""
    return FlatPage.objects.create(url="/hidden/", title="hidden")


def test_the_form_of_an_object_the_hook_refuses_is_not_found(client, hook, hidden_page):
    response = client.get(add_url(hidden_page))

    assert response.status_code == 404
    assert "/hidden/" not in response.content.decode()


def test_posting_the_form_of_an_object_the_hook_refuses_saves_no_review(client, hook, hidden_page):
    response = client.post(add_url(hidden_page), {**ids(hidden_page), "score": "4.0", "comment": "Fine"})

    assert response.status_code == 404
    assert not Review.objects.exists()


def test_saving_a_review_of_an_object_the_hook_refuses_is_not_found(client, hook, hidden_page):
    response = client.post(reverse("reviews_reedit"), {**ids(hidden_page), "score": "4.0", "save": "Submit"})

    assert response.status_code == 404
    assert not Review.objects.exists()


def test_re_editing_and_previewing_an_object_the_hook_refuses_is_not_found(client, hook, hidden_page):
    data = {**ids(hidden_page), "score": "4.0", "edit": "Edit"}

    assert client.post(reverse("reviews_reedit"), data).status_code == 404
    assert client.post(reverse("reviews_preview"), data).status_code == 404


def test_the_thank_you_page_does_not_load_an_object_the_hook_refuses(client, hook, hidden_page):
    session = client.session
    session["last-rated-object"] = list(ids(hidden_page).values())
    session.save()

    response = client.get(reverse("reviews_thank_you"))

    assert response.status_code == 404


def staff_only(request: HttpRequest, obj: models.Model) -> bool:
    """A REVIEWS_IS_REVIEWABLE hook that decides by the visitor."""
    return request.user.is_staff


def test_the_hook_decides_by_the_request(client, settings, page):
    """A host project may decide by the visitor (e.g. staff may review unpublished objects)."""
    settings.REVIEWS_IS_REVIEWABLE = "tests.test_reviewable_objects.staff_only"
    User.objects.create_user("staff", "staff@example.com", "secret", is_staff=True)

    assert client.get(add_url(page)).status_code == 404
    client.login(username="staff", password="secret")
    assert client.get(add_url(page)).status_code == 200


def test_with_the_hook_an_object_it_accepts_is_reviewed(client, hook, page):
    response = client.post(add_url(page), {**ids(page), "score": "4.0", "comment": "Fine"})

    assert response.status_code == 302
    assert Review.objects.get().content == page
