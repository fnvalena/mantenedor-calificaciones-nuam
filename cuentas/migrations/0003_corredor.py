import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("cuentas", "0002_roles"),
    ]

    operations = [
        migrations.CreateModel(
            name="Corredor",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("rut", models.CharField(max_length=12, unique=True)),
                ("razon_social", models.CharField(max_length=150)),
                ("activo", models.BooleanField(default=True)),
            ],
            options={
                "db_table": "corredor",
                "ordering": ["razon_social"],
            },
        ),
        migrations.AddField(
            model_name="usuario",
            name="corredor",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="operadores",
                to="cuentas.corredor",
            ),
        ),
    ]
