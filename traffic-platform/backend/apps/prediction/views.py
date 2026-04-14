import os
import csv
import io
import threading
from datetime import datetime, timedelta
import numpy as np
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser
from apps.traffic.models import Road, TrafficFlow
from .lstm import predict, train_model, SEQ_LEN, FEATURES


def ok(data=None, msg: str = 'success') -> Response:
    return Response({'code': 0, 'data': data, 'msg': msg})


def err(msg: str) -> Response:
    return Response({'code': 1, 'data': None, 'msg': msg}, status=400)


def _get_recent_hourly(road_id: int) -> tuple[np.ndarray, np.ndarray]:
    """获取最近 SEQ_LEN(24) 小时的数据，每小时取一条（最新的那条）。
    返回 (data, hours)：data shape (N,3)，hours shape (N,) 为每条数据的小时值。
    解决 live writer 每30秒写一条导致数据频率不匹配的问题。
    """
    from django.utils import timezone as tz
    import datetime as dt

    now = tz.now()
    start = now - timedelta(hours=SEQ_LEN)

    # 取最近24小时的所有记录
    flows = list(
        TrafficFlow.objects
        .filter(road_id=road_id, time__gte=start)
        .order_by('time')
        .values_list('time', 'volume', 'speed', 'congestion_index')
    )

    if not flows:
        # 没有最近24小时数据，尝试取最新的任何数据
        flows = list(
            TrafficFlow.objects
            .filter(road_id=road_id)
            .order_by('-time')[:SEQ_LEN * 60]
            .values_list('time', 'volume', 'speed', 'congestion_index')
        )
        flows = list(reversed(flows))

    if not flows:
        return np.empty((0, 3), dtype=np.float32), np.empty((0,), dtype=np.float32)

    # 按小时分桶，每个桶取最后一条（最新的）
    hourly_buckets: dict[int, tuple] = {}
    for t, vol, spd, ci in flows:
        if hasattr(t, 'astimezone'):
            local_t = t.astimezone(dt.timezone(dt.timedelta(hours=8)))
        else:
            local_t = t
        # 用距离now的小时偏移作为key，保证排序正确
        diff_hours = int((now - t).total_seconds() / 3600)
        bucket_key = diff_hours  # 0=当前小时, 1=1小时前, ...
        hourly_buckets[bucket_key] = (vol, spd, ci, local_t.hour)

    # 取最近24个小时桶，按时间正序
    sorted_keys = sorted(hourly_buckets.keys())[:SEQ_LEN]
    sorted_keys = sorted(sorted_keys, reverse=True)  # 最远的在前

    data_rows = []
    hour_vals = []
    for k in sorted_keys:
        vol, spd, ci, h = hourly_buckets[k]
        data_rows.append([vol, spd, ci])
        hour_vals.append(h)

    return (np.array(data_rows, dtype=np.float32),
            np.array(hour_vals, dtype=np.float32))


def _get_training_data(road_id: int) -> tuple[np.ndarray, np.ndarray]:
    """获取某路段全部小时级数据用于训练，同时返回对应的小时数组。
    对每小时取均值聚合，确保训练数据是均匀的小时级。
    """
    import datetime as dt
    flows = list(
        TrafficFlow.objects
        .filter(road_id=road_id)
        .order_by('time')
        .values_list('time', 'volume', 'speed', 'congestion_index')
    )
    if not flows:
        return np.empty((0, 3), dtype=np.float32), np.empty((0,), dtype=np.float32)

    # 按小时聚合：key = (date, hour)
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

    # 按时间排序，每个桶取均值
    sorted_keys = sorted(hourly.keys())
    data_rows = []
    hour_vals = []
    for key in sorted_keys:
        records = hourly[key]
        avg_vol = sum(r[0] for r in records) / len(records)
        avg_spd = sum(r[1] for r in records) / len(records)
        avg_ci = sum(r[2] for r in records) / len(records)
        data_rows.append([avg_vol, avg_spd, avg_ci])
        hour_vals.append(key[1])  # hour of day

    return (np.array(data_rows, dtype=np.float32),
            np.array(hour_vals, dtype=np.float32))


def _build_timeline(steps: int) -> list:
    now = datetime.now()
    return [(now + timedelta(hours=i + 1)).strftime('%H:%M') for i in range(steps)]


