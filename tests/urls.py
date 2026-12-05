"""URLs to run django-reviews' tests on their own."""

from django.urls import include, path

urlpatterns = [path("reviews/", include("reviews.urls"))]
