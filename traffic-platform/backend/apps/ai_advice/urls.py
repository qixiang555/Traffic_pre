from django.urls import path
from .views import AdviceView

urlpatterns = [
    path('', AdviceView.as_view()),
]
