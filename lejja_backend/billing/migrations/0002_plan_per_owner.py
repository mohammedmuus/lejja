"""
Plans move from each shop to the owner's account: one plan covers all of an
owner's shops. An owner with several shops keeps the plan that runs longest,
and it counts as paid if any of the shops was paid.
"""
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def to_owner(apps, schema_editor):
    Subscription = apps.get_model("billing", "Subscription")
    PlanPayment = apps.get_model("billing", "PlanPayment")
    best = {}
    for plan in Subscription.objects.select_related("shop").order_by("pk"):
        owner_id = plan.shop.owner_id
        kept = best.get(owner_id)
        if kept is None:
            best[owner_id] = plan
            continue
        paid = (not kept.trial) or (not plan.trial)
        if plan.ends_on > kept.ends_on:
            kept, plan = plan, kept
            best[owner_id] = kept
        kept.trial = not paid
        kept.save(update_fields=["trial"])
        plan.delete()
    for owner_id, plan in best.items():
        plan.owner_id = owner_id
        plan.save(update_fields=["owner"])
    for payment in PlanPayment.objects.filter(shop__isnull=False).select_related("shop"):
        payment.owner_id = payment.shop.owner_id
        payment.save(update_fields=["owner"])


class Migration(migrations.Migration):
    dependencies = [
        ("billing", "0001_initial"),
        ("shops", "0003_quotations"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="subscription",
            name="owner",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name="+", to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name="planpayment",
            name="owner",
            field=models.ForeignKey(blank=True, help_text="The account whose plan this pays for", null=True,
                                    on_delete=django.db.models.deletion.SET_NULL, related_name="plan_payments", to=settings.AUTH_USER_MODEL),
        ),
        migrations.RunPython(to_owner, migrations.RunPython.noop),
        migrations.RemoveField(model_name="subscription", name="shop"),
        migrations.AlterField(
            model_name="subscription",
            name="owner",
            field=models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="subscription", to=settings.AUTH_USER_MODEL),
        ),
        migrations.AlterField(
            model_name="planpayment",
            name="shop",
            field=models.ForeignKey(blank=True, help_text="The shop the payment was made from", null=True,
                                    on_delete=django.db.models.deletion.SET_NULL, related_name="plan_payments", to="shops.shop"),
        ),
    ]
