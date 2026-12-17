from django.urls import path

from . import views

app_name = "website"

urlpatterns = [
    path("", views.home, name="home"),
    path("stories/", views.testimonial, name="testimonial"),
    path("privacy/", views.privacy, name="privacy"),
    path("terms/", views.terms, name="terms"),
    path("account/delete/", views.delete_account, name="delete_account"),
    path("get-the-app/", views.get_the_app, name="get_the_app"),
    path("prefs/", views.prefs, name="prefs"),
    path("robots.txt", views.robots, name="robots"),
    path("sitemap.xml", views.sitemap, name="sitemap"),
    path("pay/azampay/<str:token>/", views.azampay_callback, name="azampay_callback"),
    path("tasks/<str:job>/<str:key>/", views.task, name="task"),
]
