from django.contrib import admin

from monitoring.models import ContentItem, Flag, Keyword


@admin.register(Keyword)
class KeywordAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "created_at")
    search_fields = ("name",)
    ordering = ("-created_at",)


@admin.register(ContentItem)
class ContentItemAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "source", "last_updated", "created_at")
    search_fields = ("title", "source")
    list_filter = ("source",)
    ordering = ("-created_at",)
    readonly_fields = ("created_at",)


@admin.register(Flag)
class FlagAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "keyword",
        "content_item_title",
        "score",
        "status",
        "created_at",
        "updated_at",
    )
    list_filter = ("status", "keyword")
    search_fields = ("keyword__name", "content_item__title")
    ordering = ("-created_at",)
    readonly_fields = ("created_at", "updated_at", "keyword", "content_item", "score")

    @admin.display(description="Content Title")
    def content_item_title(self, obj: Flag) -> str:
        return obj.content_item.title[:60]
