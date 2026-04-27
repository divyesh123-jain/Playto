#!/usr/bin/env bash
set -e

python manage.py migrate --noinput
python manage.py collectstatic --noinput

python manage.py djangohuey --queue default &
HUEY_PID=$!

gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 &
GUNI_PID=$!

trap "kill -TERM $HUEY_PID $GUNI_PID 2>/dev/null; wait" SIGTERM SIGINT

wait -n
kill -TERM $HUEY_PID $GUNI_PID 2>/dev/null || true
exit 1
