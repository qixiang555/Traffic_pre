from django.urls import path
from .views import GraphView, SearchView

urlpatterns = [
    path('graph/', GraphView.as_view()),
    path('search/', SearchView.as_view()),
]
