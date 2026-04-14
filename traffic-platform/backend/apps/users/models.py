from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    phone = models.CharField(max_length=20, blank=True, verbose_name='手机号')
    avatar = models.CharField(max_length=255, blank=True, verbose_name='头像URL')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'users'
        verbose_name = '用户'

    def __str__(self) -> str:
        return self.username
