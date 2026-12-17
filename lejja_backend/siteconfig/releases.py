"""The newest Android app on offer: typed by the super admin, or read from the GitHub release."""
import json
import logging
import re
import urllib.request

from django.core.cache import cache

from .models import AppControl, SiteSettings

logger = logging.getLogger(__name__)
CACHE_KEY = "siteconfig:latest-release"
CACHE_SECONDS = 30 * 60
VERSION = re.compile(r"(\d+)\.(\d+)\.(\d+)")


def _from_github(repo):
    """The latest published release of the repository: its version from the tag and its APK link."""
    request = urllib.request.Request(f"https://api.github.com/repos/{repo}/releases/latest",
                                     headers={"Accept": "application/vnd.github+json", "User-Agent": "lejja-server"})
    with urllib.request.urlopen(request, timeout=5) as response:  # noqa: S310 - a fixed https address
        data = json.loads(response.read(400_000).decode("utf-8"))
    found = VERSION.search(str(data.get("tag_name") or data.get("name") or ""))
    if not found:
        return None
    apk = next((a.get("browser_download_url") for a in data.get("assets") or [] if str(a.get("name", "")).lower().endswith(".apk")), "")
    url = apk or str(data.get("html_url") or "")
    if not url.startswith("https://github.com/"):
        return None
    return {"version": ".".join(found.groups()), "url": url}


def latest():
    """{"version": "1.2.0", "url": "..."} or {} when nothing newer is known. Read from GitHub at most every half hour."""
    control = AppControl.load()
    if control.latest_android:
        return {"version": control.latest_android, "url": control.latest_apk_url or SiteSettings.load().apk_link}
    if not control.github_repo:
        return {}
    cached = cache.get(CACHE_KEY)
    if cached is not None and cached.get("repo") == control.github_repo:
        return cached.get("release") or {}
    release = None
    try:
        release = _from_github(control.github_repo)
    except Exception as error:  # noqa: BLE001 - GitHub being away must never stop a sync
        logger.warning("GitHub release check failed: %s", error)
    if release and control.latest_apk_url:
        release["url"] = control.latest_apk_url
    cache.set(CACHE_KEY, {"repo": control.github_repo, "release": release}, CACHE_SECONDS)
    return release or {}
