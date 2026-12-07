from django.urls import path

from . import tiles, views

urlpatterns = [
    path("health/", views.health, name="health"),
    path("map-config/", views.map_config, name="map-config"),
    path("crs/", views.crs_info, name="crs-info"),
    path("jobs/", views.job_list, name="job-list"),
    path("jobs/<uuid:job_id>/", views.job_detail, name="job-detail"),
    path("layers/", views.layer_list, name="layer-list"),
    path("layers/<slug:name>/tiles/<path:path>", tiles.layer_tiles, name="layer-tiles"),
]
