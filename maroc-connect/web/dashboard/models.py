from django.db import models


class ForecastRecord(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    quarter = models.CharField(max_length=6)
    subscriptions = models.BigIntegerField()
    model_version = models.CharField(max_length=80)
    request_id = models.CharField(max_length=32, unique=True)
