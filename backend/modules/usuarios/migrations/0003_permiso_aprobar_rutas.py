from django.db import migrations


def agregar(apps, _):
    """Instalaciones que ya tienen su catálogo: se agrega solo el permiso nuevo. En una base vacía lo crea el seed."""
    Permiso, Rol = apps.get_model("usuarios", "Permiso"), apps.get_model("usuarios", "Rol")
    if not Permiso.objects.exists():
        return
    p, _creado = Permiso.objects.get_or_create(codigo="rutas.aprobar", defaults={"descripcion": "Aprobar o devolver rutas de visita", "grupo": "Trabajo de campo"})
    for rol in Rol.objects.filter(codigo="jefe_agencia"):
        rol.permisos.add(p)


class Migration(migrations.Migration):
    dependencies = [("usuarios", "0002_permisos_kpi")]

    operations = [migrations.RunPython(agregar, migrations.RunPython.noop)]
