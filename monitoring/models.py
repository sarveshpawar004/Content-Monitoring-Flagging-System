from django.db import models


class Keyword(models.Model):
    """Stores keywords used for content matching."""

    name = models.CharField(max_length=255, unique=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Keyword"
        verbose_name_plural = "Keywords"

    def __str__(self):
        return self.name


class ContentItem(models.Model):
    """Represents a piece of external content fetched and stored by the scanner."""

    title = models.CharField(max_length=500)
    body = models.TextField()
    source = models.CharField(max_length=255)
    last_updated = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        # Ensure deduplication: a given title+source pair is unique.
        unique_together = [("title", "source")]
        ordering = ["-created_at"]
        verbose_name = "Content Item"
        verbose_name_plural = "Content Items"

    def __str__(self):
        return f"[{self.source}] {self.title}"


class Flag(models.Model):
    """Represents a match between a keyword and a content item with a relevance score."""

    STATUS_PENDING = "pending"
    STATUS_RELEVANT = "relevant"
    STATUS_IRRELEVANT = "irrelevant"

    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_RELEVANT, "Relevant"),
        (STATUS_IRRELEVANT, "Irrelevant"),
    ]

    keyword = models.ForeignKey(
        Keyword, on_delete=models.CASCADE, related_name="flags"
    )
    content_item = models.ForeignKey(
        ContentItem, on_delete=models.CASCADE, related_name="flags"
    )
    score = models.IntegerField()
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        # No duplicate flags for the same keyword–content pair.
        unique_together = [("keyword", "content_item")]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["keyword", "content_item"]),
        ]
        ordering = ["-created_at"]
        verbose_name = "Flag"
        verbose_name_plural = "Flags"

    def __str__(self):
        return (
            f"Flag(keyword='{self.keyword.name}', "
            f"content='{self.content_item.title[:40]}', "
            f"score={self.score}, status={self.status})"
        )
