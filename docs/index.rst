==========================================
Welcome to django-reviews's documentation!
==========================================

Installation
============

To install just do:

1. ``python setup.py install`` or ``pip install django-reviews``

2. Add reviews to ``INSTALLED_APPS``.

3. Add django-reviews' urls to urls.py

4. Add *django.template.context_processors.request* to ``TEMPLATES`` settings.
   (If it isn't already).

Settings
========

There are several settings which you can use within settings.py:

REVIEWS_MODELS

    The models whose objects can be reviewed, as ``"app_label.model"``, e.g.
    ``REVIEWS_MODELS = ["catalog.product"]``. The review views answer 404 for
    objects of any other model and for unknown content types. Without this
    setting nothing can be reviewed.

REVIEWS_IS_REVIEWABLE

    The dotted path of a callable ``(request, obj) -> bool`` that decides
    whether an object of ``REVIEWS_MODELS`` may be reviewed, e.g. to refuse
    unpublished objects. The review views answer 404 when it returns False.
    Without this setting every object of ``REVIEWS_MODELS`` is reviewable.

REVIEWS_IS_MODERATED

    If True the admin has to publish a review manually. Otherwise a review is
    public right after it has been added.

REVIEWS_SHOW_PREVIEW

    If True a preview is displayed to the user before he can submit the review.

REVIEWS_IS_EMAIL_REQUIRED

    If True the e-mail field of the review is mandatory. (if the user is anonymous)

REVIEWS_IS_NAME_REQUIRED

    If True the name field of the review is mandatory. (if the user is anonymous)

Usage
=====

Add the provided tags to your templates::

    {% load reviews_tags %}

    <html>
        <head>
            <title>{{ flatpage.title }}</title>
        </head>
        <body>
            {{ flatpage.content }}
            {% average_for_instance flatpage %}

            <hr>
            {% reviews_for_instance flatpage %}

        </body>
    </html>


Example
=======

There is a simple example provided with this product.

To install it just make sure *django.contrib.flatpages* has been installed (a
flatpage will serve as our test content), add reviews.example to
*INSTALLED_APPS* and set ``REVIEWS_MODELS = ["flatpages.flatpage"]``.

Now add a flatpage and browse to it. You should be able to add reviews to the
flatpage now.

Indices and tables
==================

* :ref:`genindex`
* :ref:`modindex`
* :ref:`search`

