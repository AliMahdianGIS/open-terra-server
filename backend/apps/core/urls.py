from django.urls import path

from apps.core.views import jobs, layers, map, tiles, uploads

urlpatterns = [
    path("health/", map.health, name="health"),
    path("map-config/", map.map_config, name="map-config"),
    path("crs/", map.crs_info, name="crs-info"),
    path("jobs/", jobs.job_list, name="job-list"),
    path("jobs/<uuid:job_id>/", jobs.job_detail, name="job-detail"),
    path("layers/", layers.layer_list, name="layer-list"),
    path("layers/<slug:name>/tiles/<path:path>", tiles.layer_tiles, name="layer-tiles"),
    path("uploads/tus-hook/", uploads.tus_hook, name="tus-hook"),
]
