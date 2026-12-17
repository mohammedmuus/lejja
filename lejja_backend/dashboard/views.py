import io
from datetime import timedelta

from django import forms
from django.contrib import messages
from django.db.models import Count, Q, Sum
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST
from openpyxl import Workbook

from accounts.models import ADMIN_ROLES, User
from audit.models import ACTION_KINDS, AuditLog, BlockedAddress
from audit.utils import log
from billing import services as billing
from billing.models import METHODS as PAY_METHODS, PlanPayment, Subscription
from emails.utils import send_branded
from lejja.i18n import tr
from outbox.models import KINDS as MESSAGE_KINDS, MessageLog
from outbox.send import text as send_text
from shops.models import Member, Shop
from siteconfig import backups
from siteconfig.models import Testimonial, AppControl, Backup, EstimateSettings, ContactMessage, PaymentKeys, PlatformSettings, RestoreRequest, SecuritySettings, SiteSettings, SmsKeys
from support.models import Ticket, TicketMessage

from .access import area, excel, paginate, super_only
from .views_auth import password_link


def _t(request, value):
    return tr(value, request.lang)


def _plans():
    """Every owner's plan, with its status worked out once and their open shops counted."""
    return list(Subscription.objects.select_related("owner").annotate(
        shop_count=Count("owner__owned_shops", filter=~Q(owner__owned_shops__state="closing"))))


@area("dashboard")
def overview(request):
    plans = _plans()
    status = {"trial": 0, "paid": 0, "overdue": 0, "readonly": 0}
    for p in plans:
        status[p.status] += 1
    today = timezone.localdate()
    month_start = today.replace(day=1)
    paid_month = PlanPayment.objects.filter(state="paid", paid_at__date__gte=month_start).aggregate(s=Sum("amount"))["s"] or 0
    week_ago = timezone.now() - timedelta(days=7)
    new_shops = Shop.objects.filter(created_at__gte=timezone.now() - timedelta(days=30)).count()
    behind = Shop.objects.filter(state="active").filter(Q(last_sync_at__lt=week_ago) | Q(last_sync_at__isnull=True)).count()
    days = []
    for i in range(13, -1, -1):
        d = today - timedelta(days=i)
        days.append({"day": d, "n": Shop.objects.filter(created_at__date=d).count()})
    peak = max([d["n"] for d in days] or [0]) or 1
    for d in days:
        d["bar"] = int(d["n"] * 100 / peak)
    sms_keys = SmsKeys.load()
    last_backup = Backup.objects.filter(state="ready").first()
    return render(request, "manage/overview.html", {
        "shops": Shop.objects.exclude(state="closing").count(), "status": status, "mrr": sum(billing.price_of(p) for p in plans if p.status == "paid"), "paid_month": paid_month, "new_shops": new_shops, "behind": behind,
        "open_tickets": Ticket.objects.exclude(state="solved").count(), "failed_sms": MessageLog.objects.filter(state="failed", created_at__gte=week_ago).count(),
        "sms": sms_keys, "sms_low": sms_keys.balance < PlatformSettings.load().sms_balance_alert, "last_backup": last_backup, "days": days,
        "contacts": ContactMessage.objects.filter(handled_at__isnull=True).count(), "recent": AuditLog.objects.select_related("shop")[:8],
        "ending": sorted([p for p in plans if p.status in ("trial", "paid") and 0 <= p.days_left <= 3], key=lambda p: p.days_left)[:6],
    })


@area("shops")
def shops(request):
    plans = {p.owner_id: p for p in Subscription.objects.all()}
    qs = Shop.objects.select_related("owner").annotate(people=Count("members", filter=Q(members__active=True)))
    q = request.GET.get("q", "").strip()[:80]
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(number__icontains=q) | Q(owner__name__icontains=q) | Q(owner__phone__icontains=q) | Q(area__icontains=q))
    show = request.GET.get("show", "")
    rows = list(qs.order_by("-created_at"))
    for s in rows:
        s.plan = plans.get(s.owner_id)
    if show in ("trial", "paid", "overdue", "readonly"):
        rows = [s for s in rows if s.plan and s.plan.status == show]
    elif show == "paused":
        rows = [s for s in rows if s.state == "paused"]
    elif show == "behind":
        week_ago = timezone.now() - timedelta(days=7)
        rows = [s for s in rows if s.state == "active" and (s.last_sync_at is None or s.last_sync_at < week_ago)]
    return render(request, "manage/shops.html", {"page": paginate(request, rows), "q": q, "show": show})


