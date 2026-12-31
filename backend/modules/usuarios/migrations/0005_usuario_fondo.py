from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("usuarios", "0004_usuario_vidrio")]

    operations = [
        migrations.AddField(
            model_name="usuario",
            name="fondo",
            field=models.CharField(
                choices=[("oscuro", "Oscuro"), ("equilibrado", "Equilibrado"), ("claro", "Claro")],
                default="equilibrado", max_length=12,
            ),
        ),
    ]
