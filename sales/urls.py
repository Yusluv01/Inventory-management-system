from django.urls import path
from . import views

app_name = "sales"

urlpatterns = [
    path(
        "pos/",
        views.pos_checkout,
        name="pos_checkout"
    ),

    path(
        "pos/success/<int:sale_id>/",
        views.checkout_success,
        name="checkout_success"
    ),

    path(
        "history/",
        views.sales_history,
        name="sales_history"
    ),
]