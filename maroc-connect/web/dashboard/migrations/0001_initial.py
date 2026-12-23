from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [migrations.CreateModel(name="ForecastRecord", fields=[
        ("id", models.BigAutoField(primary_key=True, serialize=False)),
        ("created_at", models.DateTimeField(auto_now_add=True)),
        ("quarter", models.CharField(max_length=6)),
        ("subscriptions", models.BigIntegerField()),
        ("model_version", models.CharField(max_length=80)),
        ("request_id", models.CharField(max_length=32, unique=True)),
    ])]
