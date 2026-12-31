from django.db import migrations

from modules.cartera.esquemas_iniciales import ESQUEMAS_INICIALES


def crear(apps, schema_editor):
    EsquemaCarga = apps.get_model("cartera", "EsquemaCarga")
    for tipo in ("ahorros", "dpf"):
        if not EsquemaCarga.objects.filter(tipo=tipo).exists():
            EsquemaCarga.objects.create(tipo=tipo, version=1, vigente=True, campos=ESQUEMAS_INICIALES[tipo])


class Migration(migrations.Migration):

    dependencies = [("cartera", "0002_saldos_por_corte")]

    operations = [migrations.RunPython(crear, migrations.RunPython.noop)]
