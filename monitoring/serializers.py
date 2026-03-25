from rest_framework import serializers

from monitoring.models import ContentItem, Flag, Keyword


class KeywordSerializer(serializers.ModelSerializer):
    """Serializer for creating and displaying Keyword objects."""

    class Meta:
        model = Keyword
        fields = ["id", "name", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_name(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Keyword name must not be empty.")
        return value.lower()


class ContentItemSerializer(serializers.ModelSerializer):
    """Read-only serializer for nested ContentItem representation."""

    class Meta:
        model = ContentItem
        fields = ["id", "title", "source", "last_updated"]


class FlagSerializer(serializers.ModelSerializer):
    """Full read serializer for Flag objects, including nested relations."""

    keyword_name = serializers.CharField(source="keyword.name", read_only=True)
    content_title = serializers.CharField(
        source="content_item.title", read_only=True
    )
    content_source = serializers.CharField(
        source="content_item.source", read_only=True
    )

    class Meta:
        model = Flag
        fields = [
            "id",
            "keyword",
            "keyword_name",
            "content_item",
            "content_title",
            "content_source",
            "score",
            "status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "keyword",
            "keyword_name",
            "content_item",
            "content_title",
            "content_source",
            "score",
            "created_at",
            "updated_at",
        ]


class FlagStatusUpdateSerializer(serializers.ModelSerializer):
    """Restricted serializer that only allows updating the `status` field."""

    class Meta:
        model = Flag
        fields = ["id", "status", "updated_at"]
        read_only_fields = ["id", "updated_at"]

    def validate_status(self, value: str) -> str:
        allowed = {Flag.STATUS_PENDING, Flag.STATUS_RELEVANT, Flag.STATUS_IRRELEVANT}
        if value not in allowed:
            raise serializers.ValidationError(
                f"Invalid status '{value}'. Allowed values: {sorted(allowed)}"
            )
        return value
