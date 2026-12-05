from django.urls import path

from . import tiles, views

urlpatterns = [
    path("health/", views.health, name="health"),
    path("map-config/", views.map_config, name="map-config"),
    path("crs/", views.crs_info, name="crs-info"),
    path("layers/", views.layer_list, name="layer-list"),
    path("layers/<slug:name>/tiles/<path:path>", tiles.layer_tiles, name="layer-tiles"),
]
