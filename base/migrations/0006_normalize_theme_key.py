from django.db import migrations


def forwards_func(apps, schema_editor):
    UserAppearance = apps.get_model("base", "UserAppearance")
    UserAppearance.objects.filter(background_key="brown").update(
        background_key="burgundy"
    )


def reverse_func(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("base", "0005_migrate_theme_data"),
    ]

    operations = [
        migrations.RunPython(forwards_func, reverse_func),
    ]
