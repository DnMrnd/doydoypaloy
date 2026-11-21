# Test cases and results

| Verification | Result | Coverage |
|---|---|---|
| Django, DRF and PostgreSQL | 8 passed | Student registration and profile, token lifecycle, catalog and paging, unique request numbers, retries, attachment validation and access, rejection and correction, workflow and release, reports, CSRF, and administrator account management. |
| OpenAPI | Passed | Schema generated and validated with warnings treated as errors. Swagger UI and lifecycle paths verified. |
| Flutter analysis | Passed | No analyzer issues. |
| Flutter widget and service tests | 6 passed | Registration and sign-in forms, navigation, server errors, notification display, attachment selection, and session expiration. |
| Flutter Android lifecycle | 1 passed | A Flutter sign-in and real multipart PNG upload created `SDR-2026-000001`. The Django portal downloaded the fixture, verified, assigned, processed, and recorded release. Flutter displayed the released status and pickup instructions. DRF returned all five history events and five unread notifications. |
| Standalone Android APK | Passed | Installed and signed in on the emulator. The native Android Downloads picker attached a PNG and submitted SDR-2026-000002 as demo_student. The live staff portal recorded the handover. The APK displayed Released, pickup instructions, and the in-app notification. |

The Android integration test uses a generated PNG with the app’s attachment selector. Its multipart request, private download, workflow, and persistence use the running Django and PostgreSQL services. The host test authenticates to the live staff portal and submits its CSRF-protected forms.

## Reproduce the suites

From `C:\MobileAppFinalProject\backend`:

```powershell
.venv\Scripts\python.exe manage.py test --noinput
.venv\Scripts\python.exe manage.py spectacular --validate --fail-on-warn --file ..\docs\openapi.yaml
```

From `C:\MobileAppFinalProject\mobile`:

```powershell
& C:\flutter\bin\flutter.bat analyze
& C:\flutter\bin\flutter.bat test test
```

To reproduce the Android lifecycle, start PostgreSQL, Django on port 8000 and the Android emulator. From a terminal in `backend/`, run the host rehearsal and enter the demo staff password at its prompt:

```powershell
$run = [Guid]::NewGuid().ToString()
Write-Output $run
.venv\Scripts\python.exe manage.py rehearse_mobile_release $run
```

From another terminal in `mobile/`:

```powershell
$run = Read-Host 'Enter the run ID shown in the backend terminal'
& C:\flutter\bin\flutter.bat test integration_test\lifecycle_test.dart -d emulator-5554 "--dart-define=INTEGRATION_RUN=$run"
```

The demo account stays in the host runner. The Android build receives only the run identifier.