@area("shops")
def shop(request, pk):
    item = get_object_or_404(Shop.objects.select_related("owner"), pk=pk)
    plan = billing.plan_of(item)
    if request.method == "POST":
        action = request.POST.get("action")
        reason = request.POST.get("reason", "").strip()[:200]
        if action in ("pause", "activate") and request.user.is_super_admin and item.state != "closing":
            if len(reason) < 3:
                messages.error(request, _t(request, "Write the reason."))
            else:
                item.state = "paused" if action == "pause" else "active"
                item.save(update_fields=["state"])
                log(request, "changed", f"Shop: {item.name}", f"{'Paused' if action == 'pause' else 'Active again'}", shop=item, reason=reason)
                messages.success(request, _t(request, "Saved."))
        elif action == "extend" and request.user.can_admin("subscriptions"):
            try:
                months = max(1, min(int(request.POST.get("months", "1")), 24))
            except ValueError:
                months = 1
            if len(reason) < 3:
                messages.error(request, _t(request, "Write the reason."))
            else:
                billing.extend(item.owner, months)
                log(request, "changed", f"Plan: {item.name}", f"{months} months added without payment", shop=item, reason=reason)
                messages.success(request, _t(request, "Plan moved on."))
        return redirect("dashboard:shop", pk=item.pk)
    members = Member.objects.filter(shop=item).select_related("user")
    payments = PlanPayment.objects.filter(owner=item.owner)[:10]
    tickets = Ticket.objects.filter(shop=item)[:5]
    sent = MessageLog.objects.filter(shop=item)[:10]
    history = AuditLog.objects.filter(shop=item, platform=True)[:10]
    return render(request, "manage/shop.html", {"shop_obj": item, "plan": plan, "members": members, "payments": payments, "tickets": tickets, "sent": sent,
                                                "history": history, "can_plan": request.user.can_admin("subscriptions")})


@area("subscriptions")
def subscriptions(request):
    plans = _plans()
    show = request.GET.get("show", "")
    if show in ("trial", "paid", "overdue", "readonly"):
        plans = [p for p in plans if p.status == show]
    elif show == "ending":
        plans = [p for p in plans if p.status in ("trial", "paid") and p.days_left <= 7]
    q = request.GET.get("q", "").strip().lower()[:80]
    if q:
        plans = [p for p in plans if q in (p.owner.name or "").lower() or q in (p.owner.phone or "") or q in (p.owner.email or "").lower()
                 or p.owner.owned_shops.filter(Q(name__icontains=q) | Q(number__icontains=q)).exists()]
    plans.sort(key=lambda p: p.ends_on)
    counts = {"trial": 0, "paid": 0, "overdue": 0, "readonly": 0}
    for p in _plans():
        counts[p.status] += 1
    if request.method == "POST":
        sub = get_object_or_404(Subscription, pk=request.POST.get("plan"))
        sub.reminders = request.POST.get("reminders") == "on"
        tier = request.POST.get("tier")
        moved = tier in ("bronze", "silver", "gold") and tier != sub.tier
        if moved:
            sub.tier = tier
        sub.save(update_fields=["reminders", "tier"])
        log(request, "changed", f"Plan: {sub.owner}", f"Reminders {'on' if sub.reminders else 'off'}" + (f", tier {tier}" if moved else ""))
        return redirect(request.get_full_path())
    return render(request, "manage/subscriptions.html", {"page": paginate(request, plans), "show": show, "q": q, "counts": counts,
                                                         "tiers": billing.tiers()})


class ManualPaymentForm(forms.Form):
    shop = forms.CharField(max_length=12, help_text="Shop number, for example LJ-00184")
    months = forms.IntegerField(min_value=1, max_value=24, initial=1)
    amount = forms.IntegerField(min_value=1)
    method = forms.ChoiceField(choices=[m for m in PAY_METHODS if m[0] in ("bank", "cash", "mpesa", "tigo", "airtel", "halopesa")])
    reference = forms.CharField(max_length=60)


