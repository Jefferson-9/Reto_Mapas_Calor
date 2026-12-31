from django.db import migrations, models

CAMPO = {"campo": "negocios_estimados", "etiqueta": "Negocios estimados", "tipo_dato": "entero", "requerido": False, "nucleo": False, "sensible": False,
         "alias": ["negocios", "locales", "establecimientos"]}


def esquema_limites(apps, schema_editor):
    """Agrega la columna opcional a los esquemas de límites ya creados (los nuevos la traen de ESQUEMAS_INICIALES)."""
    for e in apps.get_model("cartera", "EsquemaCarga").objects.filter(tipo="limites"):
        if not any(c["campo"] == CAMPO["campo"] for c in e.campos):
            e.campos = [*e.campos, CAMPO]
            e.save(update_fields=["campos"])


class Migration(migrations.Migration):

    dependencies = [("cartera", "0003_esquemas_saldos"), ("territorio", "0003_negocios_estimados")]

    operations = [
        migrations.AddField(model_name="indicadorzonaperiodo", name="monto_par30", field=models.DecimalField(decimal_places=2, default=0, max_digits=16)),
        migrations.AddField(model_name="indicadorzonaperiodo", name="par30_pct", field=models.DecimalField(blank=True, decimal_places=2, max_digits=7, null=True)),
        # Los indicadores ya guardados se completan aquí; los siguientes los calcula ServicioIndicadores
        migrations.RunSQL("""
            UPDATE indicador_zona_periodo i SET monto_par30 = coalesce((
                SELECT sum(c.monto) FROM credito c
                WHERE c.zona_id = i.zona_id AND c.estado IN ('vigente', 'vencido')
                  AND c.fecha_desembolso <= (date_trunc('month', to_date(i.periodo || '-01', 'YYYY-MM-DD')) + interval '1 month - 1 day')::date
                  AND EXISTS (SELECT 1 FROM pago p WHERE p.credito_id = c.id AND p.periodo = i.periodo AND p.dias_atraso > 30)), 0);
            UPDATE indicador_zona_periodo SET par30_pct = round(monto_par30 / monto_cartera * 100, 2) WHERE monto_cartera > 0;
        """, migrations.RunSQL.noop),
        migrations.RunPython(esquema_limites, migrations.RunPython.noop),
    ]
