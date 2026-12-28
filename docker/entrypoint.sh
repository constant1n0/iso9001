#!/bin/sh
# Container entrypoint: prepare the environment, then run the service command.
#
# One image serves every process; the command picks it:
#   gunicorn ...  web: generates the secret key if needed and runs migrations
#   anything else worker, beat, mcp: reads the key that web generated
#
# The image also links this script as /usr/local/sbin/flask, so that
# `docker compose exec web flask ...` gets the same environment.
set -eu

secret_file=/data/secret_key

if [ "${0##*/}" = flask ]; then
    set -- /usr/local/bin/flask "$@"
fi

# Connection URLs, unless already set. The passwords come from the files the
# secrets service created (compose.yaml) and are percent-encoded, so reserved
# URL characters work. They are never printed.
url_with_password() {
    python -c 'import sys, urllib.parse
path, before, after = sys.argv[1:]
try:
    with open(path) as file:
        password = file.read().rstrip("\n")
except OSError as error:
    sys.exit(f"Cannot read the password file {path}: {error.strerror}.")
if not password:
    sys.exit(f"The password file {path} is empty.")
print(before + urllib.parse.quote(password, safe="") + after)' "$@"
}

postgres_file=/run/iso9001/postgres_password
redis_file=/run/iso9001/redis_password

if [ -z "${DATABASE_URI:-}" ]; then
    DATABASE_URI=$(url_with_password "$postgres_file" "postgresql://iso9001:" "@db:5432/iso9001")
    export DATABASE_URI
fi
if [ -z "${CELERY_BROKER_URL:-}" ]; then
    CELERY_BROKER_URL=$(url_with_password "$redis_file" "redis://:" "@redis:6379/0")
    export CELERY_BROKER_URL
fi
if [ -z "${RATELIMIT_STORAGE_URI:-}" ]; then
    RATELIMIT_STORAGE_URI=$(url_with_password "$redis_file" "redis://:" "@redis:6379/2")
    export RATELIMIT_STORAGE_URI
fi

# Secret key: the operator's value, else the one kept in the data volume.
# Only web creates it; worker, beat and mcp start after web is healthy
# (depends_on in compose.yaml), so the file exists by then.
if [ -z "${SECRET_KEY:-}" ]; then
    if [ "$1" = gunicorn ] && [ ! -s "$secret_file" ]; then
        (
            umask 077
            partial=$(mktemp "$secret_file.XXXXXX")
            python -c 'import secrets; print(secrets.token_hex(32))' > "$partial"
            chmod 600 "$partial"
            mv "$partial" "$secret_file"
        )
        echo "Generated a new secret key in $secret_file."
    fi
    if [ ! -s "$secret_file" ]; then
        echo "No secret key: start the web service first, or set ISO9001_SECRET_KEY." >&2
        exit 1
    fi
    SECRET_KEY=$(cat "$secret_file")
    export SECRET_KEY
fi

# Only web migrates the database.
if [ "$1" = gunicorn ]; then
    /usr/local/bin/flask --app run.py db upgrade
fi

exec "$@"