@area("payments")
def payments(request):
    qs = PlanPayment.objects.select_related("shop", "owner", "matched_by")
    state = request.GET.get("state", "")
    if state in ("pending", "paid", "failed", "unmatched", "refunded"):
        qs = qs.filter(state=state)
    q = request.GET.get("q", "").strip()[:80]
    if q:
        qs = qs.filter(Q(reference__icontains=q) | Q(shop__name__icontains=q) | Q(shop__number__icontains=q) | Q(phone__icontains=q))
    form = ManualPaymentForm(request.POST or None)
    if request.method == "POST" and request.POST.get("action") == "manual":
        if form.is_valid():
            data = form.cleaned_data
            target = Shop.objects.filter(number__iexact=data["shop"].strip()).first()
            if target is None:
                form.add_error("shop", _t(request, "No shop has this number."))
            elif PlanPayment.objects.filter(reference=data["reference"], state="paid").exists():
                form.add_error("reference", _t(request, "A payment with this reference is already matched."))
            else:
                import secrets as _secrets

                payment = PlanPayment.objects.create(owner=target.owner, shop=target, months=data["months"], amount=data["amount"], method=data["method"],
                                                     reference=data["reference"], external_id=f"LJM{_secrets.token_hex(7).upper()}")
                billing.confirm(payment, by=request.user)
                log(request, "payment", f"Plan payment {payment.reference}", f"TSh {payment.amount:,} recorded by hand, {data['months']} months", shop=target)
                messages.success(request, _t(request, "Payment recorded and the plan moved on."))
                return redirect("dashboard:payments")
    if request.method == "POST" and request.POST.get("action") == "match":
        payment = get_object_or_404(PlanPayment, pk=request.POST.get("payment"), state__in=("unmatched", "pending"))
        target = Shop.objects.filter(number__iexact=request.POST.get("shop", "").strip()).first()
        if target is None:
            messages.error(request, _t(request, "No shop has this number."))
        elif payment.state == "pending" and payment.method in ("mpesa", "tigo", "airtel", "halopesa") and payment.shop_id:
            messages.error(request, _t(request, "Mobile payments are matched when AzamPay confirms them."))
        else:
            billing.match(payment, target, request.user, request)
            messages.success(request, _t(request, "Matched."))
        return redirect("dashboard:payments")
    month_start = timezone.localdate().replace(day=1)
    totals = {
        "month": PlanPayment.objects.filter(state="paid", paid_at__date__gte=month_start).aggregate(s=Sum("amount"))["s"] or 0,
        "unmatched": PlanPayment.objects.filter(state="unmatched").count(),
        "pending": PlanPayment.objects.filter(state="pending").count(),
    }
    return render(request, "manage/payments.html", {"page": paginate(request, qs), "state": state, "q": q, "form": form, "totals": totals,
                                                    "azampay": PaymentKeys.load().azampay_mode})


@area("payments")
def payments_export(request):
    book = Workbook()
    ws = book.active
    ws.title = "Payments"
    ws.append(["Date", "Shop", "Shop number", "Method", "Phone", "Reference", "Months", "Amount", "State"])
    for p in PlanPayment.objects.select_related("shop").iterator():
        ws.append([timezone.localtime(p.created_at).strftime("%Y-%m-%d %H:%M"), p.shop.name if p.shop else "", p.shop.number if p.shop else "",
                   p.get_method_display(), p.phone, p.reference, p.months, p.amount, p.get_state_display()])
    out = io.BytesIO()
    book.save(out)
    log(request, "exported", "Plan payments", "Excel")
    return excel(out.getvalue(), f"Lejja plan payments {timezone.localdate():%Y-%m-%d}.xlsx")


