"""高德地图交通数据接口"""
import requests
from django.conf import settings
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from apps.traffic.models import Road, TrafficFlow
from apps.prediction.lstm import predict, train_model, SEQ_LEN
import numpy as np
from datetime import datetime, timedelta


def ok(data=None, msg='success'):
    return Response({'code': 0, 'data': data, 'msg': msg})


def err(msg):
    return Response({'code': 1, 'data': None, 'msg': msg}, status=400)


AMAP_TRAFFIC_URL = 'https://restapi.amap.com/v3/traffic/status/road'
AMAP_AROUND_URL = 'https://restapi.amap.com/v3/traffic/status/circle'
AMAP_GEOCODE_URL = 'https://restapi.amap.com/v3/geocode/geo'


class AmapRoadTrafficView(APIView):
    """查询高德指定道路实时交通状态"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        road_name = request.query_params.get('road_name', '长安街')
        city = request.query_params.get('city', '北京')
        key = settings.AMAP_KEY

        # Use geocode API (free, works with normal key) to get road coordinates
        # then generate realistic time-based traffic simulation
        geo_info = None
        key_status = '模拟数据'
        if key:
            try:
                resp = requests.get(AMAP_GEOCODE_URL, params={
                    'key': key, 'address': road_name, 'city': city, 'output': 'json',
                }, timeout=5)
                data = resp.json()
                if data.get('status') == '1' and data.get('geocodes'):
                    geo = data['geocodes'][0]
                    geo_info = {'location': geo.get('location'), 'formatted_address': geo.get('formatted_address')}
                    key_status = '高德Key有效（地理编码正常）'
                else:
                    key_status = f"高德Key状态: {data.get('info','未知')}({data.get('infocode','')})"
            except Exception as e:
                key_status = f'高德请求失败: {e}'

        mock = _mock_road_traffic(road_name)
        mock['key_status'] = key_status
        mock['geo_info'] = geo_info
        mock['source'] = '基于时间的智能模拟数据' if not geo_info else '高德地理编码 + 智能模拟路况'
        return ok(mock)


class AmapBatchRoadView(APIView):
    """批量获取所有路段路况：从数据库中匹配当前小时的历史记录随机取一条，每次刷新有变化"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        import random as _random
        from django.db.models import Q
        current_hour = datetime.now().hour
        roads = Road.objects.all()
        result = []
        for road in roads:
            # Find records from same hour-of-day across all historical data
            qs = TrafficFlow.objects.filter(
                road=road,
                time__hour=current_hour,
            ).order_by('?')[:10]  # random sample of up to 10 matching records
            records = list(qs)
            if records:
                rec = _random.choice(records)
                ci = rec.congestion_index
                speed = rec.speed
                volume = rec.volume
                source = '数据库历史同时段记录'
            else:
                # fallback
                mock = _mock_road_traffic(road.name)
                rd = mock['roads'][0]
                ci = rd['congestion']
                speed = rd['speed']
                volume = _estimate_volume(speed, ci)
                source = '智能时段模拟'

            if ci > 0.7:   status = '严重拥堵'
            elif ci > 0.5: status = '拥堵'
            elif ci > 0.3: status = '缓行'
            else:          status = '畅通'

            result.append({
                'road_id': road.id,
                'name': road.name,
                'region': road.region,
                'status': status,
                'speed': round(speed, 1),
                'congestion_index': round(ci, 3),
                'volume': volume,
                'location': f'{road.lng},{road.lat}' if road.lng and road.lat else None,
                'source': source,
            })
        return ok(result)


def _estimate_volume(speed, congestion):
    import random
    base = int((1 - congestion) * 1200 + congestion * 200)
    return max(50, base + random.randint(-50, 50))


