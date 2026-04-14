from django.urls import path
from .views import AmapRoadTrafficView, AmapCircleTrafficView, AmapPredictView, AmapBatchRoadView

urlpatterns = [
    path('road/', AmapRoadTrafficView.as_view()),
    path('batch/', AmapBatchRoadView.as_view()),
    path('circle/', AmapCircleTrafficView.as_view()),
    path('predict/', AmapPredictView.as_view()),
]
