# Deployment reference

This project runs locally. The repository includes a Compose configuration for a possible future institutional installation with PostgreSQL, Gunicorn and Caddy.

On a host with Docker and working HTTPS DNS, copy `.env.deploy.example` to `.env.deploy`. Set the permitted hostname, a fresh Django secret, the database credentials, and the institution’s HTTPS origin. Leave debugging disabled.

From the repository root on that host:

```sh
docker compose --env-file .env.deploy up -d db
docker compose --env-file .env.deploy build backend
docker compose --env-file .env.deploy run --rm backend python manage.py migrate
docker compose --env-file .env.deploy run --rm backend python manage.py collectstatic --noinput
docker compose --env-file .env.deploy run --rm backend python manage.py seed_catalog
docker compose --env-file .env.deploy run --rm backend python manage.py createsuperuser
docker compose --env-file .env.deploy up -d
```

Caddy serves collected static files and terminates HTTPS. Keep PostgreSQL and Gunicorn on the private Docker network. Back up the database and private attachments together. Run Django deployment checks and test the complete staff workflow with the actual HTTPS host.

For a distribution build, copy `mobile/android/key.properties.example` to `mobile/android/key.properties` and supply the institution’s Android signing keystore and local signing credentials. Run from `mobile/`:

```sh
flutter build apk --release --dart-define=API_URL=https://records.example.edu/api/
```

Use the actual HTTPS host in the release build.

## Vercel demo

Import `DnMrnd/doydoypaloy` from GitHub in Vercel. Set **Root Directory** to
`backend` and select **Django**. Keep the default build settings. Vercel detects
`manage.py` and collects static assets automatically.
[See Django on Vercel.](https://vercel.com/docs/frameworks/full-stack/django)

Create a fresh hosted PostgreSQL database, for example with Neon. In the Vercel
project, set the following environment variables for Production.

| Variable | Value |
| --- | --- |
| `DJANGO_DEBUG` | `0` |
| `DJANGO_SECRET_KEY` | A new random secret of at least 50 characters |
| `DJANGO_ALLOWED_HOSTS` | The assigned Vercel hostname, without `https://` |
| `DJANGO_CSRF_ORIGINS` | The same hostname with the `https://` prefix |
| `DJANGO_TRUST_HTTPS_PROXY` | `1` |
| `RECORDS_DISABLE_UPLOADS` | `1` |
| `POSTGRES_HOST` | Hosted PostgreSQL hostname |
| `POSTGRES_PORT` | Hosted PostgreSQL port, usually `5432` |
| `POSTGRES_DB` | Hosted database name |
| `POSTGRES_USER` | Hosted database role |
| `POSTGRES_PASSWORD` | Hosted database password |
| `POSTGRES_SSLMODE` | `require` for Neon |

Redeploy if you add or change these settings after the first build. Use fresh cloud
credentials. See [Postgres on Vercel](https://vercel.com/docs/postgres).

In a separate local PowerShell session, set the same environment variables before
running the commands below. Set all six `POSTGRES_*` variables explicitly so they
override `backend/.env`. Use the direct database hostname for migrations if your
provider supplies both direct and pooled connections. Start with an empty database
so the seed creates sample document types without attachment requirements.

```powershell
cd backend
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_catalog
.\.venv\Scripts\python.exe manage.py createsuperuser
```

Confirm `/health/` returns `ok`, then sign in at `/management/` to confirm
database access. Register a fictional student through the mobile app and use
`/login/` to review their request as staff.

Build the Android demo separately from `mobile/` with the actual Vercel URL and
the signing configuration described above.

```powershell
flutter build apk --release --dart-define=API_URL=https://your-project.vercel.app/api/ --dart-define=DISABLE_UPLOADS=true
```
