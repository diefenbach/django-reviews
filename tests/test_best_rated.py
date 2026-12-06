"""The best rated objects come only from the models in ``REVIEWS_MODELS``. Reviews of other objects can exist from
before 3.0.0, when any object could be reviewed; they must not bring those objects (an account, an order) to a page."""

import pytest
from django.contrib.auth.models import User
from django.contrib.flatpages.models import FlatPage

from reviews.models import Review
from reviews.utils import get_best_rated, get_best_rated_for_model

pytestmark = pytest.mark.django_db


@pytest.fixture
def page() -> FlatPage:
    """A reviewable object with an average score of 3."""
    page = FlatPage.objects.create(url="/page/", title="Page")
    Review.objects.create(content=page, score=3.0, active=True)
    return page


@pytest.fixture
def victim() -> User:
    """An account that is not reviewable but has a better review left from before 3.0.0."""
    victim = User.objects.create_user("victim", "victim@example.com", "secret")
    Review.objects.create(content=victim, score=5.0, active=True)
    return victim


def test_the_best_rated_object_is_a_reviewable_one(page, victim):
    assert get_best_rated() == (page, 3.0)


def test_there_is_no_best_rated_object_of_a_model_that_is_not_reviewable(page, victim):
    assert get_best_rated_for_model(victim) is None


def test_the_best_rated_object_of_a_reviewable_model(page, victim):
    assert get_best_rated_for_model(FlatPage) == (page, 3.0)
