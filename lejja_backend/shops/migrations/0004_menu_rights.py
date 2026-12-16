"""Staff get the menus their role had before menus could be switched off one by one."""
from django.db import migrations

MENU_DEFAULTS = {
    "cashier": ["sell", "invoices", "close"],
    "clerk": ["sell", "stock", "customers", "invoices", "close"],
    "helper": ["sell", "stock"],
}


def add_menus(apps, schema_editor):
    Member = apps.get_model("shops", "Member")
    for member in Member.objects.exclude(role="owner"):
        rights = list(member.rights or [])
        for menu in MENU_DEFAULTS.get(member.role, ["sell"]):
            if menu not in rights:
                rights.append(menu)
        if "credit" in rights and "customers" not in rights:
            rights.append("customers")
        if "adjust" in rights and "stock" not in rights:
            rights.append("stock")
        member.rights = rights
        member.save(update_fields=["rights"])


class Migration(migrations.Migration):
    dependencies = [("shops", "0003_quotations")]

    operations = [migrations.RunPython(add_menus, migrations.RunPython.noop)]