def _parse_and_clean_csv(content: str):
    """
    Parse CSV with flexible column detection and data cleaning.
    Supports many common formats from public datasets.
    Returns (np.ndarray, info_str) or (None, error_str).
    """
    reader = csv.reader(io.StringIO(content))
    rows_raw = list(reader)
    if not rows_raw:
        return None, 'CSV文件为空'

    # Detect header row
    header = None
    data_start = 0
    first = [c.strip().lower() for c in rows_raw[0]]
    # Common header keywords
    header_keywords = {'volume', 'flow', 'count', 'speed', 'congestion', 'index',
                       '流量', '速度', '拥堵', 'vel', 'density', 'occupancy'}
    if any(k in ' '.join(first) for k in header_keywords):
        header = first
        data_start = 1

    # Map column indices
    vol_idx, spd_idx, cong_idx = None, None, None
    if header:
        for i, h in enumerate(header):
            if any(k in h for k in ('volume', 'flow', 'count', '流量', 'vol')):
                vol_idx = i
            elif any(k in h for k in ('speed', 'vel', '速度', 'spd')):
                spd_idx = i
            elif any(k in h for k in ('congestion', 'index', '拥堵', 'cong', 'occupancy', 'density')):
                cong_idx = i

    # Fallback: assume first 3 numeric columns are volume, speed, congestion
    rows = []
    skipped = 0
    for row in rows_raw[data_start:]:
        if not row:
            continue
        # Extract all numeric values from the row
        nums = []
        for cell in row:
            cell = cell.strip().replace(',', '')
            try:
                nums.append(float(cell))
            except ValueError:
                pass
        if len(nums) == 0:
            skipped += 1
            continue

        # Use mapped indices or positional fallback
        try:
            if vol_idx is not None and vol_idx < len(row):
                v = float(row[vol_idx].strip().replace(',', ''))
            else:
                v = nums[0]

            if spd_idx is not None and spd_idx < len(row):
                s = float(row[spd_idx].strip().replace(',', ''))
            elif len(nums) >= 2:
                s = nums[1]
            else:
                s = 40.0

            if cong_idx is not None and cong_idx < len(row):
                c = float(row[cong_idx].strip().replace(',', ''))
            elif len(nums) >= 3:
                c = nums[2]
            else:
                c = 0.5
        except (ValueError, IndexError):
            skipped += 1
            continue

        rows.append([v, s, c])

    if not rows:
        return None, f'无法解析任何有效数据行（跳过{skipped}行）'

    data = np.array(rows, dtype=np.float32)

    # Clean: remove rows with NaN/Inf
    mask = np.isfinite(data).all(axis=1)
    data = data[mask]

    # Clip outliers: volume 0-9999, speed 0-200, congestion 0-1
    data[:, 0] = np.clip(data[:, 0], 0, 9999)
    data[:, 1] = np.clip(data[:, 1], 0, 200)
    # If congestion > 1, assume it's a 0-100 scale, normalize
    if data[:, 2].max() > 1.5:
        data[:, 2] = data[:, 2] / 100.0
    data[:, 2] = np.clip(data[:, 2], 0, 1)

    # Fill speed=0 with median (sensor error)
    med_speed = np.median(data[data[:, 1] > 0, 1]) if (data[:, 1] > 0).any() else 40.0
    data[data[:, 1] == 0, 1] = med_speed

    if len(data) < SEQ_LEN + 12:
        return None, f'清洗后数据量不足，至少需要{SEQ_LEN + 12}行，当前{len(data)}行（原始{len(rows)}行，跳过{skipped}行）'

    info = f'成功解析{len(data)}行（跳过{skipped}行无效数据）'
    return data, info


# Track training jobs: {job_id: {'status': 'running'|'done'|'error', 'msg': str}}
_training_jobs: dict = {}


class PredictView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        road_id = request.query_params.get('road_id')
        if not road_id:
            return err('road_id is required')
        try:
            road = Road.objects.get(pk=road_id)
        except Road.DoesNotExist:
            return err('Road not found')

        data, hours = _get_recent_hourly(road_id)
        # Only train if no model exists yet (avoid re-training on every request)
        from apps.prediction.lstm import SAVED_DIR
        model_path = SAVED_DIR / f'lstm_{road_id}.pt'
        if not model_path.exists() and len(data) >= SEQ_LEN + 12:
            all_data, all_hours = _get_training_data(road_id)
            train_model(int(road_id), all_data, all_hours)

        predictions = predict(int(road_id), data, hours)
        timeline = _build_timeline(len(predictions))
        return ok({
            'road': {'id': road.id, 'name': road.name},
            'timeline': timeline,
            'predictions': predictions,
        })


