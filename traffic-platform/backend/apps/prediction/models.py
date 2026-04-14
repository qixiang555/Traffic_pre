from django.db import models
from apps.traffic.models import Road


class PredictionRecord(models.Model):
    road = models.ForeignKey(Road, on_delete=models.CASCADE)
    predicted_at = models.DateTimeField(auto_now_add=True)
    target_time = models.DateTimeField()
    predicted_volume = models.FloatField()
    predicted_speed = models.FloatField()
    predicted_congestion = models.FloatField()

    class Meta:
        db_table = 'prediction_records'
        verbose_name = '预测记录'

    def __str__(self) -> str:
        return f'{self.road.name} -> {self.target_time}'
