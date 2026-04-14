from django.db import models


class Road(models.Model):
    name = models.CharField(max_length=100, verbose_name='路段名称')
    region = models.CharField(max_length=50, verbose_name='区域')
    start_point = models.CharField(max_length=100, verbose_name='起点')
    end_point = models.CharField(max_length=100, verbose_name='终点')
    length_km = models.FloatField(verbose_name='长度(km)')
    lanes = models.IntegerField(default=2, verbose_name='车道数')
    speed_limit = models.IntegerField(default=60, verbose_name='限速(km/h)')
    road_type = models.CharField(max_length=20, default='urban', verbose_name='道路类型')
    lat = models.FloatField(default=0.0, verbose_name='纬度')
    lng = models.FloatField(default=0.0, verbose_name='经度')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'road_segments'
        verbose_name = '路段'

    def __str__(self) -> str:
        return f'{self.name}({self.region})'


class TrafficFlow(models.Model):
    road = models.ForeignKey(Road, on_delete=models.CASCADE, related_name='flows')
    time = models.DateTimeField(db_index=True, verbose_name='时间')
    volume = models.IntegerField(verbose_name='流量(辆/小时)')
    speed = models.FloatField(verbose_name='平均速度(km/h)')
    occupancy = models.FloatField(verbose_name='占有率(%)')
    congestion_index = models.FloatField(verbose_name='拥堵指数')
    weather = models.CharField(max_length=20, default='晴', verbose_name='天气')
    temperature = models.FloatField(default=20.0, verbose_name='气温(℃)')

    class Meta:
        db_table = 'traffic_flow'
        verbose_name = '交通流量'
        indexes = [models.Index(fields=['road', 'time'])]

    def __str__(self) -> str:
        return f'{self.road.name} @ {self.time}'