@area("messages")
def messages_view(request):
    qs = MessageLog.objects.select_related("shop")
    kind, state, channel = request.GET.get("kind", ""), request.GET.get("state", ""), request.GET.get("channel", "")
    if kind:
        qs = qs.filter(kind=kind)
    if state:
        qs = qs.filter(state=state)
    if channel:
        qs = qs.filter(channel=channel)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "handled":
            ContactMessage.objects.filter(pk=request.POST.get("contact")).update(handled_at=timezone.now(), handled_by=request.user)
        elif action == "test" and request.user.is_super_admin:
            sent = send_text(request.POST.get("phone", ""), "Lejja: SMS works.", kind="other")
            messages.success(request, _t(request, "Test SMS sent.")) if sent else messages.error(request, _t(request, "The SMS could not be sent. Check the keys in Admin settings."))
        return redirect("dashboard:messages")
    week = timezone.now() - timedelta(days=7)
    counts = MessageLog.objects.filter(created_at__gte=week).values("state").annotate(n=Count("id"))
    return render(request, "manage/messages.html", {"page": paginate(request, qs), "kinds": MESSAGE_KINDS, "kind": kind, "state": state, "channel": channel,
                                                    "sms": SmsKeys.load(), "week": {c["state"]: c["n"] for c in counts},
                                                    "contacts": ContactMessage.objects.filter(handled_at__isnull=True)[:20]})


@area("testimonials")
def testimonials(request):
    """Words sent from the website. None shows on the website until it is made active here."""
    if request.method == "POST":
        item = get_object_or_404(Testimonial, pk=request.POST.get("item"))
        action = request.POST.get("action")
        if action == "show":
            item.active, item.approved_at, item.approved_by = True, timezone.now(), request.user
            item.save(update_fields=["active", "approved_at", "approved_by"])
            log(request, "changed", f"Testimonial: {item.name}", "Shown on the website")
        elif action == "hide":
            item.active = False
            item.save(update_fields=["active"])
            log(request, "changed", f"Testimonial: {item.name}", "Hidden from the website")
        elif action == "delete":
            log(request, "deleted", f"Testimonial: {item.name}", item.message[:80])
            item.delete()
        return redirect(request.get_full_path())
    show = request.GET.get("show", "waiting")
    qs = Testimonial.objects.all()
    if show == "waiting":
        qs = qs.filter(active=False)
    elif show == "shown":
        qs = qs.filter(active=True)
    q = request.GET.get("q", "").strip()[:80]
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(shop__icontains=q) | Q(area__icontains=q) | Q(message__icontains=q))
    return render(request, "manage/testimonials.html", {"page": paginate(request, qs, 12), "show": show, "q": q,
                                                        "waiting": Testimonial.objects.filter(active=False).count()})


@area("support")
def support(request):
    qs = Ticket.objects.select_related("shop", "assigned_to").annotate(n=Count("messages")).order_by("-updated_at")
    state = request.GET.get("state", "open")
    if state in ("open", "waiting", "solved"):
        qs = qs.filter(state=state)
    q = request.GET.get("q", "").strip()[:80]
    if q:
        qs = qs.filter(Q(subject__icontains=q) | Q(shop__name__icontains=q) | Q(shop__number__icontains=q))
    counts = {r["state"]: r["n"] for r in Ticket.objects.values("state").annotate(n=Count("id"))}
    return render(request, "manage/support.html", {"page": paginate(request, qs), "state": state, "q": q, "counts": counts})


@area("support")
def ticket(request, pk):
    item = get_object_or_404(Ticket.objects.select_related("shop", "assigned_to"), pk=pk)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "reply":
            body = request.POST.get("text", "").strip()[:3000]
            if body:
                TicketMessage.objects.create(ticket=item, author=request.user, from_team=True, text=body)
                item.state = "waiting"
                item.first_reply_at = item.first_reply_at or timezone.now()
                item.assigned_to = item.assigned_to or request.user
                item.save()
                messages.success(request, _t(request, "Sent."))
        elif action in ("open", "waiting", "solved"):
            item.state = action
            item.solved_at = timezone.now() if action == "solved" else None
            item.save(update_fields=["state", "solved_at", "updated_at"])
        elif action == "mine":
            item.assigned_to = request.user
            item.save(update_fields=["assigned_to", "updated_at"])
        log(request, "changed", f"Support: {item.subject}", action, shop=item.shop)
        return redirect("dashboard:ticket", pk=item.pk)
    return render(request, "manage/ticket.html", {"ticket": item, "thread": item.messages.select_related("author"),
                                                  "owner": item.shop.owner, "plan": billing.plan_of(item.shop)})


