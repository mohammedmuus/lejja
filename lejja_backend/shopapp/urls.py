from django.urls import path

from . import views
from . import views_auth as auth

app_name = "shopapp"

urlpatterns = [
    path("", views.home, name="home"),
    path("signin/", auth.signin, name="signin"),
    path("signup/", auth.signup, name="signup"),
    path("code/", auth.code, name="code"),
    path("signout/", auth.signout, name="signout"),
    path("switch/", auth.switch, name="switch"),
    path("welcome/", views.welcome, name="welcome"),
    path("ops/", views.ops_view, name="ops"),
    path("sell/", views.sell, name="sell"),
    path("sell/sales/", views.sales_list, name="sales"),
    path("sell/<uuid:pk>/void/", views.sale_void, name="sale_void"),
    path("receipt/<uuid:pk>/", views.receipt, name="receipt"),
    path("expenses/", views.expenses, name="expenses"),
    path("expenses/<uuid:pk>/void/", views.expense_void, name="expense_void"),
    path("expenses/<uuid:pk>/receipt/", views.expense_receipt, name="expense_receipt"),
    path("expenses/saved/<uuid:pk>/remove/", views.saved_remove, name="saved_remove"),
    path("expenses/categories/", views.category_add, name="category_add"),
    path("stock/", views.stock, name="stock"),
    path("stock/in/", views.stock_in, name="stock_in"),
    path("products/new/", views.product_form, name="product_new"),
    path("products/<uuid:pk>/", views.product, name="product"),
    path("products/<uuid:pk>/edit/", views.product_form, name="product_edit"),
    path("customers/", views.customers, name="customers"),
    path("customers/new/", views.customer_form, name="customer_new"),
    path("customers/<uuid:pk>/", views.statement, name="statement"),
    path("customers/<uuid:pk>/edit/", views.customer_form, name="customer_edit"),
    path("close/", views.close, name="close"),
    path("reports/", views.reports, name="reports"),
    path("reports/file/", views.report_file, name="report_file"),
    path("reports/downloads/", views.downloads, name="downloads"),
    path("find/", views.find, name="find"),
    path("estimates/", views.estimates_view, name="estimates"),
    path("estimates/file/", views.estimates_file, name="estimates_file"),
    path("settings/", views.settings_view, name="settings"),
    path("staff/", views.staff, name="staff"),
    path("plan/", views.plan, name="plan"),
    path("help/", views.help_view, name="help"),
]
