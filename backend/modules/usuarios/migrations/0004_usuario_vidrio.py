from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("usuarios", "0003_permiso_aprobar_rutas")]

    operations = [
        migrations.AddField(
            model_name="usuario",
            name="vidrio",
            field=models.CharField(
                choices=[("transparente", "Muy transparente"), ("equilibrado", "Equilibrado"), ("blanco", "Más blanco")],
                default="equilibrado", max_length=12,
            ),
        ),
    ]