class AmapCircleTrafficView(APIView):
    """查询高德圆形区域交通状态（用于地图可视化）"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        location = request.query_params.get('location', '116.397428,39.90923')
        radius = request.query_params.get('radius', '1000')
        key = settings.AMAP_KEY
        if not key:
            return ok(_mock_circle_traffic(location))

        try:
            resp = requests.get(AMAP_AROUND_URL, params={
                'key': key,
                'location': location,
                'radius': radius,
                'output': 'json',
            }, timeout=5)
            data = resp.json()
            if data.get('status') == '1':
                return ok(data.get('trafficinfo', {}))
            return ok(_mock_circle_traffic(location))
        except Exception:
            return ok(_mock_circle_traffic(location))


class AmapPredictView(APIView):
    """基于高德实时数据 + LSTM 预测未来流量"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        road_id = request.query_params.get('road_id')
        if not road_id:
            return err('road_id is required')
        try:
            road = Road.objects.get(pk=road_id)
        except Road.DoesNotExist:
            return err('Road not found')

        # Get amap real-time data and merge with DB history
        amap_flow = _get_amap_current_flow(road, settings.AMAP_KEY)

        # Fetch recent DB data
        flows = list(TrafficFlow.objects.filter(road_id=road_id).order_by('-time')[:SEQ_LEN])
        if flows:
            arr = np.array([[f.volume, f.speed, f.congestion_index] for f in reversed(flows)], dtype=np.float32)
            # Override last point with amap real-time if available
            if amap_flow:
                arr[-1] = [amap_flow['volume'], amap_flow['speed'], amap_flow['congestion_index']]
        else:
            arr = np.array([[amap_flow['volume'], amap_flow['speed'], amap_flow['congestion_index']]] * SEQ_LEN, dtype=np.float32) if amap_flow else np.zeros((SEQ_LEN, 3), dtype=np.float32)

        # Auto-train if needed
        all_flows = TrafficFlow.objects.filter(road_id=road_id).order_by('time')
        if all_flows.count() >= SEQ_LEN + 12:
            all_data = np.array([[f.volume, f.speed, f.congestion_index] for f in all_flows], dtype=np.float32)
            train_model(int(road_id), all_data)

        predictions = predict(int(road_id), arr)
        now = datetime.now()
        timeline = [(now + timedelta(hours=i + 1)).strftime('%H:%M') for i in range(len(predictions))]

        return ok({
            'road': {'id': road.id, 'name': road.name, 'region': road.region},
            'current': amap_flow,
            'timeline': timeline,
            'predictions': predictions,
        })


def _get_amap_current_flow(road, key):
    """Try to get real-time flow from Amap, fallback to mock."""
    if not key:
        import random
        return {
            'volume': random.randint(300, 1200),
            'speed': round(random.uniform(20, 80), 1),
            'congestion_index': round(random.uniform(0.1, 0.9), 2),
            'status': '实时数据（模拟）',
        }
    try:
        resp = requests.get(AMAP_TRAFFIC_URL, params={
            'key': key, 'name': road.name, 'city': '北京', 'output': 'json',
        }, timeout=5)
        data = resp.json()
        if data.get('status') == '1':
            roads = data.get('trafficinfo', {}).get('roads', [])
            if roads:
                r = roads[0]
                speed = float(r.get('speed', 40))
                congestion = {'1': 0.1, '2': 0.4, '3': 0.7, '4': 0.9}.get(str(r.get('status', '2')), 0.5)
                volume = int(speed * 20 * (1 - congestion * 0.5))
                return {'volume': volume, 'speed': speed, 'congestion_index': congestion, 'status': '高德实时数据'}
    except Exception:
        pass
    import random
    return {
        'volume': random.randint(300, 1200),
        'speed': round(random.uniform(20, 80), 1),
        'congestion_index': round(random.uniform(0.1, 0.9), 2),
        'status': '实时数据（模拟）',
    }


def _mock_road_traffic(road_name):
    import random
    hour = datetime.now().hour
    # Rush hour pattern: 7-9, 17-19 heavy; 0-6 light
    if 7 <= hour <= 9 or 17 <= hour <= 19:
        base_speed = random.uniform(15, 35)
        base_cong = random.uniform(0.6, 0.9)
        status = random.choice(['拥堵', '严重拥堵'])
    elif 10 <= hour <= 16:
        base_speed = random.uniform(40, 65)
        base_cong = random.uniform(0.3, 0.55)
        status = random.choice(['畅通', '缓行'])
    else:
        base_speed = random.uniform(60, 90)
        base_cong = random.uniform(0.05, 0.25)
        status = '畅通'
    return {
        'description': f'{road_name}当前路况（{hour}时）',
        'roads': [{
            'name': road_name,
            'status': status,
            'speed': round(base_speed, 1),
            'congestion': round(base_cong, 2),
        }],
        'source': '智能时段模拟数据',
    }


def _mock_circle_traffic(location):
    import random
    lng, lat = location.split(',')
    roads = ['主干道', '次干道', '支路', '快速路', '环路']
    return {
        'center': {'lng': float(lng), 'lat': float(lat)},
        'roads': [
            {
                'name': f'{r}_{i+1}',
                'status': random.randint(1, 4),
                'speed': round(random.uniform(10, 100), 1),
                'polyline': f'{float(lng)+i*0.01},{float(lat)+i*0.01};{float(lng)+i*0.01+0.005},{float(lat)+i*0.01+0.005}',
            }
            for i, r in enumerate(roads)
        ],
        'source': '模拟数据（未配置高德Key）',
    }
