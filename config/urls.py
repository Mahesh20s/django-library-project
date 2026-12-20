from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api-auth/', include('rest_framework.urls')),  # login/logout for the browsable API
    path('api/', include('library.api_urls')),           # REST API  -> /api/
    path('', include('library.urls')),                   # normal website pages
]
