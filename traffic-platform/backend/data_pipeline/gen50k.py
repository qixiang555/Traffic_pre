"""Generate ~50000 time-aware traffic flow records."""
import os, sys, random, math
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')
import django; django.setup()

from django.utils import timezone
from apps.traffic.models import Road, TrafficFlow

WEATHERS = ['晴', '多云', '阴', '小雨', '大雨', '雪', '雾']

def volume_for_hour(hour, base):
    if 7 <= hour <= 9:      factor = 1.8
    elif 17 <= hour <= 19:  factor = 1.9
    elif 11 <= hour <= 13:  factor = 1.3
    elif 0 <= hour <= 5:    factor = 0.15
    elif 22 <= hour <= 23:  factor = 0.4
    else:                   factor = 1.0
    return max(30, int(base * factor * random.uniform(0.88, 1.12)))

roads = list(Road.objects.all())
print(f'Roads: {len(roads)}')

# 52 days * 96 intervals/day * 10 roads ≈ 49920 records
days = 52
interval_minutes = 15
now = datetime.now().replace(second=0, microsecond=0)
start = now - timedelta(days=days)

print('Clearing old flow data...')
TrafficFlow.objects.all().delete()
print('Generating new data...')

bulk = []
total = 0
for road in roads:
    capacity = road.lanes * 800
    base_volume = capacity * random.uniform(0.45, 0.72)
    t = start
    while t <= now:
        vol = volume_for_hour(t.hour, base_volume)
        if t.weekday() >= 5:  # weekends lighter
            vol = int(vol * random.uniform(0.6, 0.8))
        ci = min(1.0, round(vol / capacity * random.uniform(0.88, 1.12), 3))
        speed = max(5, round(road.speed_limit * (1 - ci * 0.72) * random.uniform(0.9, 1.1), 1))
        occ = min(100, round(vol / capacity * 100 * random.uniform(0.9, 1.1), 1))
        weather = random.choices(WEATHERS, weights=[50, 20, 10, 8, 4, 4, 4])[0]
        temp = round(15 + 10 * math.sin((t.month - 3) * math.pi / 6) + random.uniform(-3, 3), 1)
        t_aware = timezone.make_aware(t)
        bulk.append(TrafficFlow(
            road=road, time=t_aware, volume=vol,
            speed=speed, occupancy=occ,
            congestion_index=ci, weather=weather, temperature=temp,
        ))
        t += timedelta(minutes=interval_minutes)
        if len(bulk) >= 5000:
            TrafficFlow.objects.bulk_create(bulk, ignore_conflicts=True)
            total += len(bulk)
            bulk.clear()
            print(f'  inserted {total} records...')

if bulk:
    TrafficFlow.objects.bulk_create(bulk, ignore_conflicts=True)
    total += len(bulk)

print(f'Done. Total records: {total}')
