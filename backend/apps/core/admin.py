from django.contrib import admin

from apps.core.models import Job, Layer


@admin.register(Layer)
class LayerAdmin(admin.ModelAdmin):
    list_display = ("name", "title", "epsg_code", "tileset_path")
    search_fields = ("name", "title", "source_path")
    list_filter = ("epsg_code",)
    prepopulated_fields = {"name": ("title",)}


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ("title", "name", "status", "step", "progress", "layer", "created")
    search_fields = ("id", "title", "name", "error")
    list_filter = ("status", "created")
    readonly_fields = ("id", "created")
    date_hierarchy = "created"
