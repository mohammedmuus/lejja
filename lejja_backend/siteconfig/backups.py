"""
Whole-platform backups as one zip: a copy of the database, the same data as
JSON, shop files such as receipt photos, the source with its .env, one CSV per
table and restore.py to put it all back.
"""
import csv
import io
import json
import sqlite3
import tempfile
import threading
import time
import zipfile
from datetime import timedelta
from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.core.management import call_command
from django.db import close_old_connections, connection
from django.utils import timezone

from .models import Backup

SKIP_EXPORT = {"sessions.session", "api.appsession", "api.downloadticket", "api.syncop", "audit.staffsession", "auth.permission",
               "contenttypes.contenttype", "accounts.logincode", "accounts.codepause"}
SECRET_FIELDS = {"password", "refresh_hash", "previous_hash", "token", "secret", "code_hash", "auth_token", "azampay_client_secret",
                 "azampay_api_key", "azampay_callback_token", "session_mark", "payload"}
SECTIONS = {
    "accounts": "people", "shops": "shops", "stock": "stock", "sales": "sales", "expenses": "expenses", "credit": "credit",
    "cashbook": "cashbook", "billing": "billing", "support": "support", "outbox": "messages", "siteconfig": "site", "audit": "audit",
}
SKIP_DIRS = {"media", "private_media", "backups", "staticfiles", "venv", ".venv", "env", "node_modules", "__pycache__", ".git", ".idea",
             ".vscode", "qa_tests", "logs"}
_lock = threading.Lock()


def root():
    path = Path(settings.BACKUP_ROOT)
    path.mkdir(parents=True, exist_ok=True)
    return path


def path_of(backup):
    """The zip on disk. The name comes from the database, never from a request."""
    return root() / backup.file_name if backup.file_name else None


def busy():
    stale = timezone.now() - timedelta(hours=2)
    Backup.objects.filter(state="making", created_at__lt=stale).update(state="failed", error="It stopped before it finished.", finished_at=timezone.now())
    return Backup.objects.filter(state="making").exists()


def start(user, kind="manual"):
    """Records a new backup and makes it in the background, so the page answers at once."""
    backup = Backup.objects.create(made_by=user, kind=kind)
    threading.Thread(target=_run, args=(backup.pk,), daemon=True, name="lejja-backup").start()
    return backup


def _run(pk):
    close_old_connections()
    try:
        with _lock:
            make(Backup.objects.get(pk=pk))
    finally:
        close_old_connections()


def make(backup):
    began = time.time()
    stamp = timezone.localtime(backup.created_at).strftime("%Y-%m-%d-%H%M")
    name = f"lejja-backup-{stamp}-{str(backup.pk)[:8]}.zip"
    target = root() / name
    partial = target.with_suffix(".part")
    counts = {"records": 0, "files": 0, "tables": 0}
    try:
        with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as archive:
            _database(archive)
            _files(archive, counts)
            _source(archive)
            _exports(archive, counts)
            archive.write(Path(__file__).with_name("restore_script.py"), "restore.py")
            archive.writestr("manifest.json", json.dumps({
                "made": timezone.localtime(backup.created_at).strftime("%d %B %Y %H:%M"),
                "database": "sqlite" if connection.vendor == "sqlite" else connection.vendor,
                "records": counts["records"], "files": counts["files"],
            }, indent=1))
            archive.writestr("READ ME.txt", _readme(backup, counts))
        partial.replace(target)
        backup.state, backup.file_name, backup.size = "ready", name, target.stat().st_size
        backup.summary = f"{counts['records']} records, {counts['tables']} tables and {counts['files']} files"
    except Exception as error:  # noqa: BLE001 - shown on the backups page
        partial.unlink(missing_ok=True)
        backup.state, backup.error = "failed", str(error)[:300]
    backup.seconds = int(time.time() - began)
    backup.finished_at = timezone.now()
    backup.save()
    if backup.state == "ready":
        prune()


def prune():
    keep = getattr(settings, "BACKUPS_KEPT", 30)
    for old in Backup.objects.filter(state="ready")[keep:]:
        remove(old)