class AdminForm(forms.Form):
    name = forms.CharField(max_length=120)
    email = forms.EmailField()
    admin_role = forms.ChoiceField(choices=ADMIN_ROLES)


@area("people")
def people(request):
    admins = User.objects.filter(is_staff=True).order_by("-is_active", "name")
    form = AdminForm(request.POST or None)
    if request.method == "POST":
        if not request.user.is_super_admin:
            return render(request, "manage/denied.html", status=403)
        action = request.POST.get("action")
        if action == "add" and form.is_valid():
            email = form.cleaned_data["email"].lower()
            if User.objects.filter(email__iexact=email).exists():
                form.add_error("email", _t(request, "This email already has an account."))
            else:
                person = User.objects.create_user(email=email, name=form.cleaned_data["name"], is_staff=True, admin_role=form.cleaned_data["admin_role"])
                send_branded(person.email, "Set your Lejja management password", "staff_invite", {"name": person.name, "link": password_link(person)})
                log(request, "created", f"Admin account: {person}", person.get_admin_role_display())
                messages.success(request, _t(request, "Added. We emailed a link to set the password."))
                return redirect("dashboard:people")
        elif action in ("role", "off", "on", "link"):
            person = get_object_or_404(User, pk=request.POST.get("user"), is_staff=True)
            if person == request.user and action in ("role", "off"):
                messages.error(request, _t(request, "You cannot change your own access."))
            elif action == "role" and request.POST.get("admin_role") in dict(ADMIN_ROLES):
                person.admin_role = request.POST["admin_role"]
                person.save(update_fields=["admin_role"])
                log(request, "changed", f"Admin account: {person}", f"Role {person.get_admin_role_display()}")
            elif action == "off":
                person.is_active = False
                person.save(update_fields=["is_active"])
                from audit.models import StaffSession

                StaffSession.objects.filter(user=person).delete()
                log(request, "changed", f"Admin account: {person}", "Turned off")
            elif action == "on":
                person.is_active = True
                person.save(update_fields=["is_active"])
                log(request, "changed", f"Admin account: {person}", "Turned on")
            elif action == "link":
                send_branded(person.email, "Set your Lejja management password", "staff_invite", {"name": person.name, "link": password_link(person)})
                log(request, "sent", f"Admin account: {person}", "Password link")
            return redirect("dashboard:people")
    owners = User.objects.filter(is_staff=False)
    q = request.GET.get("q", "").strip()[:80]
    if q:
        owners = owners.filter(Q(name__icontains=q) | Q(phone__icontains=q) | Q(email__icontains=q))
    owners = owners.annotate(shops=Count("memberships", filter=Q(memberships__active=True))).order_by("-date_joined")
    return render(request, "manage/people.html", {"admins": admins, "form": form, "page": paginate(request, owners), "q": q, "roles": ADMIN_ROLES})


@area("audit")
def audit(request):
    qs = _audit_rows(request)
    return render(request, "manage/audit.html", {"page": paginate(request, qs, 40), "actions": ACTION_KINDS, "blocked": BlockedAddress.objects.all()[:20]})


def _audit_rows(request):
    qs = AuditLog.objects.select_related("shop")
    where = request.GET.get("where", "")
    if where == "platform":
        qs = qs.filter(platform=True)
    elif where == "shops":
        qs = qs.filter(platform=False)
    if request.GET.get("action"):
        qs = qs.filter(action=request.GET["action"])
    q = request.GET.get("q", "").strip()[:80]
    if q:
        qs = qs.filter(Q(actor_label__icontains=q) | Q(record__icontains=q) | Q(shop__name__icontains=q) | Q(ip__icontains=q))
    start, end = parse_date(request.GET.get("from", "")), parse_date(request.GET.get("to", ""))
    if start:
        qs = qs.filter(created_at__date__gte=start)
    if end:
        qs = qs.filter(created_at__date__lte=end)
    return qs


