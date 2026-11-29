#!/bin/sh
set -e

if [ -n "$DB_HOST" ]; then
    echo "Waiting for PostgreSQL at $DB_HOST:${DB_PORT:-5432}..."
    until pg_isready -h "$DB_HOST" -p "${DB_PORT:-5432}" -U "${DB_USER:-postgres}" >/dev/null 2>&1; do
        sleep 2
    done
    python manage.py ensure_database
fi

python manage.py migrate --noinput
python manage.py collectstatic --noinput

exec gunicorn config.wsgi:application \
    --bind "0.0.0.0:8000" \
    --workers "${WEB_CONCURRENCY:-4}" \
    --timeout "${WEB_TIMEOUT:-120}"
