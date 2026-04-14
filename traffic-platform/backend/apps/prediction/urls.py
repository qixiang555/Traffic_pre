from django.urls import path
from .views import PredictView, CompareView, TrainView, TrainStatusView, TrainFromDBView, ModelStatusView

urlpatterns = [
    path('', PredictView.as_view()),
    path('compare/', CompareView.as_view()),
    path('train/', TrainView.as_view()),
    path('train/status/', TrainStatusView.as_view()),
    path('train/db/', TrainFromDBView.as_view()),
    path('models/', ModelStatusView.as_view()),
]