@area("audit")
def audit_export(request):
    book = Workbook()
    ws = book.active
    ws.title = "Audit log"
    ws.append(["Time", "Who", "Action", "Record", "Change", "Reason", "Shop", "Where", "Address", "Device"])
    for a in _audit_rows(request)[:20000].iterator():
        ws.append([timezone.localtime(a.created_at).strftime("%Y-%m-%d %H:%M:%S"), a.actor_label, a.get_action_display(), a.record, a.change, a.reason,
                   a.shop.name if a.shop else "", "Management" if a.platform else "Shop", a.ip or "", a.device])
    out = io.BytesIO()
    book.save(out)
    log(request, "exported", "Audit log", "Excel")
    return excel(out.getvalue(), f"Lejja audit log {timezone.localdate():%Y-%m-%d}.xlsx")


@require_POST
@super_only
def unblock(request, pk):
    item = get_object_or_404(BlockedAddress, pk=pk)
    log(request, "changed", f"Blocked address {item.ip}", "Unblocked")
    item.delete()
    from django.core.cache import cache

    cache.delete("audit:blocked")
    return redirect("dashboard:audit")


@area("backups")
def backups_view(request):
    security = SecuritySettings.load()
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "make":
            if backups.busy():
                messages.error(request, _t(request, "A backup is already being made."))
            else:
                backups.start(request.user)
                log(request, "backup", "Backup", "Started by hand")
                messages.success(request, _t(request, "The backup is being made. Refresh in a minute."))
        elif action == "restore":
            backup = get_object_or_404(Backup, pk=request.POST.get("backup"), state="ready")
            reason = request.POST.get("reason", "").strip()[:200]
            if len(reason) < 3:
                messages.error(request, _t(request, "Write the reason."))
            else:
                state = "waiting" if security.restore_second_admin else "approved"
                RestoreRequest.objects.create(backup=backup, asked_by=request.user, reason=reason, state=state,
                                              decided_by=None if state == "waiting" else request.user,
                                              decided_at=None if state == "waiting" else timezone.now())
                log(request, "restored", str(backup), "Restore asked" if state == "waiting" else "Restore approved", reason=reason)
                messages.success(request, _t(request, "Restore asked. A second admin must approve it.") if state == "waiting" else _t(request, "Approved."))
        elif action in ("approve", "refuse"):
            ask = get_object_or_404(RestoreRequest, pk=request.POST.get("ask"), state="waiting")
            if ask.asked_by_id == request.user.pk:
                messages.error(request, _t(request, "A second admin must approve it."))
            else:
                ask.state = "approved" if action == "approve" else "refused"
                ask.decided_by, ask.decided_at = request.user, timezone.now()
                ask.save()
                log(request, "restored", str(ask.backup), f"Restore {ask.state}", reason=ask.reason)
        return redirect("dashboard:backups")
    items = Backup.objects.select_related("made_by")
    total = sum(b.size for b in items if b.state == "ready")
    return render(request, "manage/backups.html", {"page": paginate(request, items, 15), "asks": RestoreRequest.objects.select_related("backup", "asked_by", "decided_by")[:10],
                                                   "total": total, "busy": backups.busy(), "security": security})


@area("backups")
def backup_file(request, pk):
    """Super admins download a ready backup. The zip holds keys, so the download is logged."""
    if not request.user.is_super_admin:
        return render(request, "manage/denied.html", status=403)
    item = get_object_or_404(Backup, pk=pk, state="ready")
    path = backups.path_of(item)
    if not path or not path.exists():
        raise Http404()
    log(request, "exported", str(item), "Backup downloaded")
    response = FileResponse(path.open("rb"), as_attachment=True, filename=item.file_name)
    response["Cache-Control"] = "no-store"
    return response


class SiteForm(forms.ModelForm):
    class Meta:
        model = SiteSettings
        fields = ["site_name", "email", "phone", "support_whatsapp", "address", "play_link", "appstore_link", "apk_link", "sender_name", "reply_to",
                  "email_footer", "signup_open", "privacy_text", "terms_text"]
        widgets = {"privacy_text": forms.Textarea(attrs={"rows": 6}), "terms_text": forms.Textarea(attrs={"rows": 6})}


class PlatformForm(forms.ModelForm):
    class Meta:
        model = PlatformSettings
        fields = ["monthly_price", "silver_price", "gold_price", "bronze_shops", "silver_shops", "trial_days", "grace_days", "reminder_days", "code_minutes", "resend_seconds", "code_tries", "pause_minutes",
                  "sms_balance_alert", "day_close_hour"]


