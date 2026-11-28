"""Page-number pagination for every list endpoint.

A client asks for ``?page=2`` and, up to ``max_page_size``, ``?page_size=50``. The response
is ``{"count", "next", "previous", "results"}``.
"""

from __future__ import annotations

from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 100
