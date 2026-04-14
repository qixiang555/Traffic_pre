import random
import threading
import time as _time
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.db.models import Q
from .models import Road, TrafficFlow
from .serializers import RoadSerializer, TrafficFlowSerializer

# Background live data writer
_live_writer_started = False

def _start_live_writer():
    global _live_writer_started
    if _live_writer_started:
        return
    _live_writer_started = True

    def _writer():
        while True:
            try:
                import datetime
                now = timezone.now()
                local_now = now.astimezone(datetime.timezone(datetime.timedelta(hours=8)))
                hour = local_now.hour
                # Time-of-day traffic factors (北京主干道参考值)
                if 7 <= hour <= 9 or 17 <= hour <= 19:
                    vol_base, spd_base, ci_base = 5500, 18, 0.85  # 早晚高峰
                elif 11 <= hour <= 13:
                    vol_base, spd_base, ci_base = 4200, 32, 0.65  # 午高峰
                elif 10 <= hour <= 16:
                    vol_base, spd_base, ci_base = 3500, 38, 0.52  # 工作时段
                elif 20 <= hour <= 22:
                    vol_base, spd_base, ci_base = 2800, 45, 0.40  # 晚间
                elif 0 <= hour <= 5:
                    vol_base, spd_base, ci_base = 400, 90, 0.06   # 深夜
                else:
                    vol_base, spd_base, ci_base = 2000, 55, 0.30  # 其他时段

                roads = list(Road.objects.all())
                for road in roads:
                    # Each road has slight variation around the time-of-day baseline
                    road_factor = 0.7 + (road.id % 5) * 0.12
                    new_vol = max(50, int(vol_base * road_factor + random.gauss(0, vol_base * 0.1)))
                    new_spd = round(max(5, min(120, spd_base + random.gauss(0, 4))), 1)
                    new_cong = round(max(0, min(1, ci_base + random.gauss(0, 0.06))), 3)

                    TrafficFlow.objects.create(
                        road=road,
                        time=now,
                        volume=new_vol,
                        speed=new_spd,
                        congestion_index=new_cong,
                    )
            except Exception:
                pass
            _time.sleep(30)

    t = threading.Thread(target=_writer, daemon=True)
    t.start()


def ok(data=None, msg: str = 'success') -> Response:
    return Response({'code': 0, 'data': data, 'msg': msg})


class RoadListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        q = request.query_params.get('q', '')
        roads = Road.objects.all()
        if q:
            roads = roads.filter(Q(name__icontains=q) | Q(region__icontains=q))
        page = int(request.query_params.get('page', 1))
        size = int(request.query_params.get('size', 20))
        total = roads.count()
        roads = roads[(page - 1) * size: page * size]
        return ok({'total': total, 'list': RoadSerializer(roads, many=True).data})

    def post(self, request):
        """创建新路段"""
        data = request.data
        name = data.get('name', '').strip()
        region = data.get('region', '').strip()
        if not name or not region:
            return Response({'code': 1, 'data': None, 'msg': '路段名称和区域不能为空'}, status=400)
        if Road.objects.filter(name=name, region=region).exists():
            return Response({'code': 1, 'data': None, 'msg': '该路段已存在'}, status=400)
        road = Road.objects.create(
            name=name,
            region=region,
            start_point=data.get('start_point', name + '起点'),
            end_point=data.get('end_point', name + '终点'),
            length_km=float(data.get('length_km', 5.0)),
            lanes=int(data.get('lanes', 4)),
            speed_limit=int(data.get('speed_limit', 60)),
            road_type=data.get('road_type', 'urban'),
            lat=float(data.get('lat', 39.9 + random.uniform(-0.1, 0.1))),
            lng=float(data.get('lng', 116.4 + random.uniform(-0.1, 0.1))),
        )
        return ok(RoadSerializer(road).data)


class TrafficFlowView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        road_id = request.query_params.get('road_id')
        start = request.query_params.get('start')
        end = request.query_params.get('end')
        qs = TrafficFlow.objects.select_related('road').order_by('time')
        if road_id:
            qs = qs.filter(road_id=road_id)
        if start:
            qs = qs.filter(time__gte=start)
        if end:
            qs = qs.filter(time__lte=end)
        qs = qs[:500]
        return ok(TrafficFlowSerializer(qs, many=True).data)


class HeatmapView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        _start_live_writer()  # ensure background writer is running
        import random as _random
        import datetime
        now = timezone.now()
        local_now = now.astimezone(datetime.timezone(datetime.timedelta(hours=8)))
        hour = local_now.hour

        # Time-of-day baseline for generating realistic current values (北京主干道参考值)
        if 7 <= hour <= 9 or 17 <= hour <= 19:
            vol_base, spd_base, ci_base = 5500, 18, 0.85  # 早晚高峰
        elif 11 <= hour <= 13:
            vol_base, spd_base, ci_base = 4200, 32, 0.65  # 午高峰
        elif 10 <= hour <= 16:
            vol_base, spd_base, ci_base = 3500, 38, 0.52  # 工作时段
        elif 20 <= hour <= 22:
            vol_base, spd_base, ci_base = 2800, 45, 0.40  # 晚间
        elif 0 <= hour <= 5:
            vol_base, spd_base, ci_base = 400, 90, 0.06   # 深夜
        else:
            vol_base, spd_base, ci_base = 2000, 55, 0.30  # 其他时段

        roads = Road.objects.all()
        result = []
        for road in roads:
            # Try to get a record from the current hour in DB
            hour_start = now.replace(minute=0, second=0, microsecond=0)
            latest = (TrafficFlow.objects
                      .filter(road=road, time__gte=hour_start)
                      .order_by('-time').first())
            if not latest:
                # Fall back to any latest record
                latest = TrafficFlow.objects.filter(road=road).order_by('-time').first()

            if latest:
                # Only use DB record if it's fresh (within 5 minutes)
                age_seconds = (now - latest.time).total_seconds()
                if age_seconds < 300:
                    ci = latest.congestion_index
                    vol = latest.volume
                    spd = latest.speed
                else:
                    # Record is stale — generate time-appropriate values
                    road_factor = 0.7 + (road.id % 5) * 0.12
                    vol = max(50, int(vol_base * road_factor + _random.gauss(0, vol_base * 0.08)))
                    spd = round(max(5, min(120, spd_base + _random.gauss(0, 3))), 1)
                    ci = round(max(0, min(1, ci_base + _random.gauss(0, 0.05))), 3)
            else:
                road_factor = 0.7 + (road.id % 5) * 0.12
                vol = max(50, int(vol_base * road_factor + _random.gauss(0, vol_base * 0.08)))
                spd = round(max(5, min(120, spd_base + _random.gauss(0, 3))), 1)
                ci = round(max(0, min(1, ci_base + _random.gauss(0, 0.05))), 3)

            result.append({
                'road_id': road.id,
                'name': road.name,
                'region': road.region,
                'lat': road.lat,
                'lng': road.lng,
                'congestion_index': ci,
                'volume': vol,
                'speed': spd,
            })
        return ok(result)
