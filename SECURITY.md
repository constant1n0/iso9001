# Política de seguridad

## Versiones con soporte

El proyecto todavía no publica versiones numeradas. Las correcciones de
seguridad se aplican a la rama `main`.

## Cómo comunicar una vulnerabilidad

No abra una incidencia pública. Use el aviso privado de GitHub:

1. Abra la pestaña **Security** del repositorio.
2. Pulse **Report a vulnerability**.
3. Describa el problema.

Ayuda que el aviso incluya:

- El *commit* o la fecha de la instalación afectada.
- Los pasos para reproducirlo.
- Qué podría conseguir un atacante.
- Si la instalación es manual o con Docker Compose.

No adjunte datos reales de su empresa, datos personales ni credenciales.

## Qué ocurre después

El mantenedor revisa el aviso y responde por ese mismo canal. Si la
vulnerabilidad se confirma, la corrección se publica en `main`.

## Si despliega la aplicación

La guía de operaciones recoge en
[Notas de seguridad](docs/operaciones.md#notas-de-seguridad) lo que depende de
quien instala: los secretos, el modo de depuración, las sesiones, los proxies
de confianza, los límites de peticiones, las cabeceras de seguridad y las
cuentas.
