from django.db import migrations


def proteger(apps, schema_editor):
    vendor = schema_editor.connection.vendor
    if vendor == "postgresql":
        schema_editor.execute("""
            CREATE FUNCTION nuam_log_inmutable() RETURNS trigger AS $$
            BEGIN
                RAISE EXCEPTION 'El log solo admite inserciones';
            END;
            $$ LANGUAGE plpgsql;
        """)
    for tabla in ("log_auditoria", "log_seguridad"):
        if vendor == "sqlite":
            for accion in ("UPDATE", "DELETE"):
                schema_editor.execute(f"""
                    CREATE TRIGGER {tabla}_no_{accion.lower()}
                    BEFORE {accion} ON {tabla}
                    BEGIN SELECT RAISE(ABORT, 'El log solo admite inserciones'); END;
                """)
        elif vendor == "postgresql":
            schema_editor.execute(f"""
                CREATE TRIGGER {tabla}_inmutable
                BEFORE UPDATE OR DELETE ON {tabla}
                FOR EACH ROW EXECUTE FUNCTION nuam_log_inmutable();
            """)


def desproteger(apps, schema_editor):
    vendor = schema_editor.connection.vendor
    for tabla in ("log_auditoria", "log_seguridad"):
        if vendor == "sqlite":
            for accion in ("update", "delete"):
                schema_editor.execute(f"DROP TRIGGER IF EXISTS {tabla}_no_{accion}")
        elif vendor == "postgresql":
            schema_editor.execute(
                f"DROP TRIGGER IF EXISTS {tabla}_inmutable ON {tabla}"
            )
    if vendor == "postgresql":
        schema_editor.execute("DROP FUNCTION IF EXISTS nuam_log_inmutable()")


class Migration(migrations.Migration):
    dependencies = [("auditoria", "0001_initial")]
    operations = [migrations.RunPython(proteger, desproteger)]
