from django.db import migrations

# «Indicadores Negocios.xlsx»: las únicas metas que el cliente entregó con valor
METAS = {"3.8": {(2027, 4): 35, (2028, 0): 40, (2029, 0): 45}, "3.9": {(2027, 4): "9.5", (2028, 0): "9.5", (2029, 0): "9.5"}}


def cargar(apps, _):
    MetaKPI = apps.get_model("analitica", "MetaKPI")
    for codigo, metas in METAS.items():
        for (anio, trimestre), valor in metas.items():
            MetaKPI.objects.get_or_create(codigo=codigo, anio=anio, trimestre=trimestre, defaults={"valor": valor})


class Migration(migrations.Migration):
    dependencies = [("analitica", "0002_kpi")]

    operations = [migrations.RunPython(cargar, migrations.RunPython.noop)]