def remove(backup):
    path = path_of(backup)
    if path and path.exists():
        path.unlink()
    backup.delete()


def _database(archive):
    if connection.vendor == "sqlite":
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "lejja.sqlite3"
            source = sqlite3.connect(settings.DATABASES["default"]["NAME"])
            dest = sqlite3.connect(copy)
            with dest:
                source.backup(dest)
            source.close()
            dest.close()
            archive.write(copy, "database/lejja.sqlite3")
    with tempfile.TemporaryDirectory() as tmp:
        dump = Path(tmp) / "data.json"
        call_command("dumpdata", "--natural-foreign", "--natural-primary", "--indent", "1", "--output", str(dump),
                     "--exclude", "contenttypes", "--exclude", "auth.permission", "--exclude", "sessions", "--exclude", "audit.staffsession",
                     "--exclude", "api.appsession", "--exclude", "api.downloadticket", "--exclude", "siteconfig.backup",
                     "--exclude", "siteconfig.restorerequest", "--exclude", "accounts.logincode")
        archive.write(dump, "database/data.json")


def _source(archive):
    base = Path(settings.BASE_DIR)
    for path in sorted(base.rglob("*")):
        rel = path.relative_to(base)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if not path.is_file() or path.is_symlink():
            continue
        if path.suffix in (".pyc", ".log", ".part") or path.name.startswith("db.sqlite3"):
            continue
        archive.write(path, f"source/{rel.as_posix()}")


def _files(archive, counts):
    for folder, base in (("files/public", Path(settings.MEDIA_ROOT)), ("files/private", Path(settings.PRIVATE_MEDIA_ROOT))):
        if not base.exists():
            continue
        for path in sorted(base.rglob("*")):
            if path.is_file() and not path.is_symlink():
                archive.write(path, f"{folder}/{path.relative_to(base).as_posix()}")
                counts["files"] += 1


def _cell(value):
    if value is None:
        return ""
    if hasattr(value, "isoformat"):
        return value.isoformat()
    text = str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


def _exports(archive, counts):
    for model in apps.get_models():
        label = model._meta.label_lower
        app = model._meta.app_label
        if label in SKIP_EXPORT or app not in SECTIONS or model is Backup:
            continue
        fields = [f for f in model._meta.concrete_fields if f.name not in SECRET_FIELDS]
        rows = model._default_manager.all().order_by("pk")
        if not rows.exists():
            continue
        text = io.StringIO()
        writer = csv.writer(text)
        writer.writerow([str(f.verbose_name) for f in fields])
        for obj in rows.iterator(chunk_size=2000):
            writer.writerow([_cell(getattr(obj, f.attname)) for f in fields])
            counts["records"] += 1
        archive.writestr(f"exports/{SECTIONS[app]}/{app}-{model._meta.model_name}.csv", "﻿" + text.getvalue())
        counts["tables"] += 1


def _readme(backup, counts):
    when = timezone.localtime(backup.created_at).strftime("%d %B %Y at %H:%M")
    return (
        f"Lejja backup made on {when} by {backup.made_by or 'the nightly job'}.\n\n"
        "TO RESTORE EVERYTHING: unzip this file, open a terminal in the unzipped folder and run\n"
        "    python restore.py <new empty folder>\n"
        "It puts back the code, settings, database and every file, installs the packages and prepares the site.\n\n"
        "source/                 The website code with its .env settings file (holds keys: keep this zip safe).\n"
        "database/lejja.sqlite3  A copy of the database file, when the site runs on SQLite.\n"
        "database/data.json      Every record, for any database: python manage.py loaddata data.json\n"
        "files/private/          Receipt photos and other shop files. Copy into private_media/.\n"
        "exports/                One CSV per table, grouped by section.\n\n"
        f"{counts['records']} records in {counts['tables']} tables and {counts['files']} files.\n"
        "Sign in codes, tokens and keys are not in the CSV files.\n"
        "This file holds shop and personal data. Keep it somewhere safe.\n"
    )
