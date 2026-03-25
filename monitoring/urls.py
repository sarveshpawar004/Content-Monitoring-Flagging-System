from django.urls import path

from monitoring.views import (
    FlagListView,
    FlagUpdateView,
    KeywordCreateView,
    ScanView,
)

app_name = "monitoring"

urlpatterns = [
    # Keyword management
    path("keywords/", KeywordCreateView.as_view(), name="keyword-create"),

    # Content scan
    path("scan/", ScanView.as_view(), name="scan"),

    # Flag listing with filtering
    path("flags/", FlagListView.as_view(), name="flag-list"),

    # Flag status update (PATCH only)
    path("flags/<int:pk>/", FlagUpdateView.as_view(), name="flag-update"),
]
