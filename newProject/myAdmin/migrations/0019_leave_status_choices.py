from django.db import migrations, models


def convert_leave_statuses(apps, schema_editor):
    Leave = apps.get_model("myAdmin", "Leave")
    database = schema_editor.connection.alias
    for leave in Leave.objects.using(database).all():
        if leave.status in (True, 1, "True", "1"):
            new_status = "Approved"
        else:
            new_status = "Denied"
        Leave.objects.using(database).filter(pk=leave.pk).update(status=new_status)


def restore_boolean_statuses(apps, schema_editor):
    Leave = apps.get_model("myAdmin", "Leave")
    database = schema_editor.connection.alias
    for leave in Leave.objects.using(database).all():
        Leave.objects.using(database).filter(pk=leave.pk).update(
            status=leave.status == "Approved"
        )


class Migration(migrations.Migration):
    dependencies = [
        ("myAdmin", "0018_alter_salary_employee"),
    ]

    operations = [
        migrations.AlterField(
            model_name="leave",
            name="status",
            field=models.CharField(
                choices=[("Pending", "Pending"), ("Approved", "Approved"), ("Denied", "Denied")],
                default="Pending",
                max_length=10,
            ),
        ),
        migrations.RunPython(convert_leave_statuses, restore_boolean_statuses),
    ]
