"""
Scheduled jobs started by a link, for hosting plans without a scheduler.
An outside cron service opens /cron/<job>/?key=... once a day. The key lives
only in the server's .env (CRON_KEY); without it every link answers 404.
"""
import hmac
from io import StringIO

from django.conf import settings
from django.core.management import call_command
from django.http import Http404, HttpResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt

from lejja.ratelimit import over_limit

# Only these commands can be started from a link.
JOBS = {"credit_reminders", "plan_reminders", "day_close_reminders"}


@csrf_exempt
@never_cache
def run(request, job):
    key = getattr(settings, "CRON_KEY", "")
    given = request.GET.get("key", "") or request.headers.get("X-Cron-Key", "")
    if job not in JOBS or len(key) < 32 or not hmac.compare_digest(given.encode(), key.encode()):
        raise Http404()
    # A job runs at most twice an hour, so a leaked or repeated link cannot flood customers with SMS.
    if over_limit(f"cron:{job}", 2, 3600):
        return HttpResponse("Already ran recently.\n", content_type="text/plain", status=429)
    out = StringIO()
    call_command(job, stdout=out)
    return HttpResponse(out.getvalue(), content_type="text/plain")
