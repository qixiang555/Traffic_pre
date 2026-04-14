from rest_framework import serializers
from .models import Road, TrafficFlow


class RoadSerializer(serializers.ModelSerializer):
    class Meta:
        model = Road
        fields = '__all__'


class TrafficFlowSerializer(serializers.ModelSerializer):
    road_name = serializers.CharField(source='road.name', read_only=True)

    class Meta:
        model = TrafficFlow
        fields = '__all__'
