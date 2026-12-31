from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("clasificacion", "0001_initial")]

    operations = [migrations.AddField("versioncriterio", "matriz", models.JSONField(blank=True, null=True))]
