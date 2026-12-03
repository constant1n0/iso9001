# Este archivo es parte de "ISO9001 QMS".
#
# "ISO9001 QMS" es software libre: puede redistribuirlo y/o modificarlo
# bajo los términos de la Licencia Pública General GNU publicada por la
# Free Software Foundation, ya sea la versión 3 de la Licencia o (a su
# elección) cualquier versión posterior.
#
# "ISO9001 QMS" se distribuye con la esperanza de que sea útil,
# pero SIN NINGUNA GARANTÍA; incluso sin la garantía implícita de
# COMERCIABILIDAD o IDONEIDAD PARA UN PROPÓSITO PARTICULAR. Consulte la
# Licencia Pública General GNU para obtener más detalles.
#
# Debería haber recibido una copia de la Licencia Pública General GNU
# junto con este programa. En caso contrario, consulte <https://www.gnu.org/licenses/>.

import os
from datetime import timedelta
from dotenv import load_dotenv

# Cargar las variables del archivo .env
load_dotenv()

class Config:
    # Modo de depuración (desactivado por defecto para producción)
    DEBUG = os.environ.get('FLASK_DEBUG', 'False').lower() in ('true', '1', 'yes')

    # Configuración de la base de datos
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URI')
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Clave secreta para sesiones y CSRF
    SECRET_KEY = os.environ.get('SECRET_KEY')

    # Configuración de cookies de sesión seguras
    SESSION_COOKIE_SECURE = os.environ.get('FLASK_DEBUG', 'False').lower() not in ('true', '1', 'yes')
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    # The session cookie is a browser-session cookie (no Expires): it ends when
    # the browser closes. app/session_lifetime.py also signs a user out after
    # SESSION_IDLE_TIMEOUT without a request or SESSION_ABSOLUTE_LIFETIME after
    # sign-in, from timestamps kept in the signed session (DD4). No "remember
    # me" cookie is offered.
    SESSION_IDLE_TIMEOUT = timedelta(hours=8)
    SESSION_ABSOLUTE_LIFETIME = timedelta(hours=12)
    # Sessions are never permanent, but Flask still refuses any session cookie
    # signed more than this long ago, before any hook runs. It is only a
    # backstop, well above both limits, so a session left open overnight still
    # reaches the hook, which signs it out with the expiry message and a
    # security-log line. The limits themselves come from the signed stamps.
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)

    # Configuración del registro de eventos de seguridad
    SECURITY_LOG_ENABLED = os.environ.get(
        'SECURITY_LOG_ENABLED', 'True'
    ).lower() in ('true', '1', 'yes')
    SECURITY_LOG_FILE = os.environ.get(
        'SECURITY_LOG_FILE',
        os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            'logs',
            'security.log',
        ),
    )

    # Reverse proxies (e.g. Traefik) whose X-Forwarded-For/-Proto are honoured:
    # comma-separated addresses or CIDR networks; empty = none; '*' is refused
    TRUSTED_PROXIES = os.environ.get('TRUSTED_PROXIES', '')

    # Rate-limit counters (Flask-Limiter): shared storage such as
    # redis://host:6379/2 in production, so every worker counts the same
    # requests; in-memory counters stand in while that storage is unreachable
    RATELIMIT_STORAGE_URI = (
        os.environ.get('RATELIMIT_STORAGE_URI', '').strip() or 'memory://'
    )
    RATELIMIT_KEY_PREFIX = 'iso9001'
    # short timeouts so a stalled Redis fails fast and the in-memory fallback
    # takes over instead of blocking login until the TCP timeout
    RATELIMIT_STORAGE_OPTIONS = (
        {'socket_connect_timeout': 1, 'socket_timeout': 1}
        if RATELIMIT_STORAGE_URI.startswith(('redis://', 'rediss://'))
        else {}
    )
    RATELIMIT_IN_MEMORY_FALLBACK_ENABLED = True

    # MCP HTTP transport limits (``limits`` notation, one rate each), counted
    # on the storage above: requests per API token after authentication, and
    # failed bearer authentications per client address. Checked at start-up.
    MCP_TOKEN_RATE_LIMIT = (
        os.environ.get('MCP_TOKEN_RATE_LIMIT', '').strip() or '120/minute'
    )
    MCP_AUTH_FAILURE_RATE_LIMIT = (
        os.environ.get('MCP_AUTH_FAILURE_RATE_LIMIT', '').strip() or '20/minute'
    )

    # Attachments of document revisions (decision DC7) and equipment checks:
    # equipment certificates use the equipment-certificates/ subdirectory,
    # accept only PDF and cap DOCUMENT_MAX_BYTES at 20 MB.
    # Files live on the
    # server outside static/ and are served only by the authorized download
    # route. Empty directory = <instance path>/documents; it is created at
    # start-up and must be included in the backups. DOCUMENT_MAX_BYTES is the
    # largest file accepted (20 MB by default); MAX_CONTENT_LENGTH follows it
    # with room for the form, so larger requests get a 413.
    DOCUMENT_STORAGE_DIR = os.environ.get('DOCUMENT_STORAGE_DIR', '').strip() or None
    DOCUMENT_MAX_BYTES = (
        os.environ.get('DOCUMENT_MAX_BYTES', '').strip() or 20 * 1024 * 1024
    )

    # Configuración de correo
    MAIL_SERVER = 'smtp.gmail.com'
    MAIL_PORT = 587
    MAIL_USE_TLS = True
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER')
    PASSWORD_RESET_BASE_URL = os.environ.get('PASSWORD_RESET_BASE_URL')

    # Mensajes de validación de WTForms en español (ver forms.BaseForm)
    WTF_I18N_ENABLED = False

    # Awareness coverage (7.3): pending when the latest closed session is
    # strictly older than this many calendar months before the local date.
    # Positive integer; default 12. Configure via the environment at start-up.
    AWARENESS_PERIOD_MONTHS = int(os.environ.get('AWARENESS_PERIOD_MONTHS', '12'))

    # Zona horaria para fechas locales y tareas programadas
    APP_TIMEZONE = os.environ.get('APP_TIMEZONE', 'Europe/Madrid')

    # Configuración para Celery (solo la usa celery_worker.py; la
    # programación de tareas periódicas se define allí)
    CELERY_BROKER_URL = os.environ.get('CELERY_BROKER_URL')
    CELERY_RESULT_BACKEND = os.environ.get('CELERY_RESULT_BACKEND')
