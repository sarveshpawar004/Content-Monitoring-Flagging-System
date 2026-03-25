"""
tests.py - Unit tests for the Content Monitoring & Flagging System.

Covers:
  - Matching logic  (matcher.py)
  - Suppression rule (suppression.py)
  - API endpoints    (integration tests)
"""

from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from monitoring.models import ContentItem, Flag, Keyword
from monitoring.services.matcher import compute_score
from monitoring.services.suppression import is_suppressed


# ===========================================================================
# Matcher tests
# ===========================================================================

class ComputeScoreTests(TestCase):
    """Tests for the deterministic scoring function."""

    def test_exact_title_match_scores_100(self):
        self.assertEqual(compute_score("python", "python", "Some body text."), 100)

    def test_exact_title_match_case_insensitive(self):
        self.assertEqual(compute_score("Python", "PYTHON", "ignored body"), 100)

    def test_partial_title_match_scores_70(self):
        self.assertEqual(
            compute_score("python", "Learning python programming", "body"), 70
        )

    def test_partial_title_case_insensitive(self):
        self.assertEqual(
            compute_score("django", "Welcome to Django World", "body"), 70
        )

    def test_body_match_scores_40(self):
        self.assertEqual(
            compute_score("rest", "An unrelated title", "Learn REST API design"), 40
        )

    def test_body_match_case_insensitive(self):
        self.assertEqual(
            compute_score("API", "An unrelated title", "learn api design basics"), 40
        )

    def test_no_match_scores_zero(self):
        self.assertEqual(compute_score("xyz123", "Hello World", "Foo bar baz"), 0)

    def test_empty_keyword_scores_zero(self):
        self.assertEqual(compute_score("", "Hello World", "Python body"), 0)
        self.assertEqual(compute_score("   ", "Hello World", "Python body"), 0)

    def test_title_match_takes_priority_over_body(self):
        # Keyword in both title and body → score should be 70 (partial title),
        # not 40 (body only).
        self.assertEqual(
            compute_score("django", "All about django", "django is great"), 70
        )

    def test_exact_title_beats_partial(self):
        self.assertEqual(compute_score("django", "django", "django is great"), 100)


# ===========================================================================
# Suppression tests
# ===========================================================================

class SuppressionTests(TestCase):
    """Tests for the suppression rule enforced in suppression.py."""

    def _make_content_item(self, last_updated=None) -> ContentItem:
        if last_updated is None:
            last_updated = timezone.now()
        return ContentItem.objects.create(
            title="Test Content",
            body="Test body",
            source="test",
            last_updated=last_updated,
        )

    def _make_keyword(self) -> Keyword:
        return Keyword.objects.create(name="testkey")

    def _make_flag(self, keyword, content_item, flag_status) -> Flag:
        flag = Flag.objects.create(
            keyword=keyword,
            content_item=content_item,
            score=40,
            status=flag_status,
        )
        return flag

    # --- No existing flag ---

    def test_no_existing_flag_not_suppressed(self):
        result = is_suppressed(None, timezone.now())
        self.assertFalse(result)

    # --- Irrelevant flag, content NOT updated since review ---

    def test_suppressed_when_irrelevant_and_content_not_updated(self):
        now = timezone.now()
        content = self._make_content_item(last_updated=now - timedelta(hours=1))
        kw = self._make_keyword()
        flag = self._make_flag(kw, content, Flag.STATUS_IRRELEVANT)
        # content.last_updated is older than flag.updated_at → suppressed
        self.assertTrue(is_suppressed(flag, content.last_updated))

    # --- Irrelevant flag, content updated AFTER review ---

    def test_not_suppressed_when_content_updated_after_flag(self):
        kw = self._make_keyword()
        content = self._make_content_item(last_updated=timezone.now() - timedelta(hours=2))
        flag = self._make_flag(kw, content, Flag.STATUS_IRRELEVANT)

        # Simulate content being updated AFTER the flag was reviewed.
        future_last_updated = flag.updated_at + timedelta(hours=1)
        self.assertFalse(is_suppressed(flag, future_last_updated))

    # --- Pending flag ---

    def test_pending_flag_never_suppressed(self):
        kw = self._make_keyword()
        content = self._make_content_item()
        flag = self._make_flag(kw, content, Flag.STATUS_PENDING)
        self.assertFalse(is_suppressed(flag, content.last_updated))

    # --- Relevant flag ---

    def test_relevant_flag_never_suppressed(self):
        kw = self._make_keyword()
        content = self._make_content_item()
        flag = self._make_flag(kw, content, Flag.STATUS_RELEVANT)
        self.assertFalse(is_suppressed(flag, content.last_updated))


# ===========================================================================
# API endpoint integration tests
# ===========================================================================

class KeywordAPITests(APITestCase):
    """Tests for POST /keywords/."""

    def setUp(self):
        self.client = APIClient()

    def test_create_keyword_success(self):
        response = self.client.post("/keywords/", {"name": "python"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["name"], "python")

    def test_create_keyword_empty_name_rejected(self):
        response = self.client.post("/keywords/", {"name": ""}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_keyword_whitespace_name_rejected(self):
        response = self.client.post("/keywords/", {"name": "   "}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_duplicate_keyword_rejected(self):
        Keyword.objects.create(name="django")
        response = self.client.post("/keywords/", {"name": "django"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_keyword_name_stored_lowercase(self):
        response = self.client.post("/keywords/", {"name": "PYTHON"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["name"], "python")


class FlagAPITests(APITestCase):
    """Tests for GET /flags/ and PATCH /flags/{id}/."""

    def setUp(self):
        self.client = APIClient()
        self.keyword = Keyword.objects.create(name="django")
        self.content = ContentItem.objects.create(
            title="Django REST Framework guide",
            body="Build APIs with django",
            source="test",
            last_updated=timezone.now(),
        )
        self.flag = Flag.objects.create(
            keyword=self.keyword,
            content_item=self.content,
            score=70,
            status=Flag.STATUS_PENDING,
        )

    def test_list_flags(self):
        response = self.client.get("/flags/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(response.data["results"]), 1)

    def test_filter_flags_by_status(self):
        response = self.client.get("/flags/?status=pending")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for item in response.data["results"]:
            self.assertEqual(item["status"], "pending")

    def test_filter_flags_by_keyword(self):
        response = self.client.get("/flags/?keyword=django")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for item in response.data["results"]:
            self.assertEqual(item["keyword_name"], "django")

    def test_patch_flag_status_to_relevant(self):
        response = self.client.patch(
            f"/flags/{self.flag.pk}/", {"status": "relevant"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.flag.refresh_from_db()
        self.assertEqual(self.flag.status, Flag.STATUS_RELEVANT)

    def test_patch_flag_invalid_status(self):
        response = self.client.patch(
            f"/flags/{self.flag.pk}/", {"status": "unknown"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_patch_flag_not_found(self):
        response = self.client.patch(
            "/flags/99999/", {"status": "relevant"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
