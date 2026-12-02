"""Thelawala hybrid grocery search engine."""

from __future__ import annotations

from functools import lru_cache
from typing import Optional

__version__ = "0.2.0"
__all__ = ["get_default_engine", "search"]


@lru_cache(maxsize=2)
def get_default_engine(semantic: Optional[bool] = None):
    """Build (and cache) the default engine for the local project.

    Importing the package stays cheap; the catalogue and indexes are created
    only when this function or :func:`search` is called.  Pass ``semantic=False``
    for a fast lexical-only engine.
    """

    from .engine import SearchEngine

    return SearchEngine.from_config(semantic=semantic)


def search(query: str, top_k: int = 10, semantic: Optional[bool] = None) -> list[str]:
    """Return at most ``top_k`` ranked SKU ids for a customer query.

    This is the small convenience API described in the assignment.  The richer
    :meth:`thelawala_search.engine.SearchEngine.search` method remains available
    when the caller needs parsed intent, ranking reasons and diagnostics.
    """

    return [
        result.sku
        for result in get_default_engine(semantic).search(query, top_k=top_k).results
    ]
