"""
suppression.py - Suppression rule enforcement.

RULE:
  If a flag was previously marked "irrelevant" AND the content item has NOT been
  updated since the flag was last updated → SKIP creating/updating the flag.

  Only re-surface the flag if content_item.last_updated > flag.updated_at,
  meaning the underlining content has changed since the human review.
"""

from __future__ import annotations

from monitoring.models import Flag


def is_suppressed(existing_flag: "Flag | None", content_last_updated) -> bool:
    """
    Determine whether flag creation should be suppressed.

    Args:
        existing_flag:        The existing Flag object (or None if it doesn't exist).
        content_last_updated: The `last_updated` DateTimeField value of the ContentItem.

    Returns:
        True  → skip / suppress the flag.
        False → proceed with creating or updating the flag.
    """
    if existing_flag is None:
        # No prior flag exists: never suppressed.
        return False

    if existing_flag.status != Flag.STATUS_IRRELEVANT:
        # Only suppress when the reviewer explicitly marked it irrelevant.
        return False

    # Suppress if content has NOT been updated after the flag was reviewed.
    if content_last_updated <= existing_flag.updated_at:
        return True

    # Content was updated after the irrelevant verdict → re-surface.
    return False
