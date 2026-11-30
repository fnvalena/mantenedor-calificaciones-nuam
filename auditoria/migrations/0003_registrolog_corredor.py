import django.db.models.deletion
from django.db import migrations, models
from django.db.migrations.recorder import MigrationRecorder


def restaurar_triggers_sqlite(apps, schema_editor):
    if schema_editor.connection.vendor == "sqlite":
        for accion in ("UPDATE", "DELETE"):
            schema_editor.execute(f"""
                CREATE TRIGGER IF NOT EXISTS log_auditoria_no_{accion.lower()}
                BEFORE {accion} ON log_auditoria
                BEGIN SELECT RAISE(ABORT, 'El log solo admite inserciones'); END;
            """)


def corredor_en_instantaneas(evento):
    fotos = [foto for foto in (evento.antes, evento.despues) if foto is not None]
    if not fotos or any(
        not isinstance(foto, dict)
        or foto.get("id") != evento.registro_id
        or type(foto.get("corredor_id")) is not int
        for foto in fotos
    ):
        return None

    propietario = fotos[0]["corredor_id"]
    if all(foto["corredor_id"] == propietario for foto in fotos):
        return propietario
    return None


def recuperar_corredores(apps, schema_editor):
    conexion = schema_editor.connection
    corte = (
        MigrationRecorder(conexion)
        .migration_qs.filter(app="calificaciones", name="0003_corredor_entidad")
        .values_list("applied", flat=True)
        .first()
    )
    # Antes de este cambio, el corredor_id de las instantáneas era un Usuario.
    if corte is None:
        return

    registro_log = apps.get_model("auditoria", "RegistroLog")
    corredor = apps.get_model("cuentas", "Corredor")
    corredores = set(
        corredor.objects.using(conexion.alias).values_list("pk", flat=True)
    )
    eventos = registro_log.objects.using(conexion.alias)
    candidatos = eventos.filter(fecha_hora__gt=corte, corredor_id__isnull=True)
    if not corredores or not candidatos.exists():
        return

    # La migración es atómica y el cambio de esquema ya bloqueó esta tabla.
    if conexion.vendor == "postgresql":
        schema_editor.execute(
            "ALTER TABLE log_auditoria DISABLE TRIGGER log_auditoria_inmutable"
        )
    elif conexion.vendor == "sqlite":
        schema_editor.execute("DROP TRIGGER IF EXISTS log_auditoria_no_update")

    pendientes = []
    for evento in candidatos.only("registro_id", "antes", "despues").iterator(
        chunk_size=500
    ):
        propietario = corredor_en_instantaneas(evento)
        if propietario in corredores:
            evento.corredor_id = propietario
            pendientes.append(evento)
        if len(pendientes) == 500:
            eventos.bulk_update(pendientes, ["corredor"])
            pendientes.clear()
    if pendientes:
        eventos.bulk_update(pendientes, ["corredor"])

    if conexion.vendor == "postgresql":
        schema_editor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        schema_editor.execute(
            "ALTER TABLE log_auditoria ENABLE TRIGGER log_auditoria_inmutable"
        )
    elif conexion.vendor == "sqlite":
        restaurar_triggers_sqlite(apps, schema_editor)


class Migration(migrations.Migration):
    dependencies = [
        ("auditoria", "0002_logs_inmutables"),
        ("calificaciones", "0003_corredor_entidad"),
    ]

    operations = [
        migrations.RunPython(migrations.RunPython.noop, restaurar_triggers_sqlite),
        migrations.AddField(
            model_name="registrolog",
            name="corredor",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                to="cuentas.corredor",
            ),
        ),
        migrations.RunPython(recuperar_corredores, migrations.RunPython.noop),
    ]
