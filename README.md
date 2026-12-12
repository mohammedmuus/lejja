# Lejja

Bookkeeping for retail and wholesale shops in Tanzania: sales, stock by the piece, carton or kilo, expenses, credit customers, the daily cash count and reports in English and Kiswahili.

- `lejja_backend`  Django 6.1 site, shop web app at `/app/`, management portal at the hidden path in `.env`, and the phone API at `/api/v1/`.
- `lejja_app`      Flutter app for Android and iPhone. Works without internet and sends records when online.

## Backend on this PC (PowerShell)

```
cd "D:\newvolumed\Django Projects\lejja\lejja_backend"
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py build_assets
python manage.py createsuperuser
python manage.py runserver 0.0.0.0:8000
```

Shop app: http://127.0.0.1:8000/app/  Management: http://127.0.0.1:8000/<MANAGEMENT_PATH>/ (the value is in `.env`).
With SMS off, sign in codes print in the terminal. Admin codes arrive by email, which prints in the terminal too.

After changing anything in `assets_src`, run `python manage.py build_assets` again.

## Keys in management

Admin settings in management holds everything that changes without a new release:

- Payments: AzamPay app name, client ID, client secret, API key and callback token, and the switch Off, Sandbox or Live. Give AzamPay the callback link shown there.
- SMS: Twilio account SID, auth token and sender, and the switch Off or Live.
- Plan and codes: monthly price (TSh 15,000), trial, grace and reminder days, code lifetime and wrong code pause.

## Scheduled jobs

On a server with cron, run daily: `plan_reminders`, `day_close_reminders` (evening), `nightly_backup` and `sweep`.
On the free PythonAnywhere plan, open these links from cron-job.org instead (TASK_KEY is in `.env`):

```
https://lejja.pythonanywhere.com/tasks/plan-reminders/<TASK_KEY>/
https://lejja.pythonanywhere.com/tasks/day-close/<TASK_KEY>/
https://lejja.pythonanywhere.com/tasks/backup/<TASK_KEY>/
https://lejja.pythonanywhere.com/tasks/sweep/<TASK_KEY>/
```

## Phone app

The `android` folder holds the Lejja settings only. Let Flutter add the rest once; it does not replace files that are already there:

```
cd "D:\newvolumed\Django Projects\lejja\lejja_app"
flutter create --org tz.co.lejja --project-name lejja_app --platforms android,ios .
flutter pub get
flutter analyze
flutter run
```

Debug builds talk to http://10.0.2.2:8000 (the PC from the Android emulator). For a phone on the same Wi-Fi:
`flutter run --dart-define=LJ_API=http://<PC address>:8000`

Release APK for the demo server:
```
flutter build apk --release --dart-define=LJ_API=https://lejja.pythonanywhere.com --dart-define=LJ_SHIELD=false
```
Store builds pass `LJ_CERT_SHA256` (and `LJ_TEAM_ID` on iPhone) so the app protection turns on. codemagic.yaml has both workflows.
