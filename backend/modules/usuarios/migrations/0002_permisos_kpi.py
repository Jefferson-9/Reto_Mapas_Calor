from django.db import migrations

NUEVOS = {
    "kpi.ver": ("Consultar los KPI estratégicos", ["admin", "gerencia", "supervisor", "metodologia"]),
    "kpi.gestionar": ("Registrar valores y metas de los KPI", ["admin", "gerencia"]),
}


def agregar(apps, _):
    """Instalaciones que ya tienen su catálogo: se agregan solo los permisos nuevos. En una base vacía los crea el seed."""
    Permiso, Rol = apps.get_model("usuarios", "Permiso"), apps.get_model("usuarios", "Rol")
    if not Permiso.objects.exists():
        return
    for codigo, (descripcion, roles) in NUEVOS.items():
        p, _creado = Permiso.objects.get_or_create(codigo=codigo, defaults={"descripcion": descripcion, "grupo": "Consulta y análisis"})
        for rol in Rol.objects.filter(codigo__in=roles):
            rol.permisos.add(p)


class Migration(migrations.Migration):
    dependencies = [("usuarios", "0001_initial")]

    operations = [migrations.RunPython(agregar, migrations.RunPython.noop)]
