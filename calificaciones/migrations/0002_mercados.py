from django.db import migrations


def crear_mercados(apps, schema_editor):
    mercado = apps.get_model("calificaciones", "Mercado")
    for nombre in ("Acciones", "CFI", "Fondos mutuos"):
        mercado.objects.using(schema_editor.connection.alias).get_or_create(
            nombre=nombre
        )


class Migration(migrations.Migration):
    dependencies = [("calificaciones", "0001_initial")]
    operations = [migrations.RunPython(crear_mercados, migrations.RunPython.noop)]
