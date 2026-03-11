from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("admin/", admin.site.urls),

    # Everything in the app handles login/logout/etc
    path("", include(("restaurant.urls", "restaurant"), namespace="restaurant")),
]
