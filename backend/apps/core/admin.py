from django.contrib import admin

from apps.core.models import Layer


@admin.register(Layer)
class LayerAdmin(admin.ModelAdmin):
    list_display = ("name", "title", "epsg_code", "tileset_path")
    search_fields = ("name", "title", "source_path")
    list_filter = ("epsg_code",)
    prepopulated_fields = {"name": ("title",)}
