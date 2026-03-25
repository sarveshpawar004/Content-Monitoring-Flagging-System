"""
scanner.py - Content fetching, saving, and scan orchestration.

This module:
  1. Fetches content from a public API (JSONPlaceholder) with a fallback to mock data.
  2. Saves / updates ContentItem records (deduplication by title+source).
  3. Iterates over all keywords, computes scores, enforces suppression, and
     creates or updates Flag records.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

import requests
from django.db import transaction
from django.utils import timezone as dj_timezone

from monitoring.models import ContentItem, Flag, Keyword
from monitoring.services.matcher import compute_score
from monitoring.services.suppression import is_suppressed

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Public API target; falls back to MOCK_CONTENT on any network error.
# ---------------------------------------------------------------------------
EXTERNAL_API_URL = "https://jsonplaceholder.typicode.com/posts"
CONTENT_SOURCE = "jsonplaceholder"

MOCK_CONTENT: list[dict[str, Any]] = [
    {
        "title": "Python is the best programming language",
        "body": (
            "Python's simplicity and readability make it the most popular "
            "language for data science, automation and web development."
        ),
    },
    {
        "title": "Introduction to Django Framework",
        "body": (
            "Django is a high-level Python web framework that encourages "
            "rapid development and clean, pragmatic design."
        ),
    },
    {
        "title": "REST API design principles",
        "body": (
            "Building robust APIs with Django REST Framework requires "
            "understanding resources, serializers and viewsets."
        ),
    },
    {
        "title": "Machine Learning with scikit-learn",
        "body": (
            "Python is widely used in machine learning projects thanks to "
            "libraries like scikit-learn, TensorFlow and PyTorch."
        ),
    },
    {
        "title": "Database optimisation tips",
        "body": (
            "Proper indexing, query optimisation and caching middleware can "
            "drastically improve your Django application performance."
        ),
    },
]


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _fetch_from_api() -> list[dict[str, str]]:
    """
    Try to pull posts from JSONPlaceholder.

    Returns a list of dicts with 'title' and 'body' keys.
    Falls back to MOCK_CONTENT on any error.
    """
    try:
        response = requests.get(EXTERNAL_API_URL, timeout=10)
        response.raise_for_status()
        posts = response.json()
        logger.info("Fetched %d posts from external API.", len(posts))
        return [{"title": p["title"], "body": p["body"]} for p in posts[:20]]
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "External API unavailable (%s). Falling back to mock content.", exc
        )
        return [{"title": item["title"], "body": item["body"]} for item in MOCK_CONTENT]


def _save_content_item(title: str, body: str, now: datetime) -> ContentItem:
    """
    Upsert a ContentItem by (title, source).

    If the item already exists and the body has changed, we update both
    the body and last_updated so suppression logic can re-surface stale flags.
    """
    item, created = ContentItem.objects.get_or_create(
        title=title,
        source=CONTENT_SOURCE,
        defaults={"body": body, "last_updated": now},
    )

    if not created:
        changed = item.body != body
        if changed:
            item.body = body
            item.last_updated = now
            item.save(update_fields=["body", "last_updated"])

    return item


def _process_item(
    content_item: ContentItem,
    keywords: list[Keyword],
) -> dict[str, int]:
    """
    Match every keyword against a single ContentItem and persist flags.

    Returns a summary dict: {"created": N, "updated": N, "suppressed": N}
    """
    stats = {"created": 0, "updated": 0, "suppressed": 0}

    for keyword in keywords:
        score = compute_score(keyword.name, content_item.title, content_item.body)
        if score == 0:
            continue  # No match → nothing to do.

        # Retrieve any existing flag for this keyword-content pair.
        existing_flag: Flag | None = Flag.objects.filter(
            keyword=keyword, content_item=content_item
        ).first()

        # Enforce suppression rule.
        if is_suppressed(existing_flag, content_item.last_updated):
            stats["suppressed"] += 1
            logger.debug(
                "Suppressed flag for keyword='%s' on content id=%d",
                keyword.name,
                content_item.pk,
            )
            continue

        if existing_flag is None:
            Flag.objects.create(
                keyword=keyword,
                content_item=content_item,
                score=score,
                status=Flag.STATUS_PENDING,
            )
            stats["created"] += 1
        else:
            # Update score; reset to pending only if it was not already reviewed.
            existing_flag.score = score
            if existing_flag.status == Flag.STATUS_IRRELEVANT:
                # Content changed (suppression didn't block us), so re-open.
                existing_flag.status = Flag.STATUS_PENDING
            existing_flag.save(update_fields=["score", "status", "updated_at"])
            stats["updated"] += 1

    return stats


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

@transaction.atomic
def run_scan() -> dict[str, Any]:
    """
    Execute a full content scan.

    Steps:
      1. Fetch content (API or mock fallback).
      2. Upsert ContentItem records.
      3. Match all keywords against each item.
      4. Create / update / suppress flags according to business rules.

    Returns a summary dict suitable for returning in the API response.
    """
    keywords = list(Keyword.objects.all())
    if not keywords:
        return {
            "status": "completed",
            "message": "No keywords defined. Add keywords first.",
            "items_processed": 0,
            "flags_created": 0,
            "flags_updated": 0,
            "flags_suppressed": 0,
        }

    raw_content = _fetch_from_api()
    now = dj_timezone.now()

    totals = {"created": 0, "updated": 0, "suppressed": 0}

    for raw in raw_content:
        content_item = _save_content_item(raw["title"], raw["body"], now)
        item_stats = _process_item(content_item, keywords)
        for key in totals:
            totals[key] += item_stats[key]

    return {
        "status": "completed",
        "items_processed": len(raw_content),
        "flags_created": totals["created"],
        "flags_updated": totals["updated"],
        "flags_suppressed": totals["suppressed"],
    }
