"""
matcher.py - Deterministic keyword scoring logic.

Scoring rules (case-insensitive):
  100 - Exact match in title   (e.g. title == keyword)
   70 - Partial match in title (keyword is a substring of title)
   40 - Keyword found in body
    0 - No match → no flag created
"""

from __future__ import annotations


def compute_score(keyword_name: str, title: str, body: str) -> int:
    """
    Compute a relevance score for a keyword against a content item.

    Args:
        keyword_name: The keyword string to search for.
        title:        The title of the content item.
        body:         The body text of the content item.

    Returns:
        An integer score (100, 70, 40) or 0 if no match is found.
    """
    kw = keyword_name.strip().lower()
    title_lower = title.lower()
    body_lower = body.lower()

    if not kw:
        return 0

    # Exact match in title (entire title equals keyword)
    if title_lower == kw:
        return 100

    # Partial match in title (keyword is a substring of title)
    if kw in title_lower:
        return 70

    # Match in body
    if kw in body_lower:
        return 40

    return 0
