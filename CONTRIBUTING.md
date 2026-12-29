# Cómo contribuir

Gracias por su interés en el proyecto. Esta guía explica cómo proponer un
cambio y qué debe cumplir para incorporarse. Quien participa en el proyecto
se compromete a respetar su [código de conducta](CODE_OF_CONDUCT.md).

## Por dónde empezar

| Si quiere… | Haga esto |
|---|---|
| Avisar de un error | Abra una [incidencia](https://github.com/constant1n0/iso9001/issues/new/choose) con la plantilla «Error» |
| Proponer una mejora | Abra una incidencia con la plantilla «Propuesta» antes de escribir código |
| Corregir la documentación | Envíe directamente una *pull request* |
| Comunicar una vulnerabilidad | No abra una incidencia pública: siga la [política de seguridad](SECURITY.md) |
| Comunicar una conducta inaceptable | No abra una incidencia pública: siga el [código de conducta](CODE_OF_CONDUCT.md) |

Si el cambio no es pequeño, abra antes una incidencia y espere respuesta. Así
no trabajará en algo que luego no encaje en el proyecto.

## Preparar el entorno

1. Instale la aplicación como indica la guía de operaciones en
   [Ejecución en desarrollo](docs/operaciones.md#ejecución-en-desarrollo). Si
   solo quiere verla en marcha, basta con
   [Docker Compose](docs/operaciones.md#instalación-con-docker-compose).
2. Ejecute las pruebas:

   ```bash
   venv/bin/python -m unittest discover -s tests -p 'test_*.py'
   ```

   La batería completa tarda en torno a un cuarto de hora. Para ejecutar un
   solo fichero, cambie el patrón:

   ```bash
   venv/bin/python -m unittest discover -s tests -p 'test_api_token_commands.py'
   ```

   Las pruebas de PostgreSQL solo se ejecutan si define `TEST_POSTGRES_URI`;
   véase [Integración continua](docs/operaciones.md#integración-continua).

## Cómo está organizado el código

| Ruta | Contenido |
|---|---|
| `app/services/` | La capa de servicios: permisos, validación, reglas de estado y registro de auditoría |
| `app/routes/`, `app/templates/` | La web, un adaptador sobre los servicios |
| `app/mcp_server/` | El servidor MCP para agentes de IA, otro adaptador sobre los mismos servicios |
| `app/models.py`, `migrations/` | Los modelos y las migraciones de Alembic |
| `app/static/` | La hoja de estilos, las tipografías y Chart.js, servidos desde el propio servidor |
| `app/demo/` | Los datos de ejemplo que carga `flask seed-demo` |
| `tests/` | Las pruebas |
| `celery_worker.py` | Las tareas programadas |
| `wsgi.py`, `gunicorn.conf.py`, `iso9001*.service` | El punto de entrada de producción y las unidades de systemd |
| `Dockerfile`, `compose.yaml`, `docker/` | La instalación con Docker Compose |
| `tools/screenshots/` | La herramienta que toma las capturas del README |
| `docs/` | La documentación |
| `odd/tasks/` | Los seguimientos de cada cambio, en inglés: decisiones, comprobaciones y despliegues |

La arquitectura, la matriz de permisos y la forma de escribir un adaptador
están en [`docs/architecture/services.md`](docs/architecture/services.md) (en
inglés).

## Reglas del proyecto

- **Toda escritura pasa por la capa de servicios.** Las rutas web y las
  herramientas MCP no escriben en la base de datos por su cuenta: llaman a un
  servicio, que comprueba los permisos, valida los datos y escribe el registro
  de auditoría.
- **Un cambio de comportamiento llega con sus pruebas y su documentación.** Si
  cambia una pantalla, un permiso, una orden o un mensaje, actualice la guía
  que lo describe en la misma *pull request*.
- **La interfaz no carga recursos de terceros.** Hay una sola hoja de estilos,
  `app/static/css/app.css`, con los tokens de diseño como propiedades
  personalizadas de CSS. La Content-Security-Policy no admite orígenes
  externos, ni manejadores `onclick` u `onsubmit` en línea: los formularios
  que piden confirmación usan `data-confirm="…"` y `app/static/js/app.js`. Las
  piezas de plantilla compartidas están en `app/templates/_partials/`.
- **Nada de datos reales.** No incluya datos de una empresa real, datos
  personales ni credenciales en el código, las pruebas, las capturas o los
  registros que adjunte.

## Capturas del README

Las imágenes de `docs/img/` salen de la aplicación con los datos de ejemplo.
Si cambia una pantalla que aparece en el README, o los datos de `app/demo/`,
vuelva a tomarlas como explica
[`tools/screenshots/README.md`](tools/screenshots/README.md) (en inglés) y
revise cada imagen antes de incluirla.

## Idioma

| Qué | Idioma |
|---|---|
| Interfaz, `README.md`, guía de usuario, guía de operaciones y guía del servidor MCP | Español de España, neutro y profesional. Es la versión de referencia |
| `README.en.md` y `docs/user-guide.md` | Inglés, como traducción del español |
| Código, comentarios, pruebas, mensajes de *commit* y *pull requests* | Inglés |

Si cambia un texto en español que tiene traducción, actualice también la
traducción.

## *Commits* y *pull requests*

- Escriba los mensajes según [Conventional Commits](https://www.conventionalcommits.org/es/),
  en inglés: `feat(settings): …`, `fix(mcp): …`, `docs(settings): …`,
  `test(equipment): …`.
- Prefiera *pull requests* pequeñas, de unas 400 líneas cambiadas como
  orientación, cada una con un comportamiento completo: el código, sus pruebas
  y su documentación.
- La rama `main` está protegida: una *pull request* se fusiona cuando pasan
  las comprobaciones `Python 3.11 tests` y `Python 3.14 tests`.

## Licencia

Al contribuir acepta que su aportación se publique bajo la
[GNU General Public License v3.0](LICENSE), la licencia del proyecto.