class CompareView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        road_id1 = request.query_params.get('road_id1')
        road_id2 = request.query_params.get('road_id2')
        if not road_id1 or not road_id2:
            return err('road_id1 and road_id2 are required')

        results = []
        for rid in [road_id1, road_id2]:
            try:
                road = Road.objects.get(pk=rid)
            except Road.DoesNotExist:
                return err(f'Road {rid} not found')
            data, hours = _get_recent_hourly(rid)
            predictions = predict(int(rid), data, hours)
            results.append({
                'road': {
                    'id': road.id, 'name': road.name, 'region': road.region,
                    'length_km': road.length_km, 'lanes': road.lanes,
                    'speed_limit': road.speed_limit, 'road_type': road.road_type,
                },
                'predictions': predictions,
            })

        timeline = _build_timeline(len(results[0]['predictions']))
        return ok({'timeline': timeline, 'roads': results})


class TrainView(APIView):
    """Upload CSV dataset and train LSTM model for a road."""
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser]

    def post(self, request):
        road_id = request.data.get('road_id')
        file = request.FILES.get('file')
        if not road_id or not file:
            return err('road_id and file are required')
        try:
            road = Road.objects.get(pk=road_id)
        except Road.DoesNotExist:
            return err('Road not found')

        # Parse and preprocess CSV
        try:
            content = file.read().decode('utf-8-sig')
            data, info = _parse_and_clean_csv(content)
            if data is None:
                return err(info)
        except Exception as e:
            return err(f'CSV解析失败: {e}')

        job_id = f'road_{road_id}_{int(datetime.now().timestamp())}'
        _training_jobs[job_id] = {'status': 'running', 'msg': '训练中...', 'road': road.name}

        def _train():
            try:
                train_model(int(road_id), data, epochs=100)
                _training_jobs[job_id] = {'status': 'done', 'msg': '训练完成', 'road': road.name}
            except Exception as e:
                _training_jobs[job_id] = {'status': 'error', 'msg': str(e), 'road': road.name}

        threading.Thread(target=_train, daemon=True).start()
        return ok({'job_id': job_id, 'msg': f'训练任务已提交（{info}），请稍后查询状态'})


class TrainStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        job_id = request.query_params.get('job_id')
        if job_id:
            job = _training_jobs.get(job_id)
            if not job:
                return err('Job not found')
            return ok(job)
        # Return all jobs
        return ok(list(_training_jobs.items())[-20:])


class ModelStatusView(APIView):
    """Return which roads have trained LSTM models."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from apps.prediction.lstm import SAVED_DIR
        roads = Road.objects.all()
        result = []
        for road in roads:
            model_path = SAVED_DIR / f'lstm_{road.id}.pt'
            result.append({
                'road_id': road.id,
                'road_name': road.name,
                'has_model': model_path.exists(),
                'model_size': model_path.stat().st_size if model_path.exists() else 0,
            })
        return ok(result)


class TrainFromDBView(APIView):
    """Train model using existing DB data for a road."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        road_id = request.data.get('road_id')
        if not road_id:
            return err('road_id is required')
        try:
            road = Road.objects.get(pk=road_id)
        except Road.DoesNotExist:
            return err('Road not found')

        data, hours = _get_training_data(road_id)
        count = len(data)
        if count < SEQ_LEN + 12:
            return err(f'数据量不足，至少需要 {SEQ_LEN + 12} 条，当前 {count} 条')

        job_id = f'road_{road_id}_db_{int(datetime.now().timestamp())}'
        _training_jobs[job_id] = {'status': 'running', 'msg': '训练中...', 'road': road.name}

        def _train():
            try:
                train_model(int(road_id), data, hours, epochs=100)
                _training_jobs[job_id] = {'status': 'done', 'msg': f'训练完成，使用{count}条数据', 'road': road.name}
            except Exception as e:
                _training_jobs[job_id] = {'status': 'error', 'msg': str(e), 'road': road.name}

        threading.Thread(target=_train, daemon=True).start()
        return ok({'job_id': job_id, 'msg': f'已提交训练任务，使用{count}条历史数据'})
