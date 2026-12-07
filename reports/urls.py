from django.urls import path
from . import views

app_name = "reports"

urlpatterns = [
    path("sales/", views.sales_report, name="sales_report"),
    path("purchases/", views.purchase_report, name="purchase_report"),
    path("profit/", views.profit_report, name="profit_report"),
]