# Local installation guide

Use Git, Python 3.12–3.14, PostgreSQL 14 or later, Flutter stable, Android Studio and an Android emulator. The Windows workspace already has a Python 3.14 virtual environment, a project-local PostgreSQL 17 cluster on port 55432, and Flutter at `C:\flutter\bin\flutter.bat`.

## Existing Windows workspace

From `C:\MobileAppFinalProject`, verify or start PostgreSQL:

```powershell
$pgCtl = 'C:\Program Files\PostgreSQL\17\bin\pg_ctl.exe'
& $pgCtl -D "$PWD\.local-postgres\data" status
# If the project database is stopped:
& $pgCtl -D "$PWD\.local-postgres\data" -l "$PWD\.local-postgres\postgres.log" start -w
```

From `C:\MobileAppFinalProject\backend`:

```powershell
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py seed_catalog
.venv\Scripts\python.exe manage.py check
.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

The portal opens at `http://127.0.0.1:8000/`. Swagger UI is at `http://127.0.0.1:8000/api/docs/`. The local demo users are `demo_student`, `demo_records` and `demo_admin`. The generated local demo password is in the ignored `.local-postgres/demo-password.txt` file in this workspace.

Start an Android emulator from Android Studio. Run the app from the project’s `mobile` directory:

```powershell
& C:\flutter\bin\flutter.bat pub get
& C:\flutter\bin\flutter.bat devices
& C:\flutter\bin\flutter.bat run --dart-define=API_URL=http://10.0.2.2:8000/api/
```

The emulator URL reaches the local host at port 8000. An Android phone on USB can use `adb reverse tcp:8000 tcp:8000` and an APK built with `--dart-define=API_URL=http://127.0.0.1:8000/api/`. For a phone on the same LAN, use the computer’s LAN address in the app and Django’s allowed hosts, and bind Django to that interface.

## Fresh checkout

Create a database role and database from an authorized PostgreSQL administrator session. Grant `CREATEDB` to a local test role only if it must create Django test databases.

```sql
CREATE ROLE student_records LOGIN CREATEDB;
\password student_records
CREATE DATABASE student_records OWNER student_records;
```

From the checkout root:

```powershell
python -m venv backend\.venv
Copy-Item backend\.env.example backend\.env
Set-Location backend
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(64))"
```

Edit `backend/.env` and use the generated Django secret and actual database settings. Run `manage.py migrate`, then use `manage.py createsuperuser` and `manage.py seed_catalog` for a fresh office, or `manage.py seed_demo` for disposable accounts and a sample catalog. The demo command prompts for a password. On macOS and Linux, the virtual environment executable is `backend/.venv/bin/python`; use `flutter` from PATH.
