from django.urls import path

from . import views
from . import views_auth as auth
from . import views_voice as voice

app_name = "dashboard"

urlpatterns = [
    path("login/", auth.login_view, name="login"),
    path("code/", auth.code_view, name="code"),
    path("logout/", auth.logout_view, name="logout"),
    path("password/<str:uidb64>/<str:token>/", auth.set_password_view, name="set_password"),
    path("", views.overview, name="overview"),
    path("more/", views.more, name="more"),
    path("shops/", views.shops, name="shops"),
    path("shops/<uuid:pk>/", views.shop, name="shop"),
    path("subscriptions/", views.subscriptions, name="subscriptions"),
    path("payments/", views.payments, name="payments"),
    path("payments/export/", views.payments_export, name="payments_export"),
    path("messages/", views.messages_view, name="messages"),
    path("testimonials/", views.testimonials, name="testimonials"),
    path("support/", views.support, name="support"),
    path("support/<int:pk>/", views.ticket, name="ticket"),
    path("people/", views.people, name="people"),
    path("audit/", views.audit, name="audit"),
    path("audit/export/", views.audit_export, name="audit_export"),
    path("audit/unblock/<int:pk>/", views.unblock, name="unblock"),
    path("backups/", views.backups_view, name="backups"),
    path("backups/<uuid:pk>/file/", views.backup_file, name="backup_file"),
    path("settings/", views.settings_view, name="settings"),
    path("voice/", voice.voice, name="voice"),
    path("voice/products/new/", voice.voice_product, name="voice_product_new"),
    path("voice/products/<int:pk>/", voice.voice_product, name="voice_product"),
    path("voice/words/new/", voice.voice_word, name="voice_word_new"),
    path("voice/words/<int:pk>/", voice.voice_word, name="voice_word"),
    path("voice/<str:kind>/<int:pk>/remove/", voice.voice_delete, name="voice_delete"),
]
