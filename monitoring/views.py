"""
views.py - API views for the Content Monitoring & Flagging System.

All business logic lives in the service layer (monitoring/services/).
Views are responsible only for HTTP I/O: parsing requests and building responses.
"""

import logging

from rest_framework import generics, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from monitoring.models import Flag, Keyword
from monitoring.serializers import (
    FlagSerializer,
    FlagStatusUpdateSerializer,
    KeywordSerializer,
)
from monitoring.services.scanner import run_scan

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# POST /keywords/
# ---------------------------------------------------------------------------

class KeywordCreateView(generics.CreateAPIView):
    """
    POST /keywords/

    Create a new keyword for content scanning.
    Duplicate keyword names return a 400 validation error automatically
    because `name` is unique on the model.
    """

    queryset = Keyword.objects.all()
    serializer_class = KeywordSerializer


# ---------------------------------------------------------------------------
# POST /scan/
# ---------------------------------------------------------------------------

class ScanView(APIView):
    """
    POST /scan/

    Trigger a full content scan:
      1. Fetch external content (API or mock fallback).
      2. Save / deduplicate ContentItem records.
      3. Match all keywords → generate or update Flags.
      4. Enforce suppression rule on irrelevant flags.
    """

    def post(self, request: Request, *args, **kwargs) -> Response:
        logger.info("Scan triggered by %s", request.META.get("REMOTE_ADDR", "unknown"))
        result = run_scan()
        return Response(result, status=status.HTTP_200_OK)


# ---------------------------------------------------------------------------
# GET /flags/
# ---------------------------------------------------------------------------

class FlagListView(generics.ListAPIView):
    """
    GET /flags/

    List all flags with optional filtering and pagination.

    Query parameters:
      ?status=pending|relevant|irrelevant
      ?keyword=<keyword name>
    """

    serializer_class = FlagSerializer

    def get_queryset(self):
        qs = (
            Flag.objects.select_related("keyword", "content_item")
            .all()
        )

        status_filter = self.request.query_params.get("status")
        keyword_filter = self.request.query_params.get("keyword")

        if status_filter:
            qs = qs.filter(status=status_filter)

        if keyword_filter:
            qs = qs.filter(keyword__name__iexact=keyword_filter)

        return qs


# ---------------------------------------------------------------------------
# PATCH /flags/{id}/
# ---------------------------------------------------------------------------

class FlagUpdateView(generics.UpdateAPIView):
    """
    PATCH /flags/{id}/

    Update the `status` of a specific flag.
    Only the `status` field is writable; all other fields are read-only.
    """

    queryset = Flag.objects.all()
    serializer_class = FlagStatusUpdateSerializer
    http_method_names = ["patch"]  # Disallow full PUT; only partial updates.

    def partial_update(self, request: Request, *args, **kwargs) -> Response:
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        # Return the full flag representation after update.
        return Response(FlagSerializer(instance).data, status=status.HTTP_200_OK)
