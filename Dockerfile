# Image for every service of compose.yaml (web, worker, beat, mcp).
# The command chooses the process; docker/entrypoint.sh prepares the environment.
FROM python:3.14-slim

# /usr/local/sbin goes first so `flask` resolves to the entrypoint link below.
ENV PATH=/usr/local/sbin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Runtime libraries of WeasyPrint (PDF). The PDF fonts ship with the application.
RUN apt-get update \
    && apt-get install --yes --no-install-recommends \
        libpango-1.0-0 \
        libharfbuzz0b \
        libpangoft2-1.0-0 \
        libharfbuzz-subset0 \
    && rm -rf /var/lib/apt/lists/*

# Unprivileged user that runs every process. /data and /run/iso9001 are created
# with that owner, so a new named volume mounted there is writable by it.
# /run/iso9001 holds the generated passwords (the secrets service).
RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --create-home app \
    && install --directory --owner app --group app --mode 700 /data \
    && install --directory --owner app --group app --mode 755 /run/iso9001

WORKDIR /app

COPY requirements.txt .
RUN pip install --requirement requirements.txt && pip check

COPY . .
# Readable whatever the umask of the checkout; only root can write the code.
RUN chmod -R a+rX,go-w /app \
    && chmod 755 /app/docker/entrypoint.sh \
    && ln -s /app/docker/entrypoint.sh /usr/local/sbin/flask

USER app

ENTRYPOINT ["/app/docker/entrypoint.sh"]
CMD ["gunicorn", "-c", "gunicorn.conf.py", "wsgi:app"]
