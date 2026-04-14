from django.db import models
from apps.users.models import User


class AdviceRecord(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    weather = models.CharField(max_length=20)
    temperature = models.FloatField()
    purpose = models.CharField(max_length=50)
    transport_mode = models.CharField(max_length=30)
    road_name = models.CharField(max_length=100)
    congestion_index = models.FloatField()
    advice = models.TextField()

    class Meta:
        db_table = 'advice_records'
        verbose_name = '出行建议记录'

    def __str__(self) -> str:
        return f'{self.user.username} @ {self.created_at}'
