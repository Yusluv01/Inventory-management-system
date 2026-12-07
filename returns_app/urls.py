from django.urls import path
from . import views

app_name = "returns_app"

urlpatterns = [
    path("", views.returns_page, name="returns_page"),
]
