"""Train LSTM models for all roads using DB data. Run once before using prediction."""
import os, sys, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')
import django; django.setup()

import numpy as np
from apps.traffic.models import Road, TrafficFlow
from apps.prediction.lstm import train_model, SEQ_LEN, PRED_LEN

roads = list(Road.objects.all())
print(f'Training LSTM for {len(roads)} roads...')

for road in roads:
    flows = list(
        TrafficFlow.objects.filter(road=road)
        .order_by('time')
        .values_list('time', 'volume', 'speed', 'congestion_index')
    )
    if len(flows) < SEQ_LEN + PRED_LEN + 10:
        print(f'  [{road.name}] Not enough data ({len(flows)} records), skipping.')
        continue

    # Aggregate to hourly: group by (date, hour), take average per bucket
    hourly: dict[tuple, list] = {}
    for t, vol, spd, ci in flows:
        if hasattr(t, 'astimezone'):
            local_t = t.astimezone(dt.timezone(dt.timedelta(hours=8)))
        else:
            local_t = t
        key = (local_t.date(), local_t.hour)
        if key not in hourly:
            hourly[key] = []
        hourly[key].append((vol, spd, ci))

    sorted_keys = sorted(hourly.keys())
    data_rows = []
    hour_vals = []
    for key in sorted_keys:
        records = hourly[key]
        avg_vol = sum(r[0] for r in records) / len(records)
        avg_spd = sum(r[1] for r in records) / len(records)
        avg_ci = sum(r[2] for r in records) / len(records)
        data_rows.append([avg_vol, avg_spd, avg_ci])
        hour_vals.append(key[1])

    data = np.array(data_rows, dtype=np.float32)
    hours = np.array(hour_vals, dtype=np.float32)

    if len(data) < SEQ_LEN + PRED_LEN + 10:
        print(f'  [{road.name}] Not enough hourly data ({len(data)} hours), skipping.')
        continue

    print(f'  [{road.name}] Training on {len(data)} hourly records...', end=' ', flush=True)
    train_model(road.id, data, hours, epochs=100)
    print('Done.')

print('All models trained.')
