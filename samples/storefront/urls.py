from django.urls import path, re_path
from . import views
urlpatterns = [path("shop/", views.shop), re_path("^v[0-9]+/shop/$", views.shop)]
