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

# Database URL. The password is percent-encoded, so reserved URL characters work.
if [ -z "${DATABASE_URI:-}" ] && [ -n "${POSTGRES_PASSWORD:-}" ]; then
    DATABASE_URI=$(python -c 'import os, urllib.parse
password = urllib.parse.quote(os.environ["POSTGRES_PASSWORD"], safe="")
print(f"postgresql://iso9001:{password}@db:5432/iso9001")')
    export DATABASE_URI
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
