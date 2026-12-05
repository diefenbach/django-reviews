What is it?
===========

A review consists of a comment and a rating. Reviews can be attached to
arbitrary content objects.

Features:
=========

* Anonymous / personalized reviews
* Flexible rating scores
* Optional moderation
* Optional preview

Documentation
=============

For more documentation please visit: http://packages.python.org/django-reviews/

Changes
=======
3.0.0 (unreleased)
------------------
* Security: the review views load only objects of the models listed in the new
  setting ``REVIEWS_MODELS`` and answer 404 for every other object and for
  unknown content types. Before, any object could be loaded by content type
  and id (e.g. user accounts or orders) and a review attached to it.
  Breaking: without ``REVIEWS_MODELS`` nothing can be reviewed; add e.g.
  ``REVIEWS_MODELS = ["catalog.product"]`` to your settings.
* Fix the preview (``is_authenticated`` is a property).
* Fix re-editing a review.
* Show the form with its errors again when saving an invalid review (was a 500).
* Tests run on their own with ``bin/test``.

1.2.1 (2017-03-03)
------------------
* Handle review requests which does not exist (Maciej Wiśniowski)

1.2 (2017-02-19)
----------------
* Adds Django 1.10 support

1.1 (2015-04-20)
----------------
* Adds Django 1.8 support

1.0 (2014-06-08)
----------------
* Adds Django 1.6 support

0.2.1 (2009-10-17)
------------------
* Added more tests
* Updated installation section of documentation

0.2.0 (2009-10-13)
------------------
* Added ``get_best_rated`` and ``get_best_rated_for model`` methods
* Added tests for utils' methods

0.1.1 (2009-10-13)
------------------
* Added documentation
* Added a simple example

0.1.0 (2009-10-11)
------------------
* Initial public release
