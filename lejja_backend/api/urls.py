from django.urls import path

from . import views_auth as auth
from . import views_shop as shop

app_name = "api"

urlpatterns = [
    path("config/", auth.config, name="config"),
    path("auth/code/", auth.code_start, name="code_start"),
    path("auth/verify/", auth.code_verify, name="code_verify"),
    path("auth/refresh/", auth.refresh, name="refresh"),
    path("auth/signout/", auth.signout, name="signout"),
    path("auth/signout-everywhere/", auth.signout_everywhere, name="signout_everywhere"),
    path("me/", auth.me, name="me"),
    path("shops/", auth.shop_open, name="shop_open"),
    path("voice-words/", auth.voice_words, name="voice_words"),
    path("account/delete/", auth.account_delete, name="account_delete"),
    path("starter/", shop.starter, name="starter"),
    path("sync/pull/", shop.pull, name="pull"),
    path("sync/push/", shop.push, name="push"),
    path("expenses/<uuid:pk>/receipt/", shop.expense_receipt, name="expense_receipt"),
    path("stock/moves/<uuid:pk>/void/", shop.move_void, name="move_void"),
    path("stock/<uuid:pk>/", shop.stock_card, name="stock_card"),
    path("customers/<uuid:pk>/statement/", shop.statement, name="statement"),
    path("customers/<uuid:pk>/remind/", shop.remind, name="remind"),
    path("close/", shop.close_figures, name="close_figures"),
    path("reports/summary/", shop.report_summary, name="report_summary"),
    path("reports/ticket/", shop.download_ticket, name="download_ticket"),
    path("reports/estimates/", shop.report_estimates, name="report_estimates"),
    path("download/<uuid:pk>/", shop.download, name="download"),
    path("shop/settings/", shop.shop_settings, name="shop_settings"),
    path("shop/staff/", shop.staff_save, name="staff_save"),
    path("plan/", shop.plan, name="plan"),
    path("plan/pay/", shop.plan_pay, name="plan_pay"),
    path("plan/payments/<uuid:pk>/", shop.plan_payment, name="plan_payment"),
    path("support/", shop.support_list, name="support_list"),
    path("support/new/", shop.support_new, name="support_new"),
    path("support/<int:pk>/reply/", shop.support_reply, name="support_reply"),
]
