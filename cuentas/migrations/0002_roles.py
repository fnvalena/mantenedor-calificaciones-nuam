from django.db import migrations


def crear_roles(apps, schema_editor):
    grupo = apps.get_model("auth", "Group")
    for nombre in ("corredor", "administrador"):
        grupo.objects.using(schema_editor.connection.alias).get_or_create(name=nombre)


class Migration(migrations.Migration):
    dependencies = [("cuentas", "0001_initial")]
    operations = [migrations.RunPython(crear_roles, migrations.RunPython.noop)]
