# SGC ISO 9001

[![CI](https://github.com/constant1n0/iso9001/actions/workflows/ci.yml/badge.svg)](https://github.com/constant1n0/iso9001/actions/workflows/ci.yml)
[![Licencia: GPL v3](https://img.shields.io/badge/licencia-GPL%20v3-blue.svg)](LICENSE)
![Python 3.11 y 3.14](https://img.shields.io/badge/python-3.11%20%7C%203.14-blue.svg)

[English](README.en.md)

**Sistema de gestión de la calidad para ISO 9001:2026, auditable de principio
a fin, en el que las personas y los agentes de IA trabajan sobre los mismos
registros.**

![Panel de control: auditorías, no conformidades abiertas, satisfacción media y los avisos que requieren atención](docs/img/dashboard.png)

Esta aplicación web de software libre reúne los registros de un sistema de
gestión de la calidad (SGC): no conformidades y acciones correctivas, control
de documentos, auditorías internas, riesgos, objetivos de la calidad, revisión
por la dirección, competencia del personal y el resto de registros de la
norma. Está pensada para empresas y organizaciones que implantan o mantienen
un SGC conforme a ISO 9001:2026 y necesitan demostrar ante un auditor quién
hizo cada cosa, cuándo y con qué resultado.

La interfaz está en español y la aplicación se instala en su propio servidor.

## Pruébelo en unos minutos

Solo necesita Docker con el complemento Compose.

```bash
git clone https://github.com/constant1n0/iso9001.git
cd iso9001
docker compose up -d --build --wait
docker compose exec web flask --app run.py seed-demo
```

La última orden carga una empresa ficticia, «Talleres Ejemplo, S.L.», y
muestra tres usuarios (`admin.demo`, `auditor.demo` y `operativo.demo`) con su
contraseña. Abra `http://localhost:8000` e inicie sesión. La primera vez, la
construcción de la imagen tarda unos minutos.

| Si quiere… | Haga esto |
|---|---|
| Empezar con sus propios datos | En una instalación nueva, sustituya la última orden por `docker compose exec web flask --app run.py create-admin` |
| Conocer los ajustes, dónde quedan los datos y cómo se actualiza | Lea [Instalación con Docker Compose](docs/operaciones.md#instalación-con-docker-compose) |
| Instalarlo sin Docker o ponerlo en producción con HTTPS | Siga la [guía de operaciones](docs/operaciones.md) |

Use `http://localhost:8000` tal cual: sin HTTPS, el navegador solo mantiene la
sesión en `localhost`.

## Qué resuelve

- **Trazabilidad lista para la auditoría.** Cada cambio pasa por una única
  capa de servicios que comprueba los permisos, valida los datos y escribe el
  registro de auditoría: quién, cuándo, por qué canal y los valores antes y
  después del cambio. Los usuarios se desactivan y los documentos se dan de
  baja; ninguno se elimina, y las revisiones sustituidas de un documento se
  conservan como evidencia.
- **Las reglas de la norma, aplicadas por el sistema.** Tres roles
  (Administrador, Auditor y Operativo) deciden qué puede consultar, crear,
  editar, eliminar o aprobar cada cuenta. Cada registro sigue sus estados: un
  documento se revisa, se aprueba y se publica; la eficacia de una acción
  correctiva se verifica; una revisión por la dirección se celebra y sus
  entradas quedan congeladas.
- **Agentes de IA bajo control.** Un administrador emite a cada agente un
  token de API revocable que actúa como un usuario concreto y solo puede
  reducir los permisos de su rol. Lo que registra un agente queda en el
  registro de auditoría con el nombre de ese usuario. Un agente nunca elimina,
  nunca escribe documentos y nunca gestiona tokens; verificar acciones
  correctivas, cerrar no conformidades, aprobar programas de auditoría,
  celebrar revisiones por la dirección y responder, cerrar, cancelar o reabrir
  reclamaciones solo se hace desde la web.
- **Evidencia en PDF y avisos por correo electrónico.** Informes en PDF de las
  no conformidades, las auditorías y sus programas, los objetivos de la
  calidad, las capacitaciones, las encuestas de satisfacción y las actas de la
  revisión por la dirección; un informe mensual de calidad que los
  administradores reciben el día 1 de cada mes, y avisos programados de
  auditorías próximas y de revisiones de documentos pendientes.
- **Con la identidad de su empresa.** El nombre, el logotipo y el servidor de
  correo saliente se configuran desde la web. El nombre y el logotipo aparecen
  en el menú y en los PDF, y los correos salen a nombre de la empresa.
- **Software libre, en su propio servidor.** Licencia GPL v3. Funciona con
  PostgreSQL, Redis, Celery y Gunicorn detrás de un proxy inverso, y la
  interfaz no carga recursos de terceros.

## Capturas

Son pantallas de la aplicación con los datos de ejemplo, sin retoques. Se
regeneran con [`tools/screenshots/`](tools/screenshots/README.md).

| No conformidades y acciones correctivas | Control de documentos |
|---|---|
| ![Acciones correctivas de una no conformidad: una verificada como eficaz y otra pendiente de verificar](docs/img/nonconformity.png) | ![Historial de revisiones de un documento, con autor, aprobador, fechas y resumen de cambios](docs/img/document-revisions.png) |
| **Riesgos y oportunidades** | **Matriz de competencias** |
| ![Mapa de calor de los riesgos por probabilidad e impacto, con la lista de riesgos debajo](docs/img/risk-heat-map.png) | ![Matriz de competencias por rol: cumplidas, caducadas, pendientes de evaluación y sin acreditar](docs/img/competence-matrix.png) |
| **Tendencias del panel de control** | **Registro de auditoría** |
| ![Gráficos del panel: no conformidades abiertas y cerradas, y satisfacción del cliente por mes](docs/img/dashboard-trends.png) | ![Registro de auditoría con fecha, usuario, canal, acción y registro de cada cambio](docs/img/audit-log.png) |
| **Datos de su empresa** | **Acta de la revisión por la dirección** |
| ![Pantalla de configuración con los datos de la empresa y su logotipo](docs/img/settings.png) | <img src="docs/img/management-review-minutes.png" alt="Primera página del acta en PDF de una revisión por la dirección" width="340"> |

## Módulos

El menú sigue los capítulos de la norma y cada módulo indica el apartado que
cubre.

| Capítulo de ISO 9001:2026 | Pantallas |
|---|---|
| **4 Contexto** | Cuestiones del contexto (4.1), Partes interesadas (4.2), Alcance del SGC (4.3), Procesos (4.4) |
| **5 Liderazgo** | Liderazgo (5.1), Política de la calidad (5.2), Roles y responsabilidades (5.3) |
| **6 Planificación** | Riesgos y Oportunidades (6.1), Objetivos de calidad (6.2), Cambios (6.3) |
| **7 Apoyo** | Recursos de capacitación (7.1), Infraestructura (7.1.3), Ambiente de los procesos (7.1.4), Equipos y calibraciones (7.1.5), Conocimientos y lecciones (7.1.6), Personas, Competencias requeridas, Matriz de competencias y Capacitaciones (7.2), Sensibilización y Confirmaciones de lectura (7.3), Plan de comunicación (7.4), Documentos (7.5) |
| **8 Operación** | Controles operacionales (8.1), Clientes y Pedidos y contratos (8.2), Diseño y desarrollo (8.3), Proveedores (8.4), Producción y servicio (8.5), Liberación (8.6) |
| **9 Evaluación del desempeño** | Indicadores de auditoría (9.1), Reclamaciones, Satisfacción, Metas de satisfacción y Análisis de satisfacción (9.1.2), Auditorías (9.2), Programas de auditoría (9.2.2), Revisión por la dirección (9.3) |
| **10 Mejora** | Mejoras (10.1), No conformidades (10.2) |
| **Administración** | Usuarios, Registro de auditoría y Configuración (datos de la empresa, logotipo y servidor de correo saliente) |
| **General** | Panel de control; Guía ISO 9001, que explica los capítulos 0 a 3 y enlaza cada apartado de los capítulos 4 a 10 con su pantalla; el perfil y los tokens de API de cada usuario, y la página pública de la política de la calidad |

La [guía de usuario](docs/guia-de-usuario.md) explica cada pantalla, los
permisos de cada rol y las reglas de cada módulo. El
[análisis de brechas](docs/analisis-brechas-iso-9001.md) recoge la cobertura
de cada apartado de la norma.

## Agentes de IA

El servidor MCP (`app/mcp_server/`) permite que los agentes de IA lean y
escriban en el SGC como un usuario, con las mismas reglas que la web. Su
configuración está documentada para Claude Code, Codex, Pi, OpenCode, OpenClaw
y Claude Desktop.

Los administradores emiten los tokens de API desde una línea de órdenes en el
servidor con `flask --app run.py create-api-token`, los enumeran con
`list-api-tokens` y los revocan con `revoke-api-token` (véase la
[guía de operaciones](docs/operaciones.md#tokens-de-api)). Con Docker Compose,
el servidor MCP se arranca con el perfil `mcp`. Su despliegue y la
configuración de cada cliente están en [`docs/mcp.md`](docs/mcp.md).

## Documentación

| Documento | Contenido |
|---|---|
| [Guía de usuario](docs/guia-de-usuario.md) | La guía principal: cada módulo, los roles, los flujos, los PDF y los correos |
| [User guide](docs/user-guide.md) | La traducción al inglés de la guía de usuario |
| [Guía de operaciones](docs/operaciones.md) | Instalación con Docker Compose y sin él, configuración, datos de ejemplo, PostgreSQL, Redis y Celery, Gunicorn, el proxy inverso y systemd, despliegue, copias de seguridad, monitorización, seguridad e integración continua |
| [Servidor MCP](docs/mcp.md) | Tokens, el servidor MCP y la configuración de los clientes de agentes de IA |
| [Análisis de brechas ISO 9001](docs/analisis-brechas-iso-9001.md) | La cobertura de cada apartado de la norma |
| [Capa de servicios](docs/architecture/services.md) | Arquitectura, matriz de permisos, reglas de estado y cómo escribir un adaptador (en inglés, para desarrolladores) |

## Contribuir

Las incidencias y las *pull requests* son bienvenidas. La
[guía de contribución](CONTRIBUTING.md) explica cómo preparar el entorno, cómo
está organizado el código y qué debe cumplir un cambio. Para comunicar una
vulnerabilidad, siga la [política de seguridad](SECURITY.md).

Quien participa en el proyecto se compromete a respetar su
[código de conducta](CODE_OF_CONDUCT.md).

## Licencia

GNU General Public License v3.0; véase [LICENSE](LICENSE).
