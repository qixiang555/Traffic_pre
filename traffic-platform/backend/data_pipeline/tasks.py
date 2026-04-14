"""Celery periodic tasks for traffic data generation."""
from celery import shared_task
from datetime import datetime
import random
import math


@shared_task
def generate_realtime_flow() -> str:
    """Generate one hour of traffic data for all roads (runs every 5 min)."""
    from apps.traffic.models import Road, TrafficFlow
    from data_pipeline.mock_generator import volume_for_hour, congestion, WEATHERS

    now = datetime.now().replace(minute=0, second=0, microsecond=0)
    roads = Road.objects.all()
    bulk = []
    for road in roads:
        capacity = road.lanes * 800
        base = capacity * 0.55
        vol = volume_for_hour(now.hour, base)
        speed = max(5, road.speed_limit * (1 - congestion(vol, capacity) * 0.7) * random.uniform(0.9, 1.1))
        occ = min(100, vol / capacity * 100)
        ci = congestion(vol, capacity)
        weather = random.choices(WEATHERS, weights=[50, 20, 10, 8, 4, 4, 4])[0]
        temp = 15 + 10 * math.sin((now.month - 3) * math.pi / 6) + random.uniform(-3, 3)
        bulk.append(TrafficFlow(
            road=road, time=now, volume=vol,
            speed=round(speed, 1), occupancy=round(occ, 1),
            congestion_index=ci, weather=weather, temperature=round(temp, 1),
        ))
    TrafficFlow.objects.bulk_create(bulk, ignore_conflicts=True)
    return f'Generated {len(bulk)} records at {now}'
