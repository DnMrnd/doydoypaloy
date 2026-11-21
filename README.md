# University Records

Student Document Request, Processing, and Release Management System

A Flutter Android app and a Django staff portal use one PostgreSQL database. Django REST Framework exposes the catalog, requests, attachments, status history and notifications. The portal and API share workflow and access controls. School personnel prepare official academic documents separately.

## Run locally on this Windows workspace

PostgreSQL uses the project-local cluster on port 55432. The ignored `backend/.env` is already configured. See the [installation guide](docs/INSTALLATION_GUIDE.md) for restarting PostgreSQL or setting up a fresh checkout.

From `C:\MobileAppFinalProject\backend`:

```powershell
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py seed_catalog
.venv\Scripts\python.exe manage.py test --noinput
.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

In the browser, open `http://127.0.0.1:8000/` for the staff portal or `http://127.0.0.1:8000/api/docs/` for Swagger. Use `demo_student` on Android, `demo_records` in the staff portal, or `demo_admin` for administrative management. Read the local demonstration password from `.local-postgres/demo-password.txt` in the project root.

From `C:\MobileAppFinalProject\mobile`:

```powershell
& C:\flutter\bin\flutter.bat pub get
& C:\flutter\bin\flutter.bat analyze
& C:\flutter\bin\flutter.bat test test
& C:\flutter\bin\flutter.bat run --dart-define=API_URL=http://10.0.2.2:8000/api/
```

Install or rebuild the local Android APK from the same directory:

```powershell
& C:\flutter\bin\flutter.bat build apk --debug --dart-define=API_URL=http://10.0.2.2:8000/api/
adb install -r build\app\outputs\flutter-apk\app-debug.apk
```

## Repository

```text
backend/
  config/                  Django settings, URLs and API schema
  accounts/                Users, roles, profiles, authentication and audit
  documents/               Catalog, requirements and release methods
  records/                 Workflow, files, reports, portal views and tests
    management/commands/   Demo seeding and integration rehearsal
    static/office/         Portal CSS and JavaScript
  templates/office/        Django portal templates
  requirements.txt         Python dependencies
  manage.py
mobile/
  android/                 Android project and signing template
  lib/                     Models, API, sessions, navigation and screens
  test/                    Flutter widget and service tests
  integration_test/        Live Android lifecycle test
docs/                      Requirements, architecture, ERD, API and manuals
postman/                   Postman collection
deployment/                Optional institutional deployment configuration
```

Start with the [user manual](docs/USER_MANUAL.md), [API guide](docs/API_DOCUMENTATION.md), or [test cases](docs/TEST_CASES.md).
