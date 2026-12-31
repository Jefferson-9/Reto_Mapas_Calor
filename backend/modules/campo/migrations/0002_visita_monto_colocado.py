from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("campo", "0001_initial")]

    operations = [
        migrations.AddField(model_name="visita", name="monto_colocado", field=models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True)),
        migrations.AddConstraint(model_name="visita", constraint=models.CheckConstraint(
            condition=models.Q(("monto_colocado__isnull", True), ("monto_colocado__gt", 0), _connector="OR"), name="visita_monto_positivo")),
    ]
