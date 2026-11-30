import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    """Corrige la observación del Informe 2: el corredor pasa de ser el
    Usuario individual a ser su propia entidad (cuentas.Corredor), para que
    todos los operadores de un mismo corredor compartan sus calificaciones.
    """

    dependencies = [
        ("calificaciones", "0002_mercados"),
        ("cuentas", "0003_corredor"),
    ]

    operations = [
        migrations.AlterField(
            model_name="calificacion",
            name="corredor",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                to="cuentas.corredor",
            ),
        ),
    ]
