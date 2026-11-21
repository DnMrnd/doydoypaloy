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
