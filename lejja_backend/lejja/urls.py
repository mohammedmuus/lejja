from django.conf import settings
from django.urls import include, path

from siteconfig import cron

urlpatterns = [
    path("", include("website.urls")),
    path("app/", include("shopapp.urls")),
    path(f"{settings.MANAGEMENT_PATH}/", include("dashboard.urls")),
    path("api/v1/", include("api.urls")),
    path("cron/<slug:job>/", cron.run, name="cron"),
]

handler400 = "website.views.error_400"
handler403 = "website.views.error_403"
handler404 = "website.views.error_404"
handler500 = "website.views.error_500"