class SecurityForm(forms.ModelForm):
    class Meta:
        model = SecuritySettings
        fields = ["lock_after", "lock_minutes", "idle_minutes", "staff_code", "new_device_alert", "auto_block", "restore_second_admin"]


class AppForm(forms.ModelForm):
    class Meta:
        model = AppControl
        fields = ["min_android", "min_ios", "banner", "github_repo", "latest_android", "latest_apk_url"]


class PayForm(forms.ModelForm):
    """Secrets are written only. A blank box keeps what is saved."""

    azampay_client_secret = forms.CharField(required=False, widget=forms.PasswordInput(render_value=False), label="AzamPay client secret")
    azampay_api_key = forms.CharField(required=False, widget=forms.PasswordInput(render_value=False), label="AzamPay API key")
    azampay_callback_token = forms.CharField(required=False, widget=forms.PasswordInput(render_value=False), label="Callback token",
                                             help_text="A long random word. It is part of the callback link you give AzamPay.")

    class Meta:
        model = PaymentKeys
        fields = ["azampay_mode", "azampay_app_name", "azampay_client_id"]


class SmsForm(forms.ModelForm):
    auth_token = forms.CharField(required=False, widget=forms.PasswordInput(render_value=False), label="Twilio auth token")

    class Meta:
        model = SmsKeys
        fields = ["mode", "account_sid", "sender", "messaging_service_sid", "balance"]


class EstimateForm(forms.ModelForm):
    class Meta:
        model = EstimateSettings
        fields = ["enabled", "restock_days", "slow_days", "expense_share", "credit_share", "trend_share", "advice_count"]


SECTIONS = {"site": SiteForm, "platform": PlatformForm, "security": SecurityForm, "app": AppForm, "payments": PayForm, "sms": SmsForm, "estimates": EstimateForm}
MODELS = {"site": SiteSettings, "platform": PlatformSettings, "security": SecuritySettings, "app": AppControl, "payments": PaymentKeys, "sms": SmsKeys, "estimates": EstimateSettings}
SUPER_SECTIONS = {"security", "payments", "sms"}


@area("settings")
def settings_view(request):
    tab = request.GET.get("tab", "platform") if request.GET.get("tab") in SECTIONS else "platform"
    instance = MODELS[tab].load()
    if request.method == "POST":
        if tab in SUPER_SECTIONS and not request.user.is_super_admin:
            return render(request, "manage/denied.html", status=403)
        form = SECTIONS[tab](request.POST, instance=instance)
        if form.is_valid():
            obj = form.save(commit=False)
            for field in getattr(obj, "SECRETS", []):
                value = form.cleaned_data.get(field, "")
                if value:
                    obj.keep(field, value.strip())
            if hasattr(obj, "updated_by_id"):
                obj.updated_by = request.user
            obj.save()
            changed = ", ".join(form.changed_data + [f for f in getattr(obj, "SECRETS", []) if form.cleaned_data.get(f)])
            log(request, "changed", f"Admin settings: {tab}", changed or "Saved")
            from django.core.cache import cache

            cache.delete("azampay:token:sandbox")
            cache.delete("azampay:token:live")
            messages.success(request, _t(request, "Saved."))
            return redirect(f"{request.path}?tab={tab}")
    else:
        form = SECTIONS[tab](instance=instance)
    hints = {f: instance.hint(f) for f in getattr(instance, "SECRETS", [])}
    from django.conf import settings as conf
    from django.urls import reverse

    callback = ""
    if tab == "payments" and instance.reveal("azampay_callback_token"):
        callback = conf.SITE_URL + reverse("website:azampay_callback", args=[instance.reveal("azampay_callback_token")])
    return render(request, "manage/settings.html", {"form": form, "tab": tab, "hints": hints, "callback": callback,
                                                    "locked": tab in SUPER_SECTIONS and not request.user.is_super_admin,
                                                    "tabs": [("platform", "Plan and codes"), ("site", "Site and contacts"), ("app", "App control"),
                                                             ("estimates", "Estimates"), ("payments", "Payments"), ("sms", "SMS"), ("security", "Security")]})


def more(request):
    """The phone list of every area. No menu button: a page of its own."""
    return render(request, "manage/more.html")
