from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/users/', include('apps.users.urls')),
    path('api/traffic/', include('apps.traffic.urls')),
    path('api/prediction/', include('apps.prediction.urls')),
    path('api/knowledge/', include('apps.knowledge.urls')),
    path('api/advice/', include('apps.ai_advice.urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
