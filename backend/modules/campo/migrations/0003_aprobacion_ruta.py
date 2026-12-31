import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def aprobar_existentes(apps, _):
    """Las rutas creadas antes de este flujo ya estaban en uso: conservan su lugar en el seguimiento."""
    apps.get_model("campo", "RutaVisita").objects.update(estado="aprobada")


class Migration(migrations.Migration):
    dependencies = [
        ("campo", "0002_visita_monto_colocado"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField("rutavisita", "estado", models.CharField(
            choices=[("pendiente", "Pendiente de aprobación"), ("aprobada", "Aprobada"), ("devuelta", "Devuelta")], default="pendiente", max_length=10)),
        migrations.AddField("rutavisita", "motivo_devolucion", models.CharField(blank=True, default="", max_length=300)),
        migrations.AddField("rutavisita", "revisada_en", models.DateTimeField(blank=True, null=True)),
        migrations.AddField("rutavisita", "revisada_por", models.ForeignKey(
            blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+", to=settings.AUTH_USER_MODEL)),
        migrations.AddField("rutavisita", "version", models.PositiveIntegerField(default=1)),
        migrations.RunPython(aprobar_existentes, migrations.RunPython.noop),
    ]
