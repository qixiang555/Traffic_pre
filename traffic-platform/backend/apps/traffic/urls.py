from django.urls import path
from .views import RoadListView, TrafficFlowView, HeatmapView

urlpatterns = [
    path('roads/', RoadListView.as_view()),
    path('flow/', TrafficFlowView.as_view()),
    path('heatmap/', HeatmapView.as_view()),
]
