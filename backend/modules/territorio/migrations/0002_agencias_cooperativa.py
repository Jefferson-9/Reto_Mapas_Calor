from django.db import migrations

# Códigos (CSUCURSAL) presentes en los archivos de ahorros y DPF del corte 2026-10. La cooperativa aún debe entregar los nombres.
CODIGOS = [1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18, 19, 20, 21, 25, 26, 27]


def crear(apps, schema_editor):
    Agencia = apps.get_model("territorio", "Agencia")
    for c in CODIGOS:
        Agencia.objects.get_or_create(codigo=str(c), defaults={"nombre": f"Agencia {c} (nombre por confirmar)"})


class Migration(migrations.Migration):

    dependencies = [("territorio", "0001_initial")]

    # Al revertir se conservan: pueden tener usuarios o saldos asociados
    operations = [migrations.RunPython(crear, migrations.RunPython.noop)]
