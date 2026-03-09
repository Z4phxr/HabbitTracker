from django.db import migrations


def forwards_func(apps, schema_editor):
    # Safety net: 0005 already migrated brown → burgundy, but any rows that
    # somehow still carry the old key (e.g. loaded via fixtures after 0005
    # ran) are normalised here so the schema remains consistent.
    UserAppearance = apps.get_model("base", "UserAppearance")
    UserAppearance.objects.filter(background_key="brown").update(
        background_key="burgundy"
    )


def reverse_func(apps, schema_editor):
    # Restore burgundy → brown to mirror the forwards migration.
    UserAppearance = apps.get_model("base", "UserAppearance")
    UserAppearance.objects.filter(background_key="burgundy").update(
        background_key="brown"
    )


class Migration(migrations.Migration):

    dependencies = [
        ("base", "0005_migrate_theme_data"),
    ]

    operations = [
        migrations.RunPython(forwards_func, reverse_func),
    ]
