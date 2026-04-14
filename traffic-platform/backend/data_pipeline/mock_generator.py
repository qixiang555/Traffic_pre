"""Mock data generator — run directly: python data_pipeline/mock_generator.py"""
import os
import sys
import random
import math
from datetime import datetime, timedelta, timezone

# Allow running from backend/ directory
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')

import django
django.setup()

from apps.traffic.models import Road, TrafficFlow

ROADS = [
    {'name': '长安街', 'region': '东城区', 'start_point': '建国门', 'end_point': '复兴门', 'length_km': 7.5, 'lanes': 6, 'speed_limit': 70, 'road_type': 'arterial', 'lat': 39.9042, 'lng': 116.4074},
    {'name': '二环路', 'region': '西城区', 'start_point': '西直门', 'end_point': '阜成门', 'length_km': 5.2, 'lanes': 4, 'speed_limit': 80, 'road_type': 'ring', 'lat': 39.9289, 'lng': 116.3628},
    {'name': '三环路', 'region': '朝阳区', 'start_point': '国贸', 'end_point': '三元桥', 'length_km': 8.1, 'lanes': 6, 'speed_limit': 80, 'road_type': 'ring', 'lat': 39.9219, 'lng': 116.4551},
    {'name': '四环路', 'region': '海淀区', 'start_point': '中关村', 'end_point': '上地', 'length_km': 6.3, 'lanes': 6, 'speed_limit': 100, 'road_type': 'ring', 'lat': 40.0082, 'lng': 116.3252},
    {'name': '五环路', 'region': '顺义区', 'start_point': '顺义', 'end_point': '通州', 'length_km': 12.4, 'lanes': 6, 'speed_limit': 100, 'road_type': 'ring', 'lat': 40.1282, 'lng': 116.6554},
    {'name': '中关村大街', 'region': '海淀区', 'start_point': '北京大学', 'end_point': '白石桥', 'length_km': 4.8, 'lanes': 4, 'speed_limit': 60, 'road_type': 'urban', 'lat': 39.9842, 'lng': 116.3062},
    {'name': '建国路', 'region': '朝阳区', 'start_point': '建国门', 'end_point': '四惠', 'length_km': 5.6, 'lanes': 4, 'speed_limit': 60, 'road_type': 'urban', 'lat': 39.9042, 'lng': 116.4774},
    {'name': '朝阳路', 'region': '朝阳区', 'start_point': '朝阳门', 'end_point': '朝阳公园', 'length_km': 3.9, 'lanes': 4, 'speed_limit': 60, 'road_type': 'urban', 'lat': 39.9242, 'lng': 116.4474},
    {'name': '西长安街', 'region': '西城区', 'start_point': '西单', 'end_point': '木樨地', 'length_km': 4.2, 'lanes': 6, 'speed_limit': 70, 'road_type': 'arterial', 'lat': 39.9042, 'lng': 116.3574},
    {'name': '北四环', 'region': '海淀区', 'start_point': '知春路', 'end_point': '清河', 'length_km': 7.0, 'lanes': 6, 'speed_limit': 100, 'road_type': 'ring', 'lat': 40.0342, 'lng': 116.3452},
]

WEATHERS = ['晴', '多云', '阴', '小雨', '大雨', '雪', '雾']


def volume_for_hour(hour: int, base: int) -> int:
    """Simulate rush-hour traffic pattern."""
    if 7 <= hour <= 9:
        factor = 1.8
    elif 17 <= hour <= 19:
        factor = 1.9
    elif 0 <= hour <= 5:
        factor = 0.2
    else:
        factor = 1.0
    noise = random.uniform(0.85, 1.15)
    return max(50, int(base * factor * noise))


def congestion(volume: int, capacity: int) -> float:
    ratio = volume / capacity
    return min(1.0, round(ratio * random.uniform(0.9, 1.1), 3))


def create_roads() -> list:
    roads = []
    for r in ROADS:
        obj, _ = Road.objects.get_or_create(name=r['name'], defaults=r)
        roads.append(obj)
    print(f'Roads ready: {len(roads)}')
    return roads


def generate_flow(roads: list, days: int = 30) -> None:
    now = datetime.now().replace(minute=0, second=0, microsecond=0)
    start = now - timedelta(days=days)
    bulk = []
    for road in roads:
        capacity = road.lanes * 800
        base_volume = capacity * random.uniform(0.4, 0.7)
        t = start
        while t <= now:
            vol = volume_for_hour(t.hour, base_volume)
            speed = max(5, road.speed_limit * (1 - congestion(vol, capacity) * 0.7) * random.uniform(0.9, 1.1))
            occ = min(100, vol / capacity * 100 * random.uniform(0.9, 1.1))
            ci = congestion(vol, capacity)
            weather = random.choices(WEATHERS, weights=[50, 20, 10, 8, 4, 4, 4])[0]
            temp = 15 + 10 * math.sin((t.month - 3) * math.pi / 6) + random.uniform(-3, 3)
            bulk.append(TrafficFlow(
                road=road, time=t, volume=vol,
                speed=round(speed, 1), occupancy=round(occ, 1),
                congestion_index=ci, weather=weather, temperature=round(temp, 1),
            ))
            t += timedelta(hours=1)
            if len(bulk) >= 2000:
                TrafficFlow.objects.bulk_create(bulk, ignore_conflicts=True)
                bulk.clear()
    if bulk:
        TrafficFlow.objects.bulk_create(bulk, ignore_conflicts=True)
    print(f'Traffic flow records generated.')


if __name__ == '__main__':
    roads = create_roads()
    generate_flow(roads, days=30)
    print('Done.')
