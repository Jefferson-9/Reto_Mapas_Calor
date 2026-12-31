from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("territorio", "0002_agencias_cooperativa")]

    operations = [migrations.AddField(model_name="zona", name="negocios_estimados", field=models.PositiveIntegerField(blank=True, null=True))]
