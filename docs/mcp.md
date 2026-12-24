# Servidor MCP

Los agentes de IA trabajan con el SGC a través de un servidor MCP que actúa
como un usuario real. Usa los mismos servicios, la misma política de permisos,
el mismo registro de auditoría y la misma atribución que la interfaz web, y
nunca puede eliminar.

## Contenido

- [Arquitectura](#arquitectura)
- [Módulos](#módulos)
- [Emisión de un token](#emisión-de-un-token)
- [Configuración del servidor](#configuración-del-servidor)
  - [Límites de peticiones](#límites-de-peticiones)
- [Enrutamiento con Traefik](#enrutamiento-con-traefik)
- [Configuración de los clientes](#configuración-de-los-clientes)
  - [Claude Code](#claude-code)
  - [Codex](#codex)
  - [Pi](#pi)
  - [OpenCode](#opencode)
  - [OpenClaw](#openclaw)
  - [Claude Desktop](#claude-desktop)
  - [stdio local (cualquier cliente que lance una orden)](#stdio-local-cualquier-cliente-que-lance-una-orden)
  - [Estado de la verificación](#estado-de-la-verificación)
- [Prueba de humo](#prueba-de-humo)

## Arquitectura

- `app/mcp_server/` es un adaptador sobre `app/services/` (véase la
  [capa de servicios](architecture/services.md), en inglés). El paquete no se
  llama `mcp` para no ocultar el SDK (`mcp==2.3.0`).
- Cinco herramientas genéricas, con el módulo como parámetro, y una lectura
  específica de análisis mantienen reducido el contexto del agente (seis herramientas):

  | Herramienta | Finalidad |
  |---|---|
  | `qms_modules` | Los módulos disponibles con sus campos, los valores admitidos, los filtros y lo que puede hacer quien llama |
  | `qms_list` | Una página acotada de un módulo, con los filtros que enumera `qms_modules` |
  | `qms_get` | Un registro por su `id` |
  | `qms_create` | Crea un registro |
  | `qms_update` | Sobrescribe los campos indicados de un registro |
  | `qms_satisfaction_analysis` | Calcula el análisis de satisfacción para un periodo inclusivo, sin guardar resultados |

  No existe ninguna herramienta de eliminación. Los registros nunca incluyen
  campos de contraseña ni de token.
- Cada llamada se ejecuta en su propio contexto de aplicación de Flask y en su
  propia sesión. Una escritura se confirma cuando el servicio termina; cualquier
  error la deshace. Los errores de dominio llegan al agente con su mensaje en
  español; los errores inesperados le llegan como un mensaje genérico y se
  registran en el servidor.
- Actúa el propietario del token, con los ámbitos del token y el canal `mcp`:
  `read` permite leer y `write` escribir, y el rol del propietario sigue
  aplicándose (un token de un usuario `OPERATIVO` no puede escribir en un
  registro que su rol solo consulta, como los procesos o los roles). Las filas de auditoría y `created_by` / `updated_by`
  registran al propietario.
- Transportes: Streamable HTTP sin estado en `/mcp` (respuestas JSON) para los
  clientes remotos, y stdio para un proceso local. La aplicación HTTP atiende
  la negociación `initialize` de las versiones 2025-06-18 y 2025-11-25 y las
  peticiones sin estado de la versión 2026-07-28.

## Módulos

`qms_modules` enumera los módulos: `controles_operacionales`, `ejecuciones_control`, `condiciones_ambiente`, `comprobaciones_ambiente`, `infraestructura`, `mantenimientos_infraestructura`, `customer_orders`, `customer_order_revisions`, `product_releases`, `release_verifications`, `post_delivery_activities`, `customer_property`, `property_incidents`, `production_changes`, `production_control_records`, `production_preservation_records`, `production_orders`, `design_changes`, `design_projects`, `design_stages`, `design_inputs`, `design_outputs`, `design_planned_controls`, `design_control_records`, `communication`, `communication_log`, `knowledge`, `equipos_medicion`, `comprobaciones_equipo`, `no_conformidades`, `auditorias`,
`programas_auditoria`, `hallazgos_auditoria`, `documentos`,
`capacitaciones`, `satisfaccion_clientes`, `metas_satisfaccion`, `partes_interesadas`, `stakeholder_requirements`, `mejoras`,
`roles_responsabilidades`, `recursos_capacitacion`, `procesos`,
`indicadores_auditoria`, `personas`, `competencias_requeridas`,
`competencias_acreditadas`, `acciones_correctivas`, `objetivos_calidad`,
`mediciones_objetivo`, `acciones_objetivo`, `revisiones_direccion`, `acciones_revision`,
`riesgos`, `oportunidades`, `acciones_riesgo`, `proveedores`,
`evaluaciones_proveedor`, `verificaciones_proveedor`, `cuestiones_contexto`, `alcances_sgc`,
`cambios_sgc`, `tareas_cambio`, `clientes`, `reclamaciones`, `confirmaciones_lectura`, `sensibilizacion`, `leadership_evidence` y `registro_auditoria`. Cada campo tiene un `type`, un indicador
`required`, los valores `allowed` de los enumerados y, cuando los indicadores
no bastan, una breve `note`.

**Liderazgo (5.1)**

`roles_responsabilidades` permite crear y editar `alta_direccion` (booleano real,
no `null`, texto ni 0/1; por defecto `false`), con los permisos habituales del módulo.
Las personas activas con algún rol marcado son alta dirección.

`leadership_evidence` permite **crear, consultar y listar**, nunca actualizar,
eliminar ni anular. Todos leen con ámbito `read`; administradores y auditores crean
con `write`. La anulación motivada es exclusiva del Administrador web.

| Campo | Regla |
|---|---|
| `date` | Obligatorio, YYYY-MM-DD no futura; fechas anteriores y repetidas permitidas |
| `person_id` | Obligatorio; persona activa con un rol de alta dirección al registrar, comprobado bajo bloqueo |
| `subclause` | Obligatorio; uno de `5.1.1 a`…`5.1.1 j`, `5.1.1 cultura` («Promover la cultura de la calidad y el comportamiento ético», sin letra), `5.1.2 a`…`5.1.2 c` |
| `description` | Texto no vacío obligatorio |
| `reference` | Documento/adjunto como referencia textual opcional; no carga archivos |
| `review_ids` | Lista opcional de ids existentes de `revisiones_direccion` |
| `communication_ids` | Lista opcional de ids existentes de `communication_log` |
| `objective_ids` | Lista opcional de ids existentes de `objetivos_calidad` |

Las citas no tienen límite de número: omitir o `[]` no cita nada; duplicados se
normalizan y los ids se devuelven ordenados. Se rechazan ids desconocidos, texto,
booleanos y `null` como listas sin guardar evidencia ni auditoría. Los vínculos
impiden borrar los registros citados. Lecturas incluyen `annulled` y `annulment`
(`null` o la decisión con `reason` y atribución), incluso tras anular. Cambios
posteriores de actividad o roles no invalidan ni reescriben evidencias existentes.
Filtros AND: `subclause` y `person_id`. Un `subclause` desconocido se ignora; un `person_id` sin evidencias devuelve una lista vacía, nunca todo el registro.

Ejemplo de `qms_create`:

```json
{"module":"leadership_evidence","data":{"date":"2020-01-02","person_id":1,"subclause":"5.1.1 a","description":"Seguimiento del desempeño del SGC","reference":"Acta L-1","review_ids":[1]}}
```

Pedidos y contratos (8.2): `customer_orders` crea y actualiza borradores con
`code` único, `customer_id`, `kind` (`order`, `contract`, `accepted_offer`),
`received_date` YYYY-MM-DD no futura y `requirements` obligatorios; opcionales
`customer_reference`, `delivery_requirements`, `post_delivery_requirements`,
`change_reason` y `communicated_to`. Devuelve `status` derivado (etiqueta española);
filtros `status` (`pending`, `accepted`, `rejected`, `cancelled`), `kind`, `customer_id`.
La identidad queda fija tras la primera revisión. Las escrituras de requisitos
se aplican a la última revisión sin revisar; omitir campos conserva su contenido.
Las listas opcionales `communication_ids` (registros realizados de `communication_log`)
y `complaint_ids` (`reclamaciones` del mismo cliente) sustituyen cada conjunto:
`[]` vacía, omitir conserva, duplicados se normalizan; ids desconocidos, booleanos,
texto o `null` se rechazan sin escrituras. Las lecturas devuelven ambos conjuntos
ordenados. Una actualización que solo envía estas listas se admite también tras
aceptar o rechazar, nunca tras cancelar; no cambia requisitos ni decisiones.
Las reclamaciones citadas no pueden cambiar a otro cliente ni eliminarse;
las comunicaciones realizadas son siempre inmutables.

`customer_order_revisions` consulta todo el historial y crea la siguiente revisión
solo tras revisar la anterior: `order_id`, `requirements`, `change_reason` y
`communicated_to` obligatorios desde la revisión 2; entrega y posventa opcionales.
Filtro `order_id`. Solo actualiza la última sin revisar; `order_id` nunca cambia.
Cada registro devuelve `number` y las columnas de revisión de requisitos, todas
de solo lectura: `check_a`…`check_e` (cumple/no cumple/no aplica), `note_a`…`note_e`,
`differences_resolved`, `undocumented`, `confirmation_date`, `confirmation_means`,
`result`, `reviewer_id` y `review_date`; son nulas antes de revisar.
Todos leen; administradores y auditores escriben con ámbito `write`. MCP nunca
revisa, cancela ni elimina, ni enviando columnas de decisión. Las revisiones
revisadas son inmutables. Solo la última aceptada compromete; abrir otra retira
ese compromiso hasta aceptarla. Aceptar exige cinco cumple/no aplica y diferencias
resueltas; la confirmación sin requisitos documentados exige fecha y medio.

Liberación (8.6): `product_releases` crea, consulta, lista y
actualiza **borradores**: `order_id` obligatorio (orden terminada, cita inmutable)
y `notes` opcional. Como máximo una liberación no rechazada por orden. Filtros AND:
`status` (`draft`, `released`, `rejected`), `order_id`, `customer_id` (de la orden).
Las lecturas incluyen `status` con etiqueta española (`borrador`, `liberada`,
`rechazada`) y estas columnas de solo lectura: `decision_date`, `decided_by_id`
(persona), `decided_by_user_id` (usuario), `decision_note` (motivo del rechazo),
`concession`, `concession_reason`, `concession_approver_id`,
`customer_approval_date` y `customer_approval_means`. En borrador son nulas;
las fechas se devuelven en formato YYYY-MM-DD y las decisiones siguen consultables.
`release_verifications` solo crea/consulta/lista, nunca actualiza: `release_id`
(borrador), `criterion`, `result` (`conforming`/`nonconforming`), `evidence` textual,
`person_id` activo al elegirlo y `date` YYYY-MM-DD no futura, sin límite inferior.
Filtro `release_id`. Todos leen; administradores y auditores crean con ámbito
`write`. Edición y borrado de verificaciones solo web mientras sea borrador;
borrado del borrador solo por administrador web. Nunca decide ni elimina por MCP.
La autorización y el rechazo son decisiones inmutables de un administrador web
con persona activa vinculada distinta del responsable de la orden. No existe
herramienta de transición MCP ni se aceptan columnas de decisión en create/update.
Los borradores decididos y sus verificaciones rechazan nuevas escrituras.
Ninguna escritura cambia la orden.

Posventa (PS5, 8.5.5): `post_delivery_activities` consulta/lista todo el historial,
crea y actualiza solo pendientes. Obligatorios: `description` (obligación), `kind`
(`warranty`, `maintenance`, `technical_support`, `recovery`, `complementary`, `other`),
`responsible_id` (persona activa al elegirla), `due_date` (YYYY-MM-DD). Opcionales:
`source` (fundamento), `customer_id`, `complaint_id`, `nonconformity_id`, `order_ids`
(conjunto sustitutorio; `[]` vacía, omitir conserva; nuevas órdenes no canceladas,
existentes conservadas). Filtros AND: `status` (`pending`, `completed`, `cancelled`),
`kind`, `customer_id`, `responsible_id`, `overdue` booleano. Las lecturas incluyen
`order_ids` y `overdue`: pendiente con fecha prevista estrictamente anterior a hoy.
Todos leen; administradores y auditores escriben con ámbito `write`. Realizar, anular
y eliminar son **solo web**, nunca MCP; campos terminales de solo lectura. No modifica
órdenes ni libera producto. Las citas RESTRICT conservan los registros existentes.

Propiedad de terceros (PS4, 8.5.3): `customer_property` permite consultar, listar,
crear y actualizar custodia: `customer_id` o `provider_id` (exactamente uno),
`identification`, `description`, `received_date` no futura, `responsible_id` activo
al seleccionarlo, `location`, `condition`; opcionales `reference` y `order_ids`
(conjunto sustitutorio; nuevas órdenes no canceladas, existentes conservadas).
Filtros: `owner_type` (`customer`/`provider`), `status` (`custody`/`returned`/`disposed`),
`customer_id`, `provider_id`. Devolución, baja y borrado son **solo web**; los campos
terminales no se escriben por MCP. Los estados terminales son de solo lectura.
`property_incidents` solo crea/consulta/lista: `item_id`, `date` no futura, `kind`
(`loss`/`damage`/`unsuitable`/`other`), `description`, `owner_notified` obligatoriamente
`true`, `notification_date` igual o posterior a `date` y no futura, `notification_means`;
opcionales `complaint_id`, `nonconformity_id`. Filtro `item_id`. Incidencias inmutables,
también admitidas tras devolución/baja. Todos leen; administradores y auditores escriben.
No hay liberación de producto ni herramientas de borrado.

Producción y servicio (8.5.1/8.5.2, PS1): `production_orders` permite consultar,
listar, crear y actualizar. Obligatorios: `code` (único, hasta 50 caracteres),
`kind` (`production` o `service`), `title` y `process_id`. Opcionales: `customer_id`,
`customer_order_id` (pedido de `customer_orders` aceptado al crear una nueva cita;
si la orden tiene cliente, debe coincidir), `design_output_id` (versión exacta aprobada),
`lot`, `owner_id` (persona activa al
vincularla), `planned_start` y `planned_end` (YYYY-MM-DD, fin ≥ inicio).
`revision_ids`, `equipment_ids` y `person_ids` sustituyen los conjuntos; `[]` vacía,
omitir conserva. Nuevos vínculos: revisiones legibles aprobadas/vigentes, equipos
aptos y personas activas. Se conservan los vínculos anteriores; las lecturas solo
exponen identificadores de revisión, nunca datos documentales restringidos.
Filtros: `state` (`planned`, `in_progress`, `finished`, `cancelled`), `kind`,
`process_id`, `customer_id`, `lot` (fragmento literal, sin distinguir mayúsculas;
`%`, `_` y `\` no son comodines). Todos leen; administradores y
auditores escriben. MCP nunca elimina ni cambia estados; las órdenes terminadas o
canceladas son de solo lectura. Terminar trabajo NO autoriza la entrega (8.6).
`customer_order_id` se devuelve también en lectura; `null` quita la cita y omitirla
la conserva. Una cita existente sobrevive a cambios de estado del pedido, incluida
la cancelación, sin permitir nuevas citas a pedidos no aceptados. El pedido citado
queda protegido del borrado.

Registros de producción (PS2): `production_control_records` y
`production_preservation_records` permiten crear, consultar y listar, nunca actualizar
ni eliminar. Todos leen; administradores y auditores crean con ámbito `write`.
Ambos requieren `order_id`, `date` (YYYY-MM-DD, no futura), `responsible_id` (persona
activa al elegirla), `description` y `result` (`conforming`/`nonconforming`).
`nonconformity_id` es opcional, cita una NC existente y no la modifica.

- Control: requiere `kind` (`inspection`, `measurement`, `conditions`, `other`) y
  `evidence` textual; opcionales `equipment_id` y `actions`. Un resultado
  `nonconforming` requiere NC o acciones. El equipo debe estar apto en la fecha:
  última comprobación en esa fecha o anterior (desempate por id), vencimiento inclusivo
  y retirada actual. Solo órdenes `in_progress`.
- Preservación: requiere `aspect` (`identification`, `handling`, `packaging`,
  `storage`, `transport`, `protection`, `other`); permite `in_progress` o `finished`.
  La NC es opcional incluso con resultado no conforme.
- Filtros AND: `order_id`, `kind` o `aspect` según el módulo y `result`.
  Orden: fecha descendente, luego id descendente. Repeticiones y fechas anteriores
  permitidas. Canceladas, siempre de solo lectura. Sin adjuntos, cambios ni borrados.
  Terminar no exige registros y nunca equivale a liberar (8.6).

Cambios de producción (PS3, 8.5.6): `production_changes` permite consultar y
listar **todo el historial**, incluidas las decisiones autorizadas y rechazadas;
solo crea y actualiza **propuestas**. Todos leen con ámbito `read`;
administradores y auditores escriben con `write`. Obligatorios: `reason`,
`description`, `actions` no vacíos y `order_ids` (lista no vacía de enteros,
normalizada, de órdenes no canceladas; se admiten terminadas). Sustituir la lista
reemplaza las órdenes; omitirla conserva. Opcionales: `review` (obligatoria antes
de autorizar desde la web), `design_change_id` (cambio del diseño autorizado) y
`qms_change_id` (cambio del SGC en cualquier estado); `null` quita las citas.
Filtros AND: `order_id`, `state` (`proposed`, `authorized`, `rejected`); orden por
id descendente. `qms_list` admite los tres estados y `qms_get` también devuelve
las decisiones por id. Las lecturas incluyen `order_ids`.
No acepta estado ni datos de autorización/rechazo. Solo un administrador web con
persona distinta de todos los responsables decide. Ningún cambio se elimina;
las decisiones son inmutables y las citas RESTRICT. No bloquea órdenes ni libera.

Diseño y desarrollo (8.3.1–8.3.6):

- `design_projects`: obligatorios `title` (hasta 200 caracteres), `description`
  (producto o servicio que se diseña) y `owner_id` (persona existente de
  `personas`, activa al elegirla o cambiarla). Opcionales: `customer_id`
  (`clientes`, `null` quita el vínculo), `process_ids` (lista de enteros de
  `procesos`; sustituye el conjunto, `[]` lo vacía, omitirlo lo conserva),
  `planned_start` y `planned_end` (YYYY-MM-DD; fin no anterior al inicio),
  `stakeholder_ids` (lista de enteros de `partes_interesadas` que participan en
  el proyecto, 8.3.2; sustituye el conjunto, `[]` lo vacía, omitirlo lo conserva;
  un id desconocido se rechaza con `El campo «stakeholder_ids» no corresponde a
  ninguna parte interesada.` y no se guarda nada) y `stakeholder_participation`
  (texto único sobre cómo participan, `null` lo quita). Ambos cambian mientras
  el proyecto está en `borrador`, `planificado` o `en_curso`; un proyecto
  completado o cancelado los conserva de solo lectura. `starter_stages` es booleano, solo de creación: si es `true`, crea siete
  etapas editables con el responsable del proyecto; si se omite, no crea ninguna.
- Lecturas devuelven `process_ids`, `stakeholder_ids`, `stakeholder_participation`,
  `state` y `cancellation_reason`. `state`
  es de solo lectura y empieza en `borrador`. Filtros: `state` (`borrador`,
  `planificado`, `en_curso`, `completado`, `cancelado`), `owner_id`, `customer_id`.
  La etiqueta devuelta para `en_curso` es `en curso`. Planificar, iniciar y
  cancelar y completar son exclusivamente web. Las lecturas incluyen
  `completed_at` y `completed_by_id` (persona que aprobó el cierre).
- `design_stages`: obligatorios `project_id`, `name` (hasta 200 caracteres) y
  `owner_id` (persona activa al elegirla). Opcionales: `planned_date`,
  `position` (entero desde 1; omitirlo añade al final), `done` (booleano,
  inicialmente falso) y `done_date` (YYYY-MM-DD, obligatoria exactamente cuando
  `done` es verdadero y nunca futura). Filtro: `project_id`. Orden por proyecto
  y posición. Una etapa nunca cambia de proyecto; una finalizada es de solo
  lectura. No se pueden desplazar etapas finalizadas con otra operación de orden.
- Todos los roles leen con ámbito `read`; Administrador y Auditor crean y
  actualizan con ámbito `write`. Responsables existentes inactivos se conservan.
  Proyectos cancelados o completados no admiten escrituras. Los completados
  rechazan incluso envíos sin cambios. Los demás no-ops admitidos no añaden
  auditoría; los rechazos no cambian nada. Las listas de procesos se
  auditan en el proyecto y las citas quedan protegidas por RESTRICT.
- Ningún token elimina ni ejecuta transiciones, ni siquiera enviando `state`,
  `target` o `cancellation_reason` a `qms_update`: son campos no permitidos.
  Las aprobaciones de salidas, autorizaciones/rechazos y aplicaciones de cambios,
  así como el cierre del proyecto, nunca se ejecutan por MCP.
  La aplicabilidad de 8.3 sigue siendo la del alcance aprobado, nunca la decide
  la creación de un proyecto.

- `design_inputs` (8.3.3): obligatorios `project_id`, `kind` y `text` no vacío.
  `kind`: `functional_performance` (funcional o de desempeño), `legal_regulatory`
  (legal o reglamentario), `prior_knowledge` (conocimiento previo),
  `failure_consequences` (consecuencias de fallo), `other` (otro).
- `design_outputs` (8.3.5): obligatorios `project_id`, `kind`, `text` y
  `acceptance_criteria` no vacíos. `kind`: `specification` (especificación),
  `drawing` (plano o dibujo), `procedure_instruction` (procedimiento o instrucción),
  `prototype_sample` (prototipo o muestra), `software`,
  `intended_use_information` (información para el uso previsto, que pasa por
  versiones, criterios de aceptación y aprobación como los demás tipos), `other`
  (otro). Las lecturas devuelven la etiqueta en español.
- Ambos módulos admiten `revision_id` opcional: identificador de una revisión
  exacta de documento controlado, no del documento. Una nueva cita exige una
  revisión legible por el actor y en estado `aprobado` o `vigente`; se rechazan
  borradores, revisiones en revisión, desconocidas o inaccesibles. Una cita ya
  guardada se conserva aunque después quede obsoleta; `null` la quita. Las
  lecturas exponen solo el identificador, nunca contenido, título ni código de
  la revisión (convención de los vínculos de `knowledge`). FK RESTRICT protege
  las citas contra borrado. El control documental solo descarta borradores,
  que aquí no se pueden citar.
- Filtros de entradas y salidas: `project_id` y `kind` (nombre del miembro).
  Orden por proyecto e identificador; los registros devuelven las etiquetas
  españolas de `kind`. El proyecto de un elemento nunca cambia. Todos los roles
  leen con ámbito `read`; Administrador y Auditor escriben con ámbito `write`.
  No hay eliminación MCP, aprobación ni aplicación de cambios. Las salidas
  devuelven `version` (desde 1), `lineage_id` (id de la primera salida),
  `approval_state` (`borrador` o `aprobada`), `approved_at` y `approved_by_id`
  (persona, no usuario). Cada versión es una fila con id propio; las listas
  incluyen el historial aprobado. La creación abre versión 1 borrador; una
  versión aprobada rechaza cualquier `qms_update`, incluso vacío o idéntico.
  Cambiarla requiere un cambio autorizado aplicado desde la web, que abre
  nuevos borradores. Las entradas no tienen versiones. Los proyectos cancelados
  o completados son de solo lectura.

Ejemplo de `qms_create` (la persona activa 1 debe existir):

```json
{"module": "design_projects", "data": {"title": "Nuevo envase", "description": "Envase reciclable", "owner_id": 1, "starter_stages": true}}
```

Ejemplo de salida para un proyecto 1 existente:

```json
{"module": "design_outputs", "data": {"project_id": 1, "kind": "specification", "text": "Especificación del envase", "acceptance_criteria": "Capacidad de 500 ml ± 5 ml"}}
```

Cambios del diseño (DD4, 8.3.6):

- `design_changes` admite `qms_get`, `qms_list` y `qms_create`; **no admite
  `qms_update`**, ni siquiera vacío. Todos los roles leen; Administrador y
  Auditor proponen con ámbito `write`.
- Obligatorios: `project_id`, `reason`, `impact`, `actions` (textos no vacíos)
  y `output_ids` (lista no vacía de enteros). Cada salida afectada debe ser una
  versión actual aprobada del mismo proyecto. Se normalizan ids repetidos.
- Opcional: `review`, texto de revisión. Puede quedar pendiente al proponer;
  la autorización web exige una revisión no vacía. El estado inicial siempre
  es `proposed`; no se aceptan estado ni datos de autorización enviados.
- Lecturas: `output_ids`, `state` (etiquetas `propuesto`, `autorizado`,
  `rechazado`), `authorized_by_id`, `authorized_at`, `rejection_reason` y
  `applied` (booleano derivado de las nuevas versiones). Filtros combinables:
  `project_id`, `state` (`proposed`, `authorized`, `rejected`); orden por proyecto e id.
- Autorizar/rechazar exige Administrador web con persona vinculada distinta del
  responsable. Rechazar exige motivo. Las decisiones son inmutables. Aplicar
  solo se ofrece en la web a Administrador/Auditor, una vez y para todas las
  salidas, copiando su contenido a nuevos borradores sin tocar las anteriores.
- Completar exige proyecto en curso, al menos una salida, todas las versiones
  actuales aprobadas, controles planificados resueltos, ningún cambio propuesto y
  ningún cambio autorizado sin aplicar. La aprobación final
  requiere el mismo Administrador independiente; no hay reapertura.

Ejemplo de propuesta (la versión de salida 1 debe ser actual y estar aprobada):

```json
{"module": "design_changes", "data": {"project_id": 1, "reason": "Nuevo requisito", "impact": "Cambia la tolerancia", "review": "Evaluado el riesgo", "actions": "Actualizar el plano", "output_ids": [1]}}
```

Los indicadores `permissions` de `qms_modules` expresan permisos por rol y recurso;
las restricciones específicas de cada operación figuran en estas notas y siempre
se comprueban en el servicio (por ejemplo, los cambios no admiten actualización MCP).

Controles del diseño (DD3, 8.3.2/8.3.4):

- `design_planned_controls`: obligatorios `project_id`, `kind`, `description`
  (propósito no vacío) y `responsible_id` (persona activa al elegirla).
  `kind`: `review` (revisión), `verification` (verificación), `validation`
  (validación). Opcionales: `stage_id` del mismo proyecto y `planned_date`
  (YYYY-MM-DD). Los planes se crean y editan en `borrador`, `planificado`
  y `en_curso`, solo mientras no estén resueltos.
- `qms_update` permite retirar un plan pendiente con `{"withdrawn": true,
  "withdrawal_reason": "Motivo de la omisión"}`. El motivo no puede estar
  vacío. No se borran planes ni se reactivan planes resueltos. Los planes
  citados por registros no pueden cambiar de tipo ni de proyecto.
- Las lecturas añaden `resolved`, booleano calculado: retirada justificada o
  al menos un registro vinculado `conforming` o `conforming_with_observations`.
  Un resultado `nonconforming` no resuelve; uno posterior tampoco anula una
  resolución previa. No se escribe `resolved`, ni se aprueba o completa el
  proyecto. Filtros: `project_id`, `kind`; orden por proyecto e id.
- `design_control_records`: admite `qms_get`, `qms_list` y `qms_create`.
  `qms_update` se rechaza por inmutabilidad incluso sin cambios, igual que
  `communication_log`; no hay herramienta de borrado.
- Obligatorios: `project_id` en estado `planificado` o `en_curso`, `kind`
  (mismo enumerado del plan), `date` (YYYY-MM-DD, nunca futura),
  `responsible_id` (persona activa), `result` y `evidence` no vacía (texto o
  referencia, no fichero). `result`: `conforming` (conforme),
  `conforming_with_observations` (conforme con observaciones), `nonconforming`
  (no conforme). `actions` es obligatorio salvo con `conforming`.
- Opcionales: `stage_id` del mismo proyecto, `planned_control_id` de un plan
  del mismo proyecto y tipo. Se admiten repeticiones por tipo/fecha/plan y
  registros antiguos añadidos después. Filtros combinables: `project_id`,
  `kind`, `result`; orden por fecha e id descendentes.
- Todos los roles leen con ámbito `read`; Administrador y Auditor escriben
  con ámbito `write`. Los proyectos cancelados/completados son de solo
  lectura. Las personas ya citadas por planes se conservan aunque se
  desactiven; las nuevas elecciones exigen personas activas. Personas,
  etapas, planes y proyectos citados están protegidos por RESTRICT.
  Cada escritura conserva atribución y auditoría; los no-ops de planes y
  los rechazos no cambian datos ni auditoría.

Ejemplo de `qms_create` (proyecto 1 planificado/en curso y persona 1 activa):

```json
{"module": "design_control_records", "data": {"project_id": 1, "kind": "verification", "date": "2020-01-01", "responsible_id": 1, "result": "conforming", "evidence": "Informe de ensayo E-1"}}
```

Plan y registro de comunicación (7.4):

- `communication` registra el plan, no comunicaciones realizadas. La aplicación
  no envía correos ni programa tareas. `communication_log` registra cada
  comunicación realizada con evidencia; tener el plan no la da por hecha.
- Obligatorios: `title` (asunto, hasta 200 caracteres), `content` (contenido o
  propósito), `scope` (`interna`, `externa`, `ambas`), `channel` (`correo`,
  `reunion`, `telefono`, `tablon_intranet`, `web`, `otro`), `owner_id` (persona
  de `personas`, activa al elegirla o cambiarla), `frequency` (frecuencia o
  desencadenante en texto) y `next_date` (YYYY-MM-DD).
- Opcionales: `channel_detail`, `audience_text`, `retired` (booleano, falso por
  defecto), `contingency` (booleano, falso por defecto: marca el plan como «Plan
  de contingencia», 8.2.1 e; se puede activar y desactivar al crear y al
  actualizar, y un valor que no sea booleano se rechaza sin guardar nada) y las listas de enteros `stakeholder_ids` (`partes_interesadas`),
  `customer_ids` (`clientes`), `provider_ids` (`proveedores`), `person_ids`
  (`personas`). Debe quedar al menos un vínculo o `audience_text` no vacío.
  Cada lista sustituye su conjunto; `[]` lo vacía, omitirla lo conserva,
  duplicados se ignoran y `null`, ids desconocidos o no enteros se rechazan.
- Nuevas personas deben estar activas y nuevos proveedores no bloqueados.
  Los vínculos existentes y el responsable se conservan aunque cambie su estado.
  Partes interesadas y clientes no tienen estado activo. Los destinatarios y el
  responsable citados están protegidos por claves foráneas RESTRICT; retirarlo
  conserva esa protección. Las selecciones se auditan en el plan.
- Todos los roles leen con ámbito `read`; Administrador y Auditor crean y
  actualizan con ámbito `write`. Una actualización parcial valida el resultado
  completo. Guardar sin cambios no audita; un rechazo no modifica nada. MCP
  nunca elimina. Retira una entrada con `{"retired": true}`.
- Filtros: `scope`, `channel`, `overdue`, `contingency` y `retired`. Las listas ocultan las
  retiradas por defecto; `{"retired": true}` muestra solo retiradas.
  `{"contingency": true}` muestra solo los planes de contingencia y
  `{"contingency": false}` los demás; sin el filtro se listan todos. Los
  enumerados se devuelven como etiquetas en español (por ejemplo `"reunión"`),
  pero los filtros y escrituras usan los nombres anteriores. Los registros
  incluyen `contingency`, añaden las cuatro listas de ids ordenadas y `overdue`: no retirada y
  `next_date` anterior a hoy (`APP_TIMEZONE`). La fecha vale durante todo ese
  día y nunca se recalcula automáticamente. `latest_date` devuelve la fecha
  de la última comunicación registrada, o `null` si no hay ninguna.

`communication_log` admite `qms_create`, `qms_get` y `qms_list`; `qms_update`
se rechaza por inmutabilidad, incluso sin cambios, igual que las comprobaciones
de equipos. No hay herramienta de eliminación.

- Obligatorios: `plan_id` (entrada existente de `communication`, no retirada),
  `date` (YYYY-MM-DD, nunca futura ni anterior a la última registrada de esa
  entrada; se admite el mismo día), `communicator_id` (persona existente y
  activa de `personas`), `channel` (el mismo enumerado del plan), `evidence`
  (texto no vacío: acta, correo o lista de asistencia) y `next_date` (YYYY-MM-DD,
  estrictamente posterior a `date`).
- Opcionales: `channel_detail`, `audience_text` (destinatarios reales, texto
  libre), `summary`, `policy_revision_id` y `stakeholder_ids`. MCP no copia
  valores del plan: indica los datos reales.
- `policy_revision_id` es el id entero de una revisión exacta de categoría
  `POLITICA_CALIDAD` (o `null`/omitido sin cita). Debe haber estado vigente en
  `date`: `effective_from ≤ date < obsolete_from`, sin límite superior si no
  tiene fecha de obsolescencia. Se incluyen la entrada en vigor y se excluyen
  la obsolescencia o retirada. Se rechazan otras categorías, borradores,
  revisiones en revisión/aprobadas y fechas fuera del intervalo, incluso si
  la revisión es la actual. Una revisión sin fecha de entrada en vigor no es
  válida. Una revisión obsoleta sí es válida para una fecha histórica de vigencia.
- `stakeholder_ids` nombra los destinatarios reales del registro 4.2
  (`partes_interesadas`), independientemente de los del plan. Se omite o usa
  `[]` para ninguno; duplicados se ignoran y la respuesta devuelve ids únicos
  ordenados. Se rechazan `null`, ids desconocidos y valores no enteros, como
  en los destinatarios del plan. Ambos campos se fijan solo al crear y se
  incluyen en la auditoría; revisiones y partes citadas tienen FK RESTRICT.
  La ficha web de la política lista sus difusiones y cada parte interesada
  ve las que citan una revisión y la nombran como destinataria.
- `next_date` actualiza la próxima fecha del plan y queda también en la
  evidencia. El cambio del plan y la creación se auditan y confirman juntos;
  no se recalcula por frecuencia. Un rechazo no cambia datos ni auditoría.
- Todos los roles leen con ámbito `read`; Administrador y Auditor registran
  con ámbito `write`. Filtros combinables: `plan_id`, `communicator_id`,
  `date_from` y `date_to` (ambas fechas incluidas). Orden: fecha e id descendentes.
- Una entrada retirada conserva su historial; no admite nuevos registros.
  Una entrada con registros y las personas citadas no se pueden eliminar.
  No hay edición ni borrado de evidencia: registra una nueva para rectificarla.

Ejemplo de `qms_create` del registro (el plan 1 y la persona activa 1 deben existir):

```json
{"module": "communication_log", "data": {"plan_id": 1, "date": "2020-01-02", "communicator_id": 1, "channel": "reunion", "audience_text": "Personal del taller", "evidence": "Acta M-1", "next_date": "2020-07-19"}}
```

Para difundir la política, crea o reutiliza un plan `scope: "externa"` con
`title: "política de la calidad"`. Ejemplo del registro con cita y destinatarios
(la revisión 3 debe haber estado vigente el 02/01/2020 y la parte 2 debe existir):

```json
{"module": "communication_log", "data": {"plan_id": 1, "date": "2020-01-02", "communicator_id": 1, "channel": "correo", "policy_revision_id": 3, "stakeholder_ids": [2], "evidence": "Correo de difusión P-1", "next_date": "2020-07-19"}}
```

MCP no publica ni modifica revisiones de documentos; utiliza el id de la revisión
controlada existente. La cita no activa la publicación pública ni envía nada.

Ejemplo de `qms_create` del plan (la persona 1 debe existir y estar activa):

```json
{"module": "communication", "data": {"title": "Resultados de calidad", "content": "Explicar los resultados del mes", "scope": "interna", "channel": "reunion", "owner_id": 1, "frequency": "Mensual", "next_date": "2026-12-01", "audience_text": "Todo el personal"}}
```

Conocimientos y lecciones (7.1.6):

- `knowledge`: obligatorios `kind` (`conocimiento` o `leccion`), `title`
  (hasta 200 caracteres), `summary` (texto con contenido) y `owner_id`
  (persona existente de `personas`, activa al elegirla o cambiarla).
  `source` es el origen en texto libre opcional; `next_review_date` es una
  fecha opcional YYYY-MM-DD, y `retired` es booleano, falso por defecto.
- Todos los roles leen con ámbito `read`; Administrador y Auditor crean y
  actualizan con ámbito `write`. `qms_update` admite ediciones parciales,
  incluida la retirada con `{"retired": true}`; guardar sin cambios no audita.
  No hay herramienta de borrado.
- Filtros: `kind`, `overdue` (booleano) y `retired` (booleano). Por defecto
  oculta los retirados; `{"retired": true}` devuelve solo los retirados.
  Los registros devuelven el tipo como etiqueta en español y añaden `overdue`:
  verdadero solo si no está retirado y su próxima revisión es anterior a hoy.
  La fecha sigue válida todo ese día; sin fecha o retirado, nunca vence.
- Si se desactiva al responsable, se puede conservar; cambiarlo exige una
  persona activa. Una persona citada como responsable no puede eliminarse.
  También se protegen las personas expertas citadas; `source` no es un vínculo.
- Listas opcionales de enteros (también se devuelven en lectura): `process_ids`
  cita `procesos`, `document_ids` cita `documentos`, `expert_ids` cita `personas`,
  `training_ids` cita `capacitaciones` y `requirement_ids` cita
  `competencias_requeridas`. Cada lista sustituye el conjunto anterior; `[]`
  lo vacía. Omitirla conserva lo anterior; los duplicados se ignoran y las
  lecturas devuelven ids ordenados. `null`, valores no enteros e ids desconocidos
  se rechazan sin cambiar datos ni auditoría.
- Nuevos expertos deben estar activos y nuevos documentos no deben estar dados
  de baja (no se exige una revisión publicada). Los vínculos existentes se
  conservan aunque se desactive la persona o se retire el documento. Vincular
  un registro no lo modifica, no crea otros registros y no concede acceso a
  su contenido protegido. La retirada del conocimiento conserva sus vínculos.
- Procedencia tipada opcional: indica **como máximo uno** de
  `no_conformidad_id` (`no_conformidades`), `hallazgo_id` (`hallazgos_auditoria`),
  `mejora_id` (`mejoras`) y `accion_revision_id` (`acciones_revision`). Son
  enteros de registros existentes. Para cambiarlo, envía `null` para el vínculo
  anterior en la misma actualización. Se admite en ambos tipos de conocimiento;
  no restringe el tipo de acción de revisión. No hay un id polimórfico ni un
  campo separado de tipo de origen: la columna elegida determina el tipo.
- Estas selecciones siguen los mismos permisos de creación y edición, y sus
  cambios se auditan en el conocimiento. Las claves foráneas RESTRICT protegen
  todos los registros citados, incluso si el conocimiento está retirado.

Ejemplo de `qms_create`:

```json
{"module": "knowledge", "data": {"kind": "leccion", "title": "Ajuste del útil", "summary": "Conserva la muestra de referencia antes de ajustar el útil.", "source": "Experiencia del taller", "owner_id": 1}}
```

Ejemplo de `qms_update` (los registros citados deben existir):

```json
{"module": "knowledge", "id": 1, "data": {"process_ids": [2, 3], "document_ids": [4], "expert_ids": [5], "training_ids": [6], "requirement_ids": [7], "no_conformidad_id": 8}}
```

Infraestructura y mantenimiento (7.1.3):

- `infraestructura`: obligatorios `codigo` único (máximo 50 caracteres), `nombre`,
  `tipo` (`edificio`, `equipo_proceso`, `hardware_software`, `transporte`, `tic`),
  `frecuencia` en texto libre y `fecha_proxima` (YYYY-MM-DD). Opcionales
  `responsable_id` (persona activa al elegirla; vínculo histórico retenido),
  `ubicacion`, `retirado` y `procesos` (lista de identificadores existentes que
  sustituye el conjunto; `[]` lo vacía). No altera `ProcesoOperacion.recursos`.
  Filtros `codigo`, `tipo`, `retirado` y `proceso_id`. Devuelve `procesos`
  ordenados sin duplicados y `vencido` (no retirado, próxima fecha anterior a hoy).
- `mantenimientos_infraestructura`: obligatorios `elemento_id`, `fecha`, `tipo`
  (`preventivo`/`correctivo`), `resultado` (`conforme`/`no_conforme`),
  `realizado_por`, `evidencia` textual y `fecha_proxima` explícita posterior a
  `fecha`. No admite fechas futuras ni anteriores a la última intervención;
  sí varias el mismo día, ordenadas por identificador. Los elementos retirados
  rechazan nuevas intervenciones. `no_conforme` exige `acciones` no vacías,
  incluso con `no_conformidad_id`: cita opcional de una NC existente elegida
  manualmente, sin crear nada automáticamente. Filtros `elemento_id` y `resultado`.
- La próxima fecha se aplica al elemento en la misma transacción y se auditan
  ambos; no se calcula a partir de la frecuencia ni se envían notificaciones.
  Administrador y Auditor escriben; todos consultan. `qms_update` rechaza el
  historial con un error de inmutabilidad sin cambiar datos ni auditoría.
  No hay borrado MCP. Web permite borrar solo elementos sin historial; los
  demás se retiran. Las citas a personas, procesos y NC tienen FK RESTRICT.
- Como en los demás módulos MCP, los filtros se validan contra `qms_modules`;
  los selectores web ignoran valores desconocidos.

```json
{"module": "mantenimientos_infraestructura", "data": {"elemento_id": 1, "fecha": "2020-01-01", "tipo": "preventivo", "resultado": "conforme", "realizado_por": "Servicio técnico", "evidencia": "Parte M-1", "fecha_proxima": "2020-07-01"}}
```

Ambiente de los procesos (7.1.4):

- `condiciones_ambiente`: obligatorios `proceso_id` (exactamente un proceso
  existente de `procesos`), `factor` (`fisico`, `social`, `psicologico`),
  `descripcion`, `criterio` de aceptación, `frecuencia` libre y `fecha_proxima`
  (YYYY-MM-DD). Opcionales `responsable_id` (persona activa al elegirla;
  vínculo histórico retenido, `null` lo quita) y `retirado` (falso por defecto).
  `qms_update` admite cambios parciales y retirada; un envío idéntico no audita.
  No modifica el texto de recursos del proceso.
- Filtros combinables: `proceso_id`, `factor`, `retirado` y `vencida` booleanos.
  Por defecto se consultan todas las condiciones, incluidas las retiradas.
  Las lecturas devuelven etiquetas españolas de factor y `vencida`: no retirada
  con próxima fecha estrictamente anterior a hoy. La fecha vale durante todo ese día.
- `comprobaciones_ambiente` solo crea, consulta y lista: `condicion_id`, `fecha`
  no futura ni anterior a la última comprobación, `resultado` (`conforme` o
  `no_conforme`), `realizado_por`, `evidencia` textual o referencia y `fecha_proxima`
  explícita posterior a `fecha`, todos obligatorios. `no_conforme` exige `acciones`
  no vacías. No acepta cita de NC. Se permiten varias comprobaciones el mismo día.
  Filtros `condicion_id` y `resultado`; orden por fecha e id descendentes.
- La nueva próxima fecha se aplica a la condición en la misma transacción auditada;
  no se calcula ni genera notificaciones. Retiradas no admiten nuevas comprobaciones.
  El historial es inmutable: `qms_update` se rechaza incluso vacío, sin cambiar datos
  ni auditoría; no hay borrado MCP. Solo se eliminan condiciones sin historial en la web.
  Los procesos y las personas citados se conservan por FK RESTRICT.
- Todos leen con ámbito `read`; Administrador y Auditor escriben con `write`.
  Los filtros MCP siguen la validación de `qms_modules`, como los demás módulos;
  los selectores web ignoran valores desconocidos.

Ejemplo de comprobación (la condición 1 debe existir y estar en uso):

```json
{"module": "comprobaciones_ambiente", "data": {"condicion_id": 1, "fecha": "2020-01-01", "resultado": "conforme", "realizado_por": "Ana", "evidencia": "Lectura de temperatura: 21 °C", "fecha_proxima": "2020-02-01"}}
```

Controles operacionales (8.1):

- `controles_operacionales`: obligatorios `proceso_id` (exactamente un proceso
  existente de `procesos`), `descripcion` (qué se controla), `criterio` de
  aceptación propio, `frecuencia` libre, `registro_esperado` libre y
  `fecha_proxima` (YYYY-MM-DD). Opcionales `responsable_id` (persona activa al
  elegirla; vínculo histórico retenido, `null` lo quita) y `retirado` (falso
  por defecto). Los criterios del proceso siguen en `procesos`, sin cambios;
  los formularios y fichas web los muestran como referencia de solo consulta.
  `qms_update` admite cambios parciales y retirada; un envío idéntico no audita.
- Filtros combinables: `proceso_id`, `retirado` y `vencida` booleanos. Por defecto
  se consultan todos, incluidos los retirados. Devuelve `vencida`: no retirado
  con próxima fecha estrictamente anterior a hoy; la fecha vale durante todo ese día.
- `ejecuciones_control` solo crea, consulta y lista: obligatorios `control_id`,
  `fecha` no futura ni anterior a la última ejecución, `resultado` (`conforme`
  o `no_conforme`), `realizado_por`, `evidencia` textual o referencia y
  `fecha_proxima` explícita posterior a `fecha`. `no_conforme` exige `acciones`
  no vacías. `no_conformidad_id` es una cita opcional y manual a una NC existente,
  bloqueada durante el registro; no se crea ni modifica ninguna NC automáticamente.
  Se permiten varias ejecuciones el mismo día. Filtros `control_id` y `resultado`;
  orden por fecha e id descendentes; las lecturas devuelven etiquetas españolas.
- La próxima fecha se aplica al control en la misma transacción auditada; no se
  calcula ni genera notificaciones. Los retirados no admiten nuevas ejecuciones.
  El historial es inmutable: `qms_update` se rechaza incluso vacío, sin cambiar
  datos ni auditoría; no hay borrado MCP. Solo se eliminan controles sin historial
  en la web. FK RESTRICT conserva los procesos, personas responsables y NC citados.
- Todos leen con ámbito `read`; Administrador y Auditor escriben con `write`.
  Los filtros MCP siguen la validación de `qms_modules`, como los demás módulos;
  los selectores web ignoran valores desconocidos.

Ejemplo de ejecución (el control 1 debe existir y estar en uso):

```json
{"module": "ejecuciones_control", "data": {"control_id": 1, "fecha": "2020-01-01", "resultado": "conforme", "realizado_por": "Ana", "evidencia": "Informe de inspección R-1", "fecha_proxima": "2020-02-01"}}
```

Equipos y comprobaciones (7.1.5):

- `equipos_medicion`: `codigo` único y `nombre` obligatorios; `numero_serie`,
  `ubicacion`, `uso_previsto`, `identificacion_estado` (cómo se identifica el
  estado de calibración: etiqueta y dónde), `medidas_proteccion` (almacenamiento,
  manipulación, precintos), `responsable_id` y `retirado` opcionales. Los dos
  campos nuevos se devuelven como texto o `null` si están vacíos.
  Filtros `codigo` y `retirado`. Devuelve también `estado` calculado
  (`sin_comprobar`, `apto`, `vencido`, `no_apto`, `retirado`) y
  `fecha_proxima`. Administrador y Auditor escriben; todos consultan.
- `comprobaciones_equipo`: obligatorios `equipo_id`, `fecha` (no futura),
  `tipo` (`calibracion`/`verificacion`), `resultado` (`apto`/`no_apto`),
  `realizado_por`, `referencia` de trazabilidad y las dos respuestas
  booleanas `etiqueta_actualizada` y `proteccion_intacta` (verdadero o falso,
  no texto ni `null`). `observacion_proteccion` es obligatoria, no vacía, si
  alguna respuesta es `false`; no cambia el resultado, la próxima fecha ni las
  demás reglas. Sin ambas respuestas la creación se rechaza con «Faltan campos
  obligatorios: etiqueta_actualizada, proteccion_intacta.». Las comprobaciones
  anteriores devuelven los tres valores como `null`. `certificado` guarda texto,
  no un fichero. Filtros AND: `equipo_id`, `patron_id` y `resultado`.
  Los filtros por id desconocido o sin coincidencias devuelven una lista vacía,
  nunca todo el registro.
  Las respuestas de creación, consulta y listado incluyen `patron_id` (entero o
  `null`, también en registros anteriores) y `certificate`
  de solo lectura: `null` si no hay PDF, o
  `{"name": "certificado.pdf", "size": 1234, "sha256": "…"}` (tamaño en bytes).
  La presencia se distingue por `null` frente al objeto; nunca se expone el nombre
  interno de almacenamiento. MCP no permite subir, adjuntar, sustituir ni borrar
  certificados; esos campos no son payload de creación ni actualización. El PDF
  opcional solo se adjunta al registrar la comprobación en la web. Las
  comprobaciones existentes y la referencia textual `certificado` no cambian.
- `patron_id` es opcional al crear: omitirlo o `null` no cita patrón. Debe ser
  otro equipo existente del registro, no retirado, cuya última comprobación en
  `fecha` o antes sea `apto` (desempate por id). Una apta posterior no valida una
  fecha anterior. Se comprueba el resultado histórico, no su próxima fecha.
  Ambos equipos se bloquean por id antes de validar y registrar. La cita es
  inmutable y RESTRICT impide borrar el patrón; retirarlo conserva el historial.
  Errores de dominio, sin cambios en datos ni auditoría:
  - «El campo «patron_id» no corresponde a ningún equipo.»
  - «El equipo patrón no puede ser el mismo equipo que se comprueba.»
  - «El equipo patrón está retirado.»
  - «El equipo patrón debe tener una última comprobación apta en la fecha indicada o anterior.»
- `apto` exige `fecha_proxima` posterior a `fecha`; `no_apto` exige
  `fecha_proxima: null`, `evaluacion_impacto` de las mediciones anteriores
  y `acciones`. El resultado más reciente manda; no se admiten fechas anteriores
  a la última comprobación, y en el mismo día se ordena por identificador.
- Las comprobaciones admiten creación, lectura y filtros; `qms_update` las
  rechaza con un error de inmutabilidad, sin cambiar datos ni auditoría.
  Una nueva comprobación apta recupera el equipo tras un fallo, pero no levanta
  la retirada manual. Si tras un fallo se reenvía una comprobación apta idéntica
  a una ya registrada, se rechaza y el equipo sigue no apto; para recuperarlo,
  registra una nueva con otra referencia o certificado. No hay herramienta MCP de borrado.

Mejoras (cláusula 10.1):

- `mejoras`: `descripcion` y `fecha_identificacion` (YYYY-MM-DD, no futura)
  son obligatorias. `beneficio` es texto opcional y `responsable_id` cita a una
  persona activa al elegirla. `origen` admite `no_conformidad`, `auditoria`,
  `revision_direccion`, `oportunidad`, `objetivo` u `otro` (por defecto).
- Cada origen permite un vínculo opcional: `no_conformidad_id`, `hallazgo_id`,
  `accion_revision_id`, `oportunidad_id` u `objetivo_id`, respectivamente.
  `otro` no admite ninguno. Para cambiar el origen, limpia el vínculo anterior
  con `null` en la misma actualización. El registro citado debe existir.
- Todos los roles leen y escriben con sus ámbitos correspondientes. Filtros:
  `estado`, `origen` y `responsable_id`; orden por identificador ascendente.
  `estado` es de solo lectura: `propuesta`, `aprobada`, `implantada`,
  `eficacia_revisada`, `cancelada`. Los registros MCP devuelven etiquetas en
  español (por ejemplo, `"Propuesta"`); los filtros toman nombres de miembro.
- «Proponer mejora» (crear en un paso la mejora vinculada a una no conformidad,
  un hallazgo, una acción de revisión, una oportunidad o un objetivo) y la
  tendencia de eficacia por trimestre y año son solo de la web.
- Aprobar, implantar, revisar la eficacia y cancelar se hacen solo en la web.
  Ninguna herramienta escribe fechas del ciclo, personas aprobadora o revisora,
  resultado de eficacia ni motivo de cancelación. La fecha de implantación es
  `null` hasta registrar la implantación real. No se admiten los antiguos
  campos `no_conformidad`, `accion_correctiva` ni `accion_preventiva`.

Confirmaciones de lectura (cláusulas 5.1, 5.2 y 7.3):

- `confirmaciones_lectura`: `persona_id` (entero, persona existente y activa al
  elegirla), `tipo` (`documento` u `objetivos`) y `fecha_confirmacion`
  (YYYY-MM-DD, nunca futura) son obligatorios. `document_revision_id` es un
  entero que cita exactamente la revisión **actualmente vigente** de un documento
  en uso: obligatorio con `documento`, debe ser `null` o ausente con `objetivos`.
  `notas` es texto opcional. Se rechazan borradores, revisiones en revisión,
  aprobadas sin publicar, obsoletas, documentos de baja y duplicados no anulados
  de la misma persona/revisión, bajo el bloqueo del documento.
- `documento` es **solo inserción**, también en las filas antiguas: `qms_update`
  rechaza cualquier cambio, incluso vacío o para convertirla en objetivos.
  Las confirmaciones de `objetivos` siguen admitiendo actualización parcial.
  La anulación motivada es exclusiva del Administrador web y es inmutable.
  Solo las lecturas de tipo `documento` incluyen `annulled` y `annulment` (`null`
  o decisión con `reason` y atribución); las anuladas siguen visibles y no cuentan
  para el estado. Las respuestas de `objetivos` conservan sus campos anteriores,
  sin estos campos de anulación.
  No se alteran las filas históricas, incluidos duplicados y citas a borradores.
- Todos los roles leen y escriben con los ámbitos correspondientes. Ningún
  token elimina. Filtros: `persona_id`, `tipo` y `document_revision_id`;
  orden por fecha e id descendentes. El tipo se devuelve como etiqueta en
  español. Confirmar no cambia el documento ni permite leer su texto si el
  rol no tiene acceso a esa revisión. Los filtros con ids desconocidos se ignoran;
  los nombres, tipos y enumerados MCP siguen validándose contra `qms_modules`.
- `qms_get` / `qms_list` de `personas` añaden `read_status`: una fila por documento
  que requiera confirmación y que el actor pueda consultar, con `document_id`,
  `code`, `title`, `document_revision_id`, `revision_number` y `confirmed` booleano.
  Sin revisión vigente, los dos campos de revisión son `null` y `confirmed` falso;
  los documentos no publicados solo son visibles para Administrador y Auditor.
  Una nueva revisión vuelve a pendiente sin borrar historial; las anuladas no cuentan.
  Solo consulta: ningún payload escribe `read_status`. La marca documental
  `requires_read_confirmation` empieza en falso y solo cambia en la web por Administrador.

Ejemplo de `qms_create` (persona 1 activa y revisión 3 actualmente vigente):

```json
{"module":"confirmaciones_lectura","data":{"persona_id":1,"tipo":"documento","document_revision_id":3,"fecha_confirmacion":"2020-01-02","notas":"Lectura del código ético"}}
```

Sesiones de sensibilización (cláusula 7.3):

- `sensibilizacion`: obligatorios `fecha` (YYYY-MM-DD), `presenter_id` (persona
  activa al elegirla) y `attendee_ids` (lista no vacía de personas activas).
  `topic_a`, `topic_b`, `topic_c`, `topic_d`, `topic_culture` son booleanos, falsos por
  defecto; al menos uno debe ser verdadero. Representan política, objetivos,
  contribución al SGC, consecuencias del incumplimiento y cultura de la calidad
  y comportamiento ético (sin letra), respectivamente.
- `revision_ids` reemplaza las revisiones documentales exactas tratadas;
  admite cualquier revisión existente (a diferencia de las nuevas confirmaciones
  documentales, que exigen la vigente). `[]` las
  quita del borrador. Solo se exponen ids, nunca contenido documental protegido.
  `evidence` es texto o referencia a evidencia, no una carga de archivo.
- `role_ids` (opcional, apartado 5.3) reemplaza los roles de
  `roles_responsabilidades` cuyas responsabilidades y autoridades se
  comunicaron en la sesión; `[]` los quita del borrador. Como las revisiones
  documentales, solo cambian mientras la sesión es un borrador y quedan fijados
  al cerrarla. Un id desconocido se rechaza (`El campo «role_ids» no
  corresponde a ningún rol.`) y no se guarda nada. Los registros devuelven
  `role_ids`, vacío en las sesiones anteriores. La ficha del rol, en la web,
  muestra por cada persona que lo desempeña su última sesión cerrada que lo cita
  y su resultado.
- `results` actualiza los asistentes indicados, por id en texto. Cada resultado
  enviado reemplaza sus tres campos. Los resultados no indicados se conservan;
  quitar un asistente mediante `attendee_ids` elimina su resultado del borrador.
  Por ejemplo:

  ```json
  {"results": {"1": {"result": "requiere_refuerzo", "method": "pregunta", "reinforcement_action": "Repetir el ejercicio"}}}
  ```

  `result` admite `comprende` / `requiere_refuerzo`; `method` admite `pregunta`,
  `cuestionario`, `observacion`. Se exige acción no vacía para refuerzo. Un
  borrador puede dejar pendientes ambos valores (`null`); al enviarlos, se dan
  juntos. Los resultados devueltos usan estos nombres, no etiquetas traducidas.
- Todos los roles leen y escriben borradores con el ámbito correspondiente.
  Como las decisiones de otros registros, **cerrar es exclusivamente web**;
  no se admiten `state` ni `objectives_snapshot` en ninguna escritura MCP.
  El cierre exige evidencia, asistentes y resultados completos y hace inmutable
  todo el agregado, incluso frente a actualizaciones vacías. MCP nunca elimina.
- Las lecturas incluyen `state` (etiqueta española), `attendee_ids`, `revision_ids`,
  `results` y `objectives_snapshot`: `null` en borrador, lista congelada al cerrar.
  Si se trata b), copia todos los objetivos de estado `activo` al cierre, sin
  filtrar por fechas: `id`, `titulo`, `meta` (texto decimal), `unidad`, `sentido`
  (`mayor_igual` / `menor_igual`). El modelo no tiene código independiente.
  Sin b), la lista queda vacía; cambios posteriores de objetivos no la alteran.
- Filtros: `state` (`borrador` / `cerrada`) y `presenter_id`; estados desconocidos
  se ignoran. MCP sigue validando los tipos de filtro y sus nombres. Orden:
  fecha e id descendentes. Duplicados en listas se normalizan; las claves
  foráneas RESTRICT protegen a las personas y revisiones citadas.

Clientes, reclamaciones y satisfacción (cláusulas 8.2 y 9.1.2):

- `clientes`: `nombre` es obligatorio y único; `nif` es opcional y único cuando
  se indica (8–10 letras o cifras, mayúsculas, sin espacios ni guiones).
  `contacto`, `email`, `telefono` y `notas` son opcionales. Todos los roles
  leen; administradores y auditores crean y actualizan con ámbito `write`.
  Filtro: `nombre` (contiene, sin distinguir mayúsculas).
- `reclamaciones`: `cliente_id` (entero que cita a `clientes`) y `descripcion`
  son obligatorios. `fecha_recepcion` toma hoy si se omite y nunca es futura;
  `canal` es opcional y `no_conformidad_id` permite vincular una no conformidad.
  Todos los roles leen y escriben con el ámbito correspondiente. Los registros
  muestran `estado` y los campos de respuesta, cierre y cancelación como solo
  lectura. Nacen en `recibida`; responder, cerrar, cancelar y reabrir se hacen
  exclusivamente en la web. Cerradas o canceladas rechazan actualizaciones.
  Filtros: `cliente_id`, `estado` (`recibida`, `respondida`, `cerrada`, `cancelada`)
  y `canal`.
- `satisfaccion_clientes`: `cliente_id` sustituye al antiguo texto `cliente`.
  Son obligatorios también `tipo_encuesta` (`postventa`, `periodica`, `puntual`,
  `otra`), `canal`, `fecha_encuesta` y `puntuacion` (entero del 1 al 10).
  `comentarios` es opcional. Todos los roles leen y escriben con el ámbito
  correspondiente. Filtros: `cliente_id`, `tipo_encuesta`, `canal` y
  `puntuacion_minima`.
- Los canales admitidos son `telefono`, `email`, `presencial`, `web`, `escrito`
  y `otro`. Los valores de escritura y de filtro son nombres de miembro;
  los registros devuelven las etiquetas en español, por ejemplo `"Teléfono"`
  o `"Respondida"`. Ningún token elimina clientes, reclamaciones o encuestas.

Metas y análisis de satisfacción (9.1.2):

- `metas_satisfaccion`: `periodo_desde` y `periodo_hasta` (YYYY-MM-DD,
  inclusivos, fin ≥ inicio), `indicador` (`media_encuestas`, `numero_reclamaciones`,
  `plazo_respuesta`), `valor_objetivo` y `sentido` (`minimo` o `maximo`) obligatorios.
  Puntuación entre 1 y 10; número de reclamaciones entero no negativo; plazo
  no negativo en días. Valor finito, hasta ocho cifras enteras, normalizado a
  cuatro decimales y devuelto como texto decimal. `minimo`: real ≥ objetivo;
  `maximo`: real ≤ objetivo; la igualdad cumple ambos.
- Opcionales: `responsable_id` (persona activa al elegirla; `null` quita el vínculo),
  `retirada` (booleano, falso por defecto) y `notas`. Se conserva una persona ya
  citada aunque se desactive; no puede eliminarse mientras esté citada.
  Todos los roles leen con `read`, crean y actualizan con `write`, incluida
  retirada con `{"retirada": true}`. No hay borrado; no-ops y rechazos no auditan.
- Filtros combinables: `indicador`, `retirada`, `responsable_id`; orden por inicio
  de periodo e id descendentes. Incluye retiradas por defecto. Como en los demás
  módulos, MCP valida los tipos y enumerados contra `qms_modules`; los selectores
  web ignoran valores desconocidos. Los registros devuelven etiquetas españolas.
- `qms_satisfaction_analysis` es de solo lectura y exige actor autenticado con
  ámbito `read`, con los mismos permisos de consulta de encuestas, reclamaciones,
  metas y clientes. Parámetros obligatorios `periodo_desde` y `periodo_hasta`
  (YYYY-MM-DD); rechaza fechas inválidas o fin anterior al inicio.
  Ejemplo de argumentos: `{"periodo_desde": "2026-01-01", "periodo_hasta": "2026-01-31"}`.
- Devuelve fechas, `totales`, `clientes` (cada fila: `cliente_id`, `cliente`,
  `metricas`) y `metas`. Métricas: `encuestas`, `media_encuestas` por fecha de
  encuesta; `recibidas` por recepción inclusiva; `abiertas` (`recibida`/`respondida`),
  `cerradas` y `canceladas` por estado actual entre las recibidas; `respuestas` y
  `plazo_respuesta` por fecha de respuesta inclusiva, aunque la recepción sea
  anterior. Plazo = media de días naturales de `fecha_recepcion` a `fecha_respuesta`,
  nunca hasta cierre. Sin observaciones, medias `null` y recuentos cero.
- Cada meta no retirada que contiene todo el periodo devuelve id, indicador,
  etiqueta, periodo, sentido, objetivo, `valor_real` y `resultado`: `cumplida`,
  `no cumplida` o `sin datos`. Sin observaciones para su indicador, incluido
  ningún recibido para el número de reclamaciones, valor real `null` y `sin datos`.
  Las comparaciones incluyen igualdad y usan medias sin redondear. Todo se calcula
  al consultar; no persiste resultados ni altera registros. Véanse las
  [definiciones de la guía](guia-de-usuario.md#análisis-de-satisfacción-912).

No conformidades y acciones correctivas (cláusulas 8.7 y 10.2 de ISO 9001):

- `no_conformidades`: `descripcion` y `fecha_detectada` son obligatorios;
  `origen` es `auditoria`, `cliente`, `proceso`, `proveedor` u `otro`;
  `gravedad` es `mayor`, `menor` u `observacion`; `contencion` y
  `causa_raiz` son texto; `responsable_id` cita a una persona, y `responsable`
  es texto libre heredado. `accion_correctiva` es también texto heredado, pero de
  solo lectura: los registros lo devuelven y `qms_modules` no lo ofrece como
  escribible; enviar un valor distinto del guardado se rechaza con un mensaje
  (las acciones correctivas se registran como acciones), mientras que repetir
  el valor guardado, vaciarlo cuando no hay texto u omitirlo se acepta y no
  cambia nada. `producto_servicio` (producto o servicio afectado, hasta 200
  caracteres), `lote` (lote o partida, hasta 100) y `cantidad` (cantidad
  afectada: número o texto decimal mayor que cero, con hasta tres decimales,
  que los registros devuelven como texto, por ejemplo `"12.500"`) son opcionales
  (8.7); un cliente que no los envía sigue funcionando igual. `proveedor_id` cita al
  proveedor externo (`proveedores`) que la causó, solo con el origen
  `proveedor`: con otro origen se rechaza, y hay que quitarlo antes de cambiar
  el origen. Los cinco campos opcionales de las salidas no conformes son:
  `proceso_id` (proceso afectado), `tratamiento` (`correccion`, `separacion`,
  `devolucion`, `concesion`, `reproceso` o `desecho`),
  `concesion_autorizada_por_id` (persona), `fecha_concesion` (YYYY-MM-DD) y
  `justificacion_concesion` (texto). Con `concesion` son obligatorias la persona
  y la fecha; con otro tratamiento o `null`, ambas deben ser `null`. Para
  cambiar desde `concesion`, límpialas en la misma actualización. Los registros
  devuelven la etiqueta del tratamiento en español, por ejemplo `"Concesión"`.
  `estado` nunca se escribe:
  un registro empieza en `abierta` y después sigue a sus acciones correctivas.
  Los registros muestran las etiquetas en español (`"Acción planificada"`,
  `"Cliente"`) además de `fecha_cierre` y `motivo_cancelacion`. También
  devuelven, solo de lectura, `closed_by_id` (el usuario que la cerró) y
  `closed_at` (el momento del cierre, con zona horaria); las fija el servicio al
  cerrar, se borran al reabrir y quedan vacías en los cierres anteriores a estas
  columnas y en las canceladas; ninguna herramienta las escribe. Filtros:
  `descripcion` (contiene), `estado`, `origen`, `gravedad` (nombres de miembro
  como `accion_planificada`, `cliente`, `mayor`), `fecha_detectada` y
  `proveedor_id` y `producto_lote` (el texto está contenido en el producto o
  servicio o en el lote, sin distinguir mayúsculas);
  cualquier otro valor de enumerado se rechaza con la lista de valores
  admitidos. Un registro `cerrada` o `cancelada` rechaza las actualizaciones.
  Tres listas opcionales de identificadores (10.2) reemplazan los vínculos:
  `riesgos` (`riesgos` actualizados a raíz de la no conformidad),
  `oportunidades` (`oportunidades` actualizadas) y `similares` (otras
  `no_conformidades` similares; nunca ella misma). `[]` o `null` vacía la lista,
  los duplicados se funden y un identificador desconocido se rechaza con un
  mensaje. Los registros devuelven las tres listas (`[]` si no cita nada), y un
  cliente que no las envía sigue funcionando igual. Un riesgo, una oportunidad
  o una no conformidad citados no se pueden eliminar, y las listas siguen la
  regla de las demás: un registro `cerrada` o `cancelada` no las admite.
- `acciones_correctivas`: `no_conformidad_id` (una no conformidad abierta;
  nunca cambia), `descripcion`, `responsable_id` (el responsable, una
  persona), `fecha_prevista` y `fecha_realizada` (no anterior a la fecha de
  detección). Los registros añaden el `estado` derivado (`Planificada`,
  `Realizada`, `Verificada eficaz`, `Verificada no eficaz`) y las columnas de
  verificación, que ninguna herramienta escribe. Filtros: `no_conformidad_id`,
  `responsable_id` y `estado` (nombres de miembro como `verificada_eficaz`).
  Una acción verificada es de solo lectura, y cada escritura hace avanzar el
  estado de la no conformidad.
- Solo en la web: verificar la eficacia de una acción (administradores y
  auditores, nunca el responsable de la acción), cerrar una no conformidad
  cuando sus acciones han demostrado ser eficaces, cancelarla y reabrirla.
  `qms_update` rechaza `estado` y los campos de verificación, y no existe
  ninguna herramienta de eliminación.

Auditorías internas (cláusula 9.2 de ISO 9001). Los tres módulos comparten el
permiso de las auditorías: los administradores y los auditores leen y
escriben, y ningún token elimina.

- `programas_auditoria`: un programa por año. `anio` (2000-2100),
  `objetivos` y `alcance` son obligatorios. Los registros muestran `estado`
  (`"Borrador"` o `"Aprobado"`), `aprobado_en` y `aprobado_por_id`, que
  ninguna herramienta escribe. El año de un programa aprobado nunca cambia, ni
  tampoco el de un borrador una vez que tiene auditorías. Filtros: `anio` y
  `estado` (nombres de miembro `borrador`, `aprobado`).
  - `lineas` (9.2.2 a) son los procesos que cubre el programa, un objeto con
    el id del proceso como clave: `{"3": {"frecuencia": "anual", "metodo":
    "mixta", "importancia": "..."}}`. Sustituye el conjunto: un proceso que no
    aparece se quita, uno que aparece se añade o se cambia (uno nuevo necesita
    las tres claves; uno que ya está puede dar solo las que cambian) y `{}`
    los quita todos. `frecuencia`: `mensual`, `trimestral`, `semestral`,
    `anual` o `bienal`; `metodo`: `presencial` («En el lugar»), `remota` («A
    distancia»), `documental` («Revisión documental») o `mixta`; `importancia`
    es obligatoria (por qué importa el proceso: resultados de auditorías
    anteriores o riesgos; hasta 1000 caracteres). Un proceso solo puede estar
    una vez en el programa. Un programa aprobado sigue admitiéndolas, como
    sigue admitiendo sus objetivos y su alcance. Los registros devuelven
    `lineas` con la misma forma y las etiquetas en español.
- `auditorias` añade campos de planificación a `area_auditada`, `fecha`,
  `auditor` / `auditor_id` (el auditor jefe), `resultado` y `estado`
  (`accion_correctiva` sigue en los registros como texto heredado de solo
  lectura, con la misma regla que en `no_conformidades`):
  - `programa_id` incluye la auditoría en un programa; su `fecha` debe caer
    dentro del año del programa;
  - `objetivos` (los objetivos de la auditoría, 9.2.2), `alcance` y
    `criterios` son texto opcional;
  - `responsable_area_id` cita al responsable del área auditada (una
    persona);
  - `equipo_ids` es una lista de personas que sustituye al equipo; los
    registros también la devuelven;
  - `proceso_ids` es una lista de procesos auditados que sustituye a los
    anteriores (`[]` los quita); los registros también la devuelven. Un proceso
    citado no se puede eliminar;
  - el informe (9.2.2 e): `conclusion` (`conforme`, `con_observaciones` o
    `no_conforme`), `fecha_informe` (nunca posterior a hoy ni anterior a la
    `fecha` de la auditoría) e `informado_a_id` (la persona a quien se
    informaron los resultados). Los tres son obligatorios para pasar la
    auditoría a `COMPLETADA`; una auditoría que ya estaba completada antes de
    que existieran sigue guardándose sin ellos, pero si se rellena alguno hay
    que rellenar los tres. `resultado` sigue siendo el texto de resumen.

  Ni el auditor jefe ni un miembro del equipo pueden ser el responsable del
  área auditada. Filtros: `area`, `auditor`, `estado`, `fecha_inicio`,
  `fecha_fin` y `programa_id`.
- `hallazgos_auditoria`: `auditoria_id` (nunca cambia; una auditoría
  cancelada no admite hallazgos), `tipo` (`nc_mayor`, `nc_menor`,
  `observacion`, `oportunidad_mejora`) y `descripcion` son obligatorios;
  `clausula` (números separados por puntos del 4 al 10, como `8.5.1`) y
  `evidencia` son opcionales.
  - Un hallazgo `nc_mayor` o `nc_menor` crea su no conformidad en la misma
    escritura (origen `auditoria`, gravedad `mayor` o `menor`, la fecha de la
    auditoría y, como responsable, el responsable del área auditada cuando
    está activo). Los registros devuelven su id como `no_conformidad_id`, que
    ninguna herramienta escribe.
  - Cambiar el tipo nunca elimina esa no conformidad; la gravedad sigue al
    tipo solo mientras la no conformidad está `abierta`.
  - Filtros: `auditoria_id` y `tipo` (nombres de miembro).
- Solo en la web: aprobar un programa (administradores) y todas las
  eliminaciones. Los PDF de la auditoría y del programa también son páginas
  web.

Documentos (cláusula 7.5 de ISO 9001):

- `documentos` es de solo lectura a través del servidor MCP: no declara ningún
  campo escribible, `qms_modules` muestra `create` y `update` como falsos para
  todos los roles, y `qms_create` y `qms_update` se rechazan. El flujo de
  revisiones, los ficheros adjuntos y la baja solo están en la web.
  `public_policy` indica la activación de la página pública de la política;
  tampoco es escribible: solo un administrador puede activarla o desactivarla
  desde la ficha web. No cambia la lectura autenticada del módulo.
- Un registro tiene los campos propios del documento (`code`, `title`,
  `category`, `owner_id`, `next_review_date`, `public_policy`, `requires_read_confirmation`,
  los campos `withdrawn_*` y los de la cláusula 7.5.3: `origen_externo`, `emisor_externo` y
  `conservacion_meses`) además de `effective_revision`: la revisión vigente (`id`, `numero`, `content`,
  `effective_from`, `legacy_version`), o `null` cuando no hay ninguna. Los
  borradores, las revisiones pendientes de aprobación y las revisiones
  aprobadas aún no publicadas nunca llegan al agente. Los administradores y
  los auditores ven todos los documentos; los demás roles, solo los documentos
  con una revisión vigente.
- Conservación y disposición (7.5.3): `origen_externo` indica un documento de origen externo
  y `emisor_externo` quién lo emite (obligatorio con el origen externo y vacío sin él);
  `conservacion_meses` son los meses que se conservan las revisiones obsoletas tras quedar
  obsoletas (vacío: siempre). Solo los administradores y los auditores, que leen las revisiones
  obsoletas, reciben además `revisiones_obsoletas`: por cada una, `id`, `numero`,
  `obsolete_from`, `conservacion_hasta` (el fin de la conservación, o `null` si no hay periodo
  o no se conoce desde cuándo es obsoleta) y `disposicion` (`null` mientras no se haya
  registrado; si no, `metodo` (`destruida` o `archivada`), `fecha`, `persona_id` y `nota`). La
  disposición solo se registra en la web, por un administrador, y no se puede modificar.
- Filtros: `category` (nombres de miembro como `PROCEDIMIENTO_OPERATIVO`),
  `owner_id` (la persona propietaria), `origen_externo` (`true` o `false`) y `status`:
  `vigente` (en vigor), `sin_publicar` (en uso sin revisión vigente) o `de_baja` (retirado).

Personas y competencia (cláusulas 5.3 y 7.2 de ISO 9001):

- `personas`: las personas que trabajan bajo el SGC, distintas de los
  usuarios que inician sesión. `rol_ids` (una lista de ids de rol) sustituye
  los roles que desempeña, `user_id` vincula como máximo un usuario y `activo`
  la desactiva; el registro también devuelve `rol_ids`.
- `competencias_requeridas`: la competencia que exige un rol (`rol_id`);
  `tipo` es `educacion`, `formacion`, `habilidad` o `experiencia`.
- `competencias_acreditadas`: la competencia que una persona (`persona_id`)
  ha demostrado, opcionalmente para un requisito (`requisito_id`) y con una
  capacitación como evidencia (`capacitacion_id`). Un `evaluacion_eficacia`
  distinto de `pendiente` necesita `fecha_evaluacion` y `evaluador_id` (una
  persona). El registro devuelve `certificados` (7.2): los ficheros de
  certificado adjuntos, cada uno con `id`, `nombre`, `tamano`, `tipo` (PDF, PNG o
  JPEG) y `sha256`. Los certificados solo se cargan, se descargan y se eliminan
  en la web; por MCP solo se leen, y `certificados` no se puede escribir.
- `capacitaciones` (7.2): `evaluacion_resultado` (`eficaz`, `no_eficaz` o
  `pendiente`, por defecto `pendiente`), `fecha_evaluacion` (ni posterior a hoy ni
  anterior a la capacitación), `evaluador_id` (una persona activa) y
  `evaluacion_comentario`. Un resultado distinto de `pendiente` necesita la
  fecha y el evaluador. El texto libre heredado `evaluacion_final` se devuelve en
  los registros pero ya no se escribe: una escritura que envíe un valor distinto
  del guardado se rechaza, y el mismo valor se acepta sin cambiar nada.
- `recursos_capacitacion` (7.1): `tipo` (`material`, `curso`, `plataforma`,
  `instalacion` u `otro`; opcional), `responsable_id` (una persona activa) y
  `estado` (`activo` o `retirado`, por defecto `activo`). Se filtra por `tipo` y
  `estado`.
- Campos de persona en otros módulos: `persona_id` en `capacitaciones`,
  `responsable_id` en `no_conformidades` y `auditor_id` en `auditorias` son
  ids de registros de `personas` (una persona existente, que debe estar activa
  cuando es una nueva elección; `null` elimina el vínculo). Los campos de
  texto libre `personal`, `responsable` y `auditor` se mantienen como nombres
  heredados y nunca se asocian a una persona. `personal` y `auditor` no están
  marcados como obligatorios: una creación solo los necesita cuando no se cita
  ninguna persona, y un nombre en blanco toma el nombre de la persona citada
  (su `note` lo indica).

La matriz de competencias requeridas frente a demostradas es una página web
(`/competencias/matriz`); los agentes leen los mismos datos desde estos
módulos.

Procesos y roles (cláusulas 4.4, 5.3 y 8.1 de ISO 9001:2026). Todos los roles
leen ambos módulos, y solo los tokens de ADMIN o AUDITOR (con el ámbito
`write`) crean y actualizan. Ningún token elimina.

- `procesos`: `proceso` (único) es obligatorio.
  - `tipo` es `estrategico`, `operativo` o `soporte`; los registros muestran
    la etiqueta en español (`"Estratégico"`), y las escrituras y los filtros
    usan el nombre del miembro.
  - `responsable_id` cita a la persona responsable del proceso, que después
    no puede eliminarse.
  - `entradas`, `salidas`, `recursos`, `criterio_calidad` (los criterios de
    operación, 8.1), `criterios_aceptacion` (los de sus salidas) y
    `no_conformidad` son opcionales.
  - `control_proveedor` ya no se escribe (rechazado como campo no permitido):
    se deriva de los proveedores. Los registros devuelven `control_proveedor`
    `true` cuando al menos un proveedor cita el proceso y `proveedores` con los
    ids de esos proveedores.
  - `relacionados` es una lista de ids de `procesos` que sustituye a la
    actual; una lista vacía quita todas las relaciones. La relación es mutua:
    cada proceso relacionado también lista este. Un proceso nunca se relaciona
    consigo mismo. Los registros también devuelven `relacionados`.
  - `anteriores` y `siguientes` (4.4) registran la secuencia, que tiene
    dirección: `anteriores` son los procesos que entregan sus salidas a este y
    `siguientes` aquellos a los que este entrega las suyas. Cada una es una
    lista de ids de `procesos` que sustituye a la actual (`[]` la vacía, omitirla
    la conserva) y es independiente de `relacionados`. Un proceso nunca es
    anterior ni siguiente de sí mismo; dos procesos sí pueden alimentarse
    entre sí. `documentos` es la lista de ids de `documentos` que el proceso
    cita como información documentada y sustituye a la actual. Los registros
    devuelven `anteriores`, `siguientes` y `documentos`. Un proceso con
    secuencia o con documentos citados no se elimina.
  - Filtros: `tipo` y `responsable_id`.
- `roles_responsabilidades`: `rol` (único) es obligatorio;
  `compromiso_calidad` y `descripcion_politica_calidad` son opcionales.
  `reporta_a_id` es el rol al que reporta: nunca él mismo ni un rol que le
  reporta, directa o indirectamente (`null` lo deja sin línea de reporte).
  - `lista_responsabilidades` y `lista_autoridades` son listas de textos
    (hasta 50 elementos de 500 caracteres como máximo; un elemento en blanco
    se rechaza) que sustituyen a las actuales y conservan el orden. Los
    campos de texto libre `responsabilidades` y `autoridades` siguen
    existiendo para los roles anteriores, y los registros los devuelven, pero
    son de solo lectura y ya no figuran como escribibles: la web los muestra
    como «texto anterior» y enviar un valor distinto del guardado se rechaza
    («Las responsabilidades y las autoridades en texto libre son un campo
    heredado y ya no se modifican: escríbelas como elementos.»); repetir el
    guardado u omitirlo se acepta.
  - `procesos` es la lista de ids de `procesos` de los que el rol es
    responsable y sustituye a la actual. Un proceso que cita un rol no se
    elimina, ni un rol que cita procesos.
  - Los registros devuelven `procesos`, `lista_responsabilidades` y
    `lista_autoridades`.
- Solo en la web: las eliminaciones, que rechazan un proceso relacionado con
  otros, citado por objetivos, riesgos u oportunidades o vinculado a
  proveedores, con condiciones de ambiente o del que son responsables roles, y un rol con
  requisitos de competencia, con procesos o con roles que le reportan. Las páginas
  `/procesos/` y `/roles/` muestran además los registros que citan un proceso,
  y la línea de reporte, las personas y los requisitos de competencia de un
  rol.

Objetivos de la calidad (cláusula 6.2 de ISO 9001:2026). Ambos módulos
comparten un mismo permiso: todos los roles leen, y solo los tokens de ADMIN o
AUDITOR (con el ámbito `write`) crean y actualizan. Ningún token elimina.

- Los números (`meta`, `valor_inicial`, `valor` y `ultimo_valor`) se
  devuelven como cadenas decimales con cuatro decimales, como `"95.0000"`. Se
  escriben como números finitos o como texto decimal, redondeados a cuatro
  decimales.
- Los enumerados se devuelven con su etiqueta en español (`sentido` muestra
  `"≥"` o `"≤"`); las escrituras y los filtros usan el nombre del miembro.
- `objetivos_calidad`: `titulo`, `indicador`, `meta`, `sentido`
  (`mayor_igual` o `menor_igual`), `responsable_id` (una persona),
  `fecha_inicio`, `fecha_limite` y `frecuencia` (`mensual`, `trimestral`,
  `semestral`, `anual`) son obligatorios.
  - Opcionales: `descripcion`, `proceso_id` (un registro de `procesos`),
    `unidad`, `valor_inicial`, `anio` (2000-2100; por defecto, el año de
    `fecha_inicio`), `recursos` y `evaluacion`.
  - `politica_revision_id` es la revisión publicada (vigente u obsoleta) de un
    documento de la categoría `POLITICA_CALIDAD` que el objetivo apoya;
    `riesgos` y `oportunidades` son listas de ids de `riesgos` y
    `oportunidades` que el objetivo aborda y sustituyen a las actuales. Un
    riesgo o una oportunidad que cita un objetivo no se elimina.
  - `estado` empieza en `activo`; `alcanzado`, `no_alcanzado` y `cancelado`
    cierran el objetivo, y `activo` lo reabre.
  - `fecha_limite` nunca es anterior a `fecha_inicio`, y el periodo siempre
    deja dentro las mediciones del objetivo. `meta` y `sentido` no pueden
    cambiar una vez que el objetivo tiene mediciones.
  - Los registros añaden el resumen: `ultimo_valor` y `ultima_fecha` (la
    última medición), `cumple` (si alcanza la meta), `tendencia` (`sube`,
    `baja` o `estable` respecto a la medición anterior), `proxima_medicion` y
    `medicion_vencida`. La siguiente medición vence un periodo de la
    frecuencia después de la última, o después de `fecha_inicio` si no hay
    ninguna, y nunca después de `fecha_limite`; es `null` cuando el objetivo
    no está `activo` o se midió en su fecha límite. También devuelven
    `riesgos`, `oportunidades`, `acciones` (cuántas acciones tiene) y
    `acciones_vencidas`.
  - Filtros: `anio`, `estado`, `responsable_id` y `proceso_id`.
- `mediciones_objetivo`: `objetivo_id`, `fecha` y `valor` son obligatorios;
  `comentario` y `registrado_por_id` (una persona) son opcionales.
  - El objetivo debe estar `activo`, y una medición nunca pasa a otro
    objetivo.
  - `fecha` cae dentro del periodo del objetivo y nunca es posterior a la
    fecha local del servidor (`APP_TIMEZONE`); hay una medición por objetivo y
    fecha.
  - Los registros añaden `cumple`. Filtro: `objetivo_id`.
- `acciones_objetivo` (las acciones planificadas, 6.2.2 a a d): `objetivo_id`,
  `descripcion` (qué se va a hacer), `responsable_id` (una persona) y
  `fecha_limite` son obligatorios; `estado` (`pendiente` al empezar,
  `en_curso`, `completada`, `cancelada`), `fecha_completada` y `resultado`.
  - Una acción `completada` necesita `fecha_completada` (nunca futura) y
    `resultado`; las demás no tienen fecha de finalización.
  - Solo se añaden acciones a un objetivo `activo`; una acción nunca pasa a
    otro objetivo y se puede seguir actualizando cuando el objetivo se cierra.
    Un objetivo con acciones no se elimina.
  - Los registros añaden `vencida` (`pendiente` o `en_curso` después de
    `fecha_limite`). Filtros: `objetivo_id`, `estado`, `responsable_id` y
    `vencida`.
- Solo en la web: todas las eliminaciones y el PDF anual de objetivos (que
  incluye las acciones).

Revisiones por la dirección (cláusula 9.3 de ISO 9001). Ambos módulos
comparten un mismo permiso: solo los tokens de ADMIN o AUDITOR los leen, y
solo esos tokens (con el ámbito `write`) crean y actualizan. Ningún token
elimina, celebra ni cierra una revisión.

- `revisiones_direccion`: `fecha` (la reunión), `periodo_desde` y
  `periodo_hasta` son obligatorios; el periodo no empieza después de su fin, y
  este no es posterior a la reunión.
  - Opcionales: `asistente_ids` (personas; sustituye a los asistentes), un
    comentario por cada entrada de 9.3.2 (`comentario_acciones_previas`,
    `comentario_contexto`, `comentario_desempeno`, `comentario_recursos`,
    `comentario_riesgos`, `comentario_mejora`) y `conclusiones`.
  - `estado` (`borrador`, `celebrada`, `cerrada`) nunca se escribe. Celebrar
    una revisión, lo que congela sus entradas en `datos_entrada` y registra
    `celebrada_por_id`, y cerrarla, lo que registra `fecha_cierre`, solo se
    hacen en la web y corresponden a los administradores.
  - Un borrador admite todos los campos; una revisión celebrada, solo sus
    comentarios y conclusiones; una cerrada, ninguno. Se rechaza llevar
    `fecha` más allá de la fecha de finalización de una acción.
  - Los registros añaden `asistente_ids` y `preview`: las entradas del
    periodo, congeladas una vez celebrada la revisión y calculadas en vivo en
    un borrador. `fecha_corte` es `periodo_hasta`, o la fecha local del
    servidor cuando es anterior; cada sección (`acciones_previas`,
    `contexto`, `satisfaccion`, `objetivos`, `indicadores`,
    `no_conformidades`, `auditorias`, `mejoras`, `capacitaciones`,
    `proveedores`, `conformidad`, `eficacia_riesgos`) incluye sucesos del periodo completo; la fecha
    de corte valora situaciones (por ejemplo, evaluaciones vencidas), no
    recorta las fechas de los sucesos. Sus listas contienen
    como máximo diez elementos. `contexto` (9.3.2 b) incluye `cuestiones`: las
    cuestiones del contexto nuevas, modificadas y superadas en el periodo, con
    su lista (`cambio` es `nueva` o `modificada`), y los recuentos actuales de
    las vigentes, las pertinentes y las relacionadas con el cambio climático;
    y `alcance`: la `version` vigente del alcance del SGC y su
    `fecha_aprobacion` (`null` sin versión vigente). Las revisiones celebradas
    antes de que existieran no los tienen. `mejoras` añade `tendencia` (10.1):
    `trimestres` y `anios`, con las mejoras implantadas (`implantadas`), las
    `eficaces` y `no_eficaces` ya revisadas, las `pendientes` de revisión y la
    `tasa_eficacia` (porcentaje de eficaces entre las revisadas, `null` sin
    revisiones), de los últimos ocho trimestres hasta el fin del periodo; las
    revisiones celebradas antes no la tienen. `proveedores` (9.1.3 f) cuenta los proveedores
    por su estado actual, los que tienen la evaluación vencida en la fecha de
    corte, las evaluaciones del periodo con su media (texto decimal) y sus
    resultados, los proveedores con una evaluación `no_apto` en el periodo y
    las no conformidades de origen `proveedor` del periodo por proveedor; las
    revisiones celebradas antes de que existiera no la tienen.
    `conformidad` (9.1.3 a) contiene `totales`, `por_proceso` y `por_cliente`:
    `liberadas` (sin concesión), `con_concesion`, `rechazadas` por fecha de
    decisión inclusiva, sin borradores; `verificaciones` de esas decisiones,
    cualquiera que sea su fecha, `porcentaje_conformes` y
    `porcentaje_no_conformes` (números redondeados a dos decimales, `null` sin
    verificaciones; la interfaz muestra «—»), y `no_conformidades` distintas.
    Estas son NC citadas por controles, preservación e incidencias de propiedad
    por su fecha, o por posventas realizadas por fecha de resultado; no se usa
    la detección de la NC ni se exige liberación. Cada fila añade `id` y
    `nombre` del proceso o cliente actual de la orden; sin orden, proceso
    `null`/«Sin orden»; sin cliente, `null`/«Sin cliente». Una NC puede contar
    en varios grupos, pero una vez en cada grupo y una vez en el total.
    `procesos` y `clientes` indican cuántos grupos hay antes de limitar cada
    lista a diez por nombre (nombres de hasta 120 caracteres). Se congela con
    el resto de entradas y no aparece en revisiones celebradas antes de su
    incorporación. No hay herramienta ni permiso nuevos.
    `eficacia_riesgos` (9.3.2 e, 9.1.3 e) cuenta acciones de riesgos y
    oportunidades en estado `completada` por `fecha_completada` entre los
    extremos inclusivos, no por fecha de evaluación ni fecha de corte.
    `totales` y `por_tipo` (`riesgos`, `oportunidades`) contienen `total`,
    `eficaz`, `no_eficaz` y `sin_evaluar` (completadas sin evaluación), según el
    resultado actual aunque la evaluación sea posterior al periodo.
    `no_eficaces_lista` contiene hasta diez por finalización descendente e id
    ascendente: `id`, `descripcion`, `tipo` (`riesgo`/`oportunidad`),
    `registro_id`, `titulo` del registro y `fecha_completada` ISO. Descripción
    y título tienen hasta 120 caracteres; los recuentos no se recortan.
    Se congela con las demás entradas; las revisiones antiguas sin la clave
    conservan su vista previa sin ella. No escribe ni modifica evaluaciones,
    ni añade herramientas o permisos.
  - Filtros: `estado` y `anio` (el año de la reunión).
- `acciones_revision`: `revision_id`, `tipo` (`mejora`, `cambio_sgc`,
  `recursos`), `descripcion`, `responsable_id` (una persona) y `fecha_limite`
  son obligatorios; `estado` (`pendiente` por defecto, `en_curso`,
  `completada`, `cancelada`), `fecha_completada` y `resultado` son opcionales.
  - La revisión no debe estar cerrada, y una acción nunca pasa a otra
    revisión. Una vez cerrada la revisión, solo cambian `estado`,
    `fecha_completada` y `resultado`.
  - `fecha_completada` se indica exactamente cuando la acción está
    `completada`; nunca es posterior a la fecha local del servidor ni anterior
    a la fecha de la revisión.
  - Los registros añaden `vencida`: `pendiente` o `en_curso` con la
    `fecha_limite` superada.
  - Filtros: `revision_id`, `estado`, `responsable_id`, `tipo` y `vencida`.
- Solo en la web: celebrar, cerrar, todas las eliminaciones y el PDF del acta.

Riesgos y oportunidades (cláusula 6.1 de ISO 9001:2026). Los tres módulos
sustituyen al antiguo `riesgos_oportunidades` y comparten un mismo permiso:
todos los roles leen, y solo los tokens de ADMIN o AUDITOR (con el ámbito
`write`) crean y actualizan. Ningún token elimina.

- Los enumerados se devuelven con su etiqueta en español; las escrituras y
  los filtros usan el nombre del miembro.
- `riesgos` y `oportunidades` comparten estos campos: `titulo`, `descripcion`,
  `origen` (`interno`, `externo`) y `responsable_id` (una persona) son
  obligatorios; `parte_interesada_id` (un registro de `partes_interesadas`),
  `proceso_id` (un registro de `procesos`), `cuestion_id` (la cuestión de
  `cuestiones_contexto` de la que nace; debe estar `vigente` cuando se vincula
  de nuevo, y un registro conserva la que ya citaba aunque se haya superado),
  `estado`,
  `fecha_identificacion` (por defecto, hoy; nunca futura), `fecha_revision`
  (la próxima revisión; nunca anterior a la identificación) y `notas` son
  opcionales. Los registros migrados del registro antiguo pueden no tener
  responsable.
- Cada valoración es una pareja de enteros de 1 a 5 que se indica entera o se
  deja vacía (sin valorar).
- `riesgos`: `probabilidad` e `impacto`; `tratamiento` (`aceptar`,
  `mitigar`, `transferir`, `evitar`); `probabilidad_residual` e
  `impacto_residual`, que necesitan antes la primera pareja. `estado` empieza
  en `identificado` y pasa por `en_tratamiento`, `controlado` y `cerrado`.
  - Los registros añaden `nivel` y `nivel_residual`, del producto de la
    pareja (`"Bajo"` 1-4, `"Medio"` 5-9, `"Alto"` 10-16, `"Crítico"` 20-25;
    `null` sin valorar), y `revision_vencida` (abierto, con `fecha_revision`
    anterior a hoy).
  - Filtros: `estado`, `nivel` (`bajo`, `medio`, `alto`, `critico`),
    `responsable_id`, `proceso_id`, `cuestion_id`, `origen`, `sin_valorar` y
    `revision_vencida`.
- `oportunidades`: `beneficio` y `viabilidad`; `decision` (`aprovechar`,
  `posponer`, `descartar`). `estado` empieza en `identificada` y pasa por
  `en_curso`, `aprovechada` y `descartada`; las dos últimas la cierran.
  - Los registros añaden `prioridad` (`"Baja"` 1-6, `"Media"` 8-12,
    `"Alta"` 15-25; `null` sin valorar) y `revision_vencida`.
  - Filtros: `estado`, `prioridad` (`baja`, `media`, `alta`),
    `responsable_id`, `proceso_id`, `cuestion_id`, `origen`, `sin_valorar` y
    `revision_vencida`.
- `acciones_riesgo`: `riesgo_id` u `oportunidad_id` (uno de los dos; nunca
  cambia), `descripcion`, `responsable_id` (una persona) y `fecha_limite` son
  obligatorios.
  - Un riesgo `cerrado` o una oportunidad `aprovechada` o `descartada` no
    admite acciones nuevas.
  - `estado` empieza en `pendiente` (`en_curso`, `completada`, `cancelada`);
    `fecha_completada` se indica exactamente cuando la acción está
    `completada` y nunca es futura.
  - La eficacia (6.1.2 b) se evalúa solo en una acción `completada`:
    `eficacia` (`eficaz`, `no_eficaz`) y `fecha_evaluacion` van juntas, la
    fecha no es anterior a `fecha_completada` ni futura, y
    `comentario_eficacia` es opcional.
  - Los registros añaden `vencida`: `pendiente` o `en_curso` con la
    `fecha_limite` superada.
  - Filtros: `riesgo_id`, `oportunidad_id`, `estado`, `responsable_id` y
    `vencida`.
- «Hoy» es la fecha local del servidor (`APP_TIMEZONE`).
- Solo en la web: todas las eliminaciones, el mapa de calor y los PDF de los
  registros; los filtros `abierto`, `probabilidad`, `impacto` y
  `alto_sin_accion` son de la lista web.

Proveedores externos (cláusula 8.4 de ISO 9001:2026). Ambos módulos
comparten un mismo permiso: todos los roles leen, y solo los tokens de ADMIN o
AUDITOR (con el ámbito `write`) crean y actualizan. Ningún token elimina ni
decide el estado de un proveedor.

- Los enumerados se devuelven con su etiqueta en español; las escrituras y
  los filtros usan el nombre del miembro.
- `proveedores`: `nombre` (único) y `tipo_suministro` (`producto`,
  `servicio`, `proceso_externalizado`) son obligatorios.
  - Opcionales: `nif` (único cuando se indica; se guarda en mayúsculas, sin
    espacios ni guiones, con 8 a 10 letras o cifras), `contacto`, `email`,
    `telefono`, `descripcion_suministro`, `criterios_seleccion`,
    `fecha_proxima_evaluacion` y `notas`.
  - `procesos` es una lista de ids de `procesos` que sustituye a los
    vinculados.
  - Un proveedor nuevo empieza `pendiente`. `estado` (`pendiente`,
    `aprobado`, `condicionado`, `bloqueado`), `fecha_estado`,
    `decidido_por_id` y `motivo_estado` nunca se escriben: aprobar,
    condicionar y bloquear son decisiones de los administradores en la web.
  - Los registros añaden `procesos`, `puntuacion_media` (de todas sus
    evaluaciones), `ultimo_resultado` (de la última evaluación, por `fecha` y
    después por id) y `evaluacion_vencida` (no `bloqueado`, con
    `fecha_proxima_evaluacion` anterior a hoy) y `historial_estados`: cada
    decisión sobre el estado (`fecha`, `estado_anterior`, `estado_nuevo`,
    `persona_id`, `autor` y `motivo`), la más reciente primero. Los
    proveedores decididos antes de que existiera el historial no lo tienen.
  - Filtros: `nombre` (contiene), `estado`, `tipo_suministro`, `proceso_id`,
    `evaluacion_vencida` y `ultimo_resultado` (`apto`, `condicionado`,
    `no_apto`).
- `evaluaciones_proveedor`: `proveedor_id` (nunca cambia), `fecha` (nunca
  futura), `evaluador_id` (una persona, activa cuando se elige) y las cuatro
  notas de 1 a 5, `calidad`, `plazo`, `servicio` y `documentacion`, son
  obligatorios; `comentario` y `fecha_proxima` (posterior a `fecha`) son
  opcionales.
  - Los registros añaden `puntuacion` (la media de las cuatro notas, con dos
    decimales) y `resultado` (`"Apto"` desde 3,5, `"Condicionado"` desde 2,5,
    `"No apto"` por debajo). Una evaluación nunca cambia el estado del
    proveedor.
  - Registrar la última evaluación del proveedor con `fecha_proxima` lleva
    esa fecha a su `fecha_proxima_evaluacion`; una evaluación anterior
    registrada más tarde no la cambia. Después, el proveedor sigue a la última
    evaluación que tiene `fecha_proxima`: si una actualización cambia esa
    fecha, la toma; si no queda ninguna, conserva la suya. Una escritura que
    no cambia esa fecha mantiene la que se editó en el proveedor.
  - Filtros: `proveedor_id` y `evaluador_id`; las más recientes primero.
- `verificaciones_proveedor` (8.4.2 d): `proveedor_id` (nunca cambia), `fecha`
  (nunca futura), `descripcion` (qué se verificó), `metodo` (`inspeccion`,
  `certificado`, `ensayo`, `revision_documental`, `otro`), `resultado`
  (`conforme`, `no_conforme`) y `verificador_id` (una persona, activa cuando se
  elige) son obligatorios; `no_conformidad_id` (una no conformidad existente) y
  `comentario` son opcionales.
  - Los enumerados se devuelven con su etiqueta en español. Escribir y leer
    `no_conformidad_id` exige el permiso de lectura de las no conformidades: sin
    él, el campo no se devuelve y escribirlo se rechaza (omítelo para conservar el
    vínculo actual).
  - Una verificación no cambia el estado del proveedor, que se puede verificar
    aunque esté bloqueado. Filtros: `proveedor_id`, `verificador_id` y
    `resultado`; las más recientes primero.
- «Hoy» es la fecha local del servidor (`APP_TIMEZONE`).
- Solo en la web: aprobar, condicionar y bloquear (administradores), todas
  las eliminaciones, el filtro `con_procesos` y el PDF de proveedores
  aprobados. Un proveedor con evaluaciones, verificaciones o no
  conformidades nunca se elimina.

Contexto de la organización (cláusulas 4.1, 4.2 y 4.3 de ISO 9001:2026).
`cuestiones_contexto` y `alcances_sgc` comparten un mismo permiso: todos los
roles leen, y solo los tokens de ADMIN o AUDITOR (con el ámbito `write`) crean
y actualizan. Ningún token elimina ni aprueba.

- Los enumerados se devuelven con su etiqueta en español; las escrituras y
  los filtros usan el nombre del miembro.
- `cuestiones_contexto` (4.1): `tipo` (`externa`, `interna`), `categoria`,
  `titulo`, `descripcion`, `efecto` (`positivo`, `negativo`, `neutro`),
  `pertinente` (booleano) y `fecha_identificacion` (nunca futura) son
  obligatorios.
  - `categoria` corresponde al tipo: una cuestión `externa` es `politica`,
    `economica`, `social`, `tecnologica`, `legal` o `ambiental`, y una
    `interna`, `cultura`, `recursos`, `conocimiento`, `desempeno` o
    `estructura`.
  - `justificacion_pertinencia` es obligatoria cuando `pertinente` es
    `false`. `cambio_climatico` (por defecto, `false`) marca las cuestiones
    relacionadas con el cambio climático, pertinentes o no.
  - Opcionales: `responsable_id` (una persona), `fecha_revision` (la próxima
    revisión; nunca anterior a la identificación), `estado` (`vigente` al
    empezar; `superada` cuando deja de aplicar) y `notas`.
  - Los registros añaden `revision_vencida` (`vigente`, con `fecha_revision`
    anterior a hoy) y `riesgos` y `oportunidades`: los ids de los registros
    que citan la cuestión (`cuestion_id`).
  - `superada_en` es el día en que la cuestión pasó a `superada`: lo pone el
    servicio al cambiar `estado` (hoy, y se conserva mientras siga superada),
    lo borra cuando vuelve a `vigente` y nunca se escribe. Una cuestión superada
    antes de que existiera lo devuelve vacío. Cada cambio de `pertinente` o de
    su justificación queda en el historial, inmutable; los registros devuelven
    `historial_pertinencia`, de la más reciente a la más antigua, con `fecha`,
    `persona_id` (la persona vinculada al usuario, si la hay), `autor`,
    `pertinente_anterior`, `pertinente_nueva`, `justificacion_anterior` y
    `justificacion_nueva`.
  - Filtros: `tipo`, `categoria`, `pertinente`, `cambio_climatico`, `estado`,
    `responsable_id` y `revision_vencida`.
- `alcances_sgc` (4.3): las versiones del alcance del SGC.
  - `qms_create` empieza el borrador de la versión siguiente como copia de la
    vigente, con los cambios indicados; la primera versión necesita
    `declaracion` y en ella aplican todos los requisitos. Solo hay un
    borrador a la vez.
  - `qms_update` solo modifica el borrador: una versión `vigente` u `obsoleto`
    nunca cambia.
  - Campos: `declaracion`, `productos_servicios`, `centros`, `notas` y
    `aplicabilidad`, los cambios por requisito, como
    `{"8.3": {"aplica": false, "justificacion": "…"}}`, solo con los
    requisitos y las claves que cambian. Un requisito que no aplica necesita
    una justificación. Los requisitos son los 39 del catálogo, de `4.1` a
    `10.2`, con la numeración de 2026: `6.1.1`, `6.1.2` y `6.1.3` (antes 6.1) y
    `10.1` «Mejora continua» (que absorbe 10.3). Solo se escriben esos códigos:
    `6.1` y `10.3` se rechazan como apartados desconocidos.
  - `procesos` y `documentos` son listas de ids de `procesos` y de
    `documentos` que sustituyen a las que cita el borrador (4.3); la versión
    cubre esos procesos y cita esos documentos. `lineas_productos_servicios` y
    `lineas_centros` son listas de líneas
    `{"nombre": "Latas", "descripcion": "…"}` (el nombre es obligatorio y no se
    repite en la lista; la descripción es opcional; hasta 100 líneas) que
    sustituyen a las actuales; `productos_servicios` y `centros` siguen siendo
    texto libre, conservado en las versiones antiguas. Todo esto se escribe solo
    en borradores: una versión aprobada conserva sus procesos, documentos y
    líneas, y un borrador nuevo copia los de la versión vigente. Un proceso que
    cita una versión no se elimina.
  - `version`, `estado` (`borrador`, `vigente`, `obsoleto`),
    `aprobado_por_id`, `fecha_aprobacion` y `fecha_obsolescencia` nunca se
    escriben. Los registros añaden la `aplicabilidad` completa: cada requisito
    con `aplica` y `justificacion`, y `procesos`, `documentos`,
    `lineas_productos_servicios` y `lineas_centros`. Una versión guardada con la numeración de
    2015 (`6.1`, `10.3`) devuelve los apartados que guardó, sin filas de 2026
    que no guardó; `qms_create` desde ella hereda por la regla de la web (cada
    `6.1.x` toma lo que decía 6.1; `10.1` aplica si aplicaban 10.1 y 10.3, con
    la justificación que guardara cualquiera de los dos, y si no, conserva la
    justificación de cada uno que no aplicaba). Un borrador que
    aún guarda apartados de 2015 se convierte con su primera escritura de
    `aplicabilidad`.
  - Filtro: `estado`.
- `partes_interesadas` (4.2): todos los roles leen, crean y actualizan.
  `nombre` (único) es obligatorio; `necesidades_expectativas`,
  `requisitos_identificados` y `objetivo_estrategico` son texto. Los campos
  del contexto son opcionales: `tipo` (`externa`, `interna`), `pertinente`
  (booleano; `null` es sin evaluar), `responsable_id` (una persona),
  `fecha_revision` (la próxima revisión; una fecha nueva nunca es anterior a
  hoy) y `requisitos_climaticos` (por defecto, `false`).
- `stakeholder_requirements` (4.2 c): los requisitos de cada parte interesada y si
  el SGC los aborda. Mismos permisos que `partes_interesadas`: todos los roles
  leen, crean y actualizan; MCP no elimina. Obligatorios: `stakeholder_id` (una
  parte de `partes_interesadas`), `requirement` (texto), `addressed` (booleano:
  `true` o `false`, nunca `null`; no existe «sin decidir») y `how_addressed`
  (texto: cómo lo aborda el SGC o por qué no). Un dato inválido se rechaza con su
  motivo y no guarda nada. Filtros: `stakeholder_id` y `addressed`. Una parte con
  requisitos no se puede eliminar en la web hasta eliminar los suyos.
  `requisitos_identificados` de la parte no cambia.
- «Hoy» es la fecha local del servidor (`APP_TIMEZONE`).
- Solo en la web: aprobar el alcance (administradores), eliminar un borrador
  del alcance, una cuestión, una parte interesada o uno de sus requisitos, y el PDF del alcance.

Cambios en el SGC (cláusula 6.3 de ISO 9001:2026). `cambios_sgc` y
`tareas_cambio` comparten un mismo permiso: todos los roles leen, y solo los
tokens de ADMIN o AUDITOR (con el ámbito `write`) crean y actualizan. Ningún
token elimina ni cambia el estado de un cambio.

- Los enumerados se devuelven con su etiqueta en español; las escrituras y
  los filtros usan el nombre del miembro.
- `cambios_sgc`: `titulo`, `descripcion`, `origen`, `proposito`,
  `responsable_id` (una persona) y `fecha_propuesta` (nunca futura) son
  obligatorios.
  - `origen` es `revision_direccion`, `no_conformidad`, `auditoria`,
    `riesgo`, `oportunidad`, `cuestion_contexto` u `otro`. Cada origen salvo
    `otro` admite el vínculo con el registro del que nace, y solo ese:
    `accion_revision_id` (una acción de `acciones_revision` del tipo
    `cambio_sgc`), `no_conformidad_id`, `auditoria_id`, `riesgo_id`,
    `oportunidad_id` o `cuestion_id` (una cuestión `vigente` cuando se
    vincula). Para cambiar el origen hay que quitar antes el vínculo.
  - Las consideraciones del apartado 6.3: `proposito` (a), `consecuencias`
    (a), `integridad` (b), `recursos` (c) y `responsabilidades` (d), además de
    `comunicacion` (a quién y cómo). Aprobar el cambio exige las cuatro
    últimas, `fecha_prevista` (la implantación prevista, nunca anterior a la
    propuesta) y al menos una tarea que no esté cancelada.
  - Cada cambio de `fecha_prevista` después de la propuesta se guarda en un
    historial que no se modifica (fecha del cambio, persona, fecha anterior,
    fecha nueva y motivo). `motivo_fecha_prevista` es el motivo: solo se admite
    junto con una nueva `fecha_prevista` y es obligatorio una vez el cambio
    está `aprobado`; no es una columna del cambio.
  - `procesos`, `documentos` y `roles` son listas de ids (`procesos`,
    `documentos`, `roles_responsabilidades`; también documentos retirados) que
    sustituyen a las anteriores. Un rol desconocido se rechaza (`Roles
    desconocidos en «roles»: …`); los roles afectados se cambian en los mismos
    estados que los procesos y los documentos.
  - Lo que se puede escribir depende del estado: un cambio `propuesto` admite
    todos los campos; uno `aprobado`, solo `responsable_id`, `fecha_prevista`
    (que se puede mover, con su motivo, pero no quitar), `comunicacion`, `procesos`,
    `documentos` y `roles`; uno `implantado`, `eficacia_revisada` o `cancelado`, nada.
  - `estado` (`propuesto` al empezar) y los campos de cada etapa
    (`aprobado_por_id`, `fecha_aprobacion`, `fecha_implantacion`, `eficacia`,
    `fecha_eficacia`, `revisor_eficacia_id`, `comentario_eficacia`,
    `motivo_cancelacion`, `fecha_cancelacion`) nunca se escriben. Los
    registros añaden `procesos`, `documentos`, `roles`, `documentos_revisiones`
    (por cada documento afectado, la revisión que implanta el cambio: se indica
    en la web una vez implantado), `historial_fecha_prevista` (el historial de
    la fecha prevista, el más reciente primero) y `fuera_de_plazo` (`aprobado`,
    con `fecha_prevista` anterior a hoy).
  - Filtros: `estado`, `origen`, `responsable_id`, `proceso_id`,
    `documento_id`, `fuera_de_plazo` y `texto` (en el título o la
    descripción).
- `tareas_cambio`: `cambio_id` (nunca cambia), `descripcion`,
  `responsable_id` (una persona) y `fecha_limite` son obligatorios; `estado`
  (`pendiente` al empezar, `en_curso`, `completada`, `cancelada`),
  `fecha_completada` (exactamente cuando la tarea está `completada`; nunca
  futura) y `resultado`. Las tareas se crean y actualizan mientras su cambio
  está `propuesto` o `aprobado`. Los registros añaden `vencida` (`pendiente` o
  `en_curso` después de `fecha_limite`, en un cambio `propuesto` o
  `aprobado`). Filtros: `cambio_id`, `estado`, `responsable_id` y `vencida`.
- «Hoy» es la fecha local del servidor (`APP_TIMEZONE`).
- Solo en la web: aprobar y cancelar un cambio (administradores), registrar
  su implantación, indicar la revisión de cada documento que lo implanta y revisar su eficacia
  (administradores y auditores),
  eliminar un cambio propuesto o una tarea, y los dos PDF (el registro de
  cambios y el plan de cada cambio).

Indicadores de auditoría (cláusula 9.1.1 de ISO 9001): `indicadores_auditoria` es
un registro heredado y ahora un módulo de **solo lectura**, igual que
`registro_auditoria`: `qms_create` y `qms_update` se rechazan antes de llegar al
servicio, `qms_modules` muestra `create` y `update` como falsos y no declara
campos. `qms_list` y `qms_get` siguen devolviendo las entradas existentes. Los
indicadores nuevos se registran como objetivos de calidad (`objetivos_calidad`,
con sus `mediciones_objetivo`).

Registro de auditoría (cláusula 7.5.3 de ISO 9001):

- `registro_auditoria` es un módulo de **solo lectura**. Un módulo de solo
  lectura (`read_only` en el registro) rechaza `qms_create` y `qms_update`
  antes de llegar al servicio («El módulo «registro_auditoria» es de solo
  lectura.») y `qms_modules` muestra `create` y `update` como falsos para
  todos los roles, tengan o no permiso de escritura; tampoco declara campos.
  No existe herramienta de borrado.
- Lo leen el Administrador y el Auditor, con el ámbito `read`. `qms_list` y
  `qms_get` reutilizan `audit_log.list_page` y `audit_log.get`, de modo que los
  filtros, la regla de las filas de `api_tokens` y la redacción de claves
  sensibles son los de la pantalla. Las filas de `api_tokens` no se devuelven
  por MCP (un agente nunca lee credenciales): no salen en el listado ni en el
  total, y `qms_get` de una de ellas responde «no encontrada».
- Cada entrada devuelve `id`, `occurred_at` (ISO 8601, UTC), `actor_user_id`,
  `actor_label`, `channel`, `entity_type`, `entity_id`, `action`, `motivo` y
  `changes`: una lista de `{key, before, after}` con los mismos textos que la
  pantalla (en una creación `before` es nulo; en una baja, `after`). Nunca se
  devuelven las instantáneas en bruto. `motivo` es el motivo escrito al borrar el
  registro: solo lo tienen las entradas `delete` posteriores a su introducción;
  en las demás es nulo. Por MCP nunca se borra: el motivo lo exige el borrado
  definitivo de la web, que solo pueden hacer los administradores.
- Filtros: `entity_type`, `entity_id`, `actor_user_id`, `action` (`create`,
  `update` o `delete`), `date_from` y `date_to` (fechas AAAA-MM-DD inclusivas,
  en UTC). Un valor no válido da un error claro, como en los demás módulos.

## Emisión de un token

Desde una consola de confianza en el servidor (véase
[Tokens de API](operaciones.md#tokens-de-api) en la guía de operaciones, con
todas las opciones):

```bash
venv/bin/flask --app run.py create-api-token --user ana --name "Claude Code" --scope read --scope write --days 90
```

El token (`iso_<prefix>_<secret>`) se imprime una sola vez. Expórtelo en la
máquina que ejecuta el cliente, nunca en un fichero sujeto al control de
versiones:

```bash
export ISO9001_TOKEN='iso_xxxxxxxx_...'
```

Use un usuario dedicado para cada agente, con el rol más bajo que funcione, y
solo `read` cuando el agente no necesite escribir. Revóquelo con
`revoke-api-token`.

## Configuración del servidor

Defina estas variables en el `.env` de la aplicación (la unidad de systemd lo
lee):

| Variable | Valor por defecto | Significado |
|---|---|---|
| `SECRET_KEY`, `DATABASE_URI` | obligatorio | Los ajustes habituales de la aplicación; cambiar `SECRET_KEY` invalida todos los tokens |
| `MCP_HOST` | `127.0.0.1` | Interfaz en la que escucha |
| `MCP_PORT` | `8765` | Puerto en el que escucha |
| `MCP_ALLOWED_HOSTS` | `127.0.0.1:<port>`, `localhost:<port>`, `[::1]:<port>` | Valores de `Host` admitidos, separados por comas; cualquier otro recibe 421. Añada el nombre de host público |
| `MCP_TRUSTED_PROXIES` | `127.0.0.1` | Direcciones de proxy, separadas por comas, cuyo `X-Forwarded-For` se acepta (`forwarded_allow_ips` de uvicorn); `*` se rechaza |
| `ISO9001_MCP_TOKEN` | ninguno | Solo stdio: el token con el que actúa el proceso; no arranca sin uno válido y lo vuelve a comprobar en cada llamada a una herramienta |
| `MCP_TOKEN_RATE_LIMIT` | `120/minute` | Solo HTTP: peticiones por token de API, contadas después de la autenticación |
| `MCP_AUTH_FAILURE_RATE_LIMIT` | `20/minute` | Solo HTTP: autenticaciones *bearer* fallidas por dirección de cliente |
| `RATELIMIT_STORAGE_URI` | `memory://` | Dónde se cuentan ambos límites; lo comparte con la aplicación web (Redis en producción) |

Ejecútelo con la unidad de systemd `iso9001-mcp.service` (cópiela y después
ejecute `daemon-reload`, `enable` y `start`, como indica la cabecera del
fichero), o a mano:

```bash
venv/bin/python -m app.mcp_server --transport http --host 127.0.0.1 --port 8765
```

Al recibir la orden de parada (SIGTERM), el servidor HTTP espera como máximo
5 segundos a que terminen las peticiones abiertas, incluido el flujo GET que
mantiene abierto cada cliente conectado, y después las cierra. Así termina
antes de que systemd lo mate (`TimeoutStopSec=30` en la unidad); los clientes
vuelven a conectarse cuando el servidor arranca de nuevo.

stdio vuelve a autenticar el token configurado en cada llamada a una
herramienta, de modo que revocarlo, dejar que caduque, desactivar a su
propietario o cambiar el rol del propietario surte efecto en la siguiente
llamada (una llamada rechazada devuelve un error de herramienta; el servidor
sigue en marcha).

`qms_list` pagina todos los módulos en la base de datos: el `list_page` de
cada servicio cuenta y obtiene una página con los mismos filtros y el mismo
orden que su `list_` (una prueba comprueba que todos los servicios
registrados lo tienen).

Un token ausente o no válido recibe `401` con `WWW-Authenticate: Bearer`; los
fallos se escriben en el registro de seguridad (prefijo y motivo, nunca el
token). El despliegue en producción necesita su propia autorización.

### Límites de peticiones

El transporte HTTP aplica dos límites, escritos en la notación de `limits`
(una sola tasa, como `120/minute`; un valor que no sea exactamente una tasa de
al menos una petición detiene el servidor al arrancar con el código de salida
2):

- **Por token** (`MCP_TOKEN_RATE_LIMIT`, por defecto `120/minute`): cada
  petición autenticada cuenta para su token. Por encima del límite, la
  petición recibe `429` y el registro de seguridad anota
  `API_TOKEN_RATE_LIMITED | prefix=<prefix> | ip=<address>`.
- **Por dirección, tokens fallidos** (`MCP_AUTH_FAILURE_RATE_LIMIT`, por
  defecto `20/minute`): cada autenticación *bearer* fallida (ausente, mal
  formada, desconocida, revocada, caducada...) cuenta para la dirección del
  cliente, después de buscar el token, con un único incremento atómico, de
  modo que los intentos en paralelo no pueden sobrepasarlo. Una vez que una
  dirección supera el límite, sus peticiones fallidas reciben `429` en lugar
  de `401` y el registro de seguridad anota `MCP_AUTH_RATE_LIMITED | ip=<address>`
  junto a la línea habitual `API_TOKEN_AUTH_FAILED`. Este límite nunca rechaza
  un token válido desde la misma dirección; solo lo hace su propio límite por
  token. Las peticiones sin dirección de cliente comparten un mismo contador
  de fallos (`-`).

Un rechazo es un `429` con una cabecera `Retry-After` (en segundos) y el
cuerpo `{"error": "Demasiadas solicitudes. Inténtelo de nuevo más tarde."}`.
Las peticiones por debajo de ambos límites se comportan exactamente igual que
sin ellos. Las ventanas son deslizantes cuando el almacenamiento lo admite
(memoria y Redis lo admiten) y fijas en caso contrario, y se cuentan en
`RATELIMIT_STORAGE_URI` con las claves `iso9001:mcp:token:<prefix>` e
`iso9001:mcp:auth-fail:<address>`; la dirección es la que resuelve uvicorn,
así que, detrás de Traefik, mantenga `MCP_TRUSTED_PROXIES` correcto o todos
los clientes compartirán el cupo del proxy.

Los límites fallan en abierto (*fail open*): si el almacenamiento deja de
responder (Redis caído), las peticiones se atienden sin límites y el
registrador `app.mcp_server.rate_limit` escribe un aviso con el tipo de error
(nunca el URI del almacenamiento), más una línea informativa cuando el
almacenamiento vuelve a responder. Un almacenamiento `redis://` o `rediss://`
cuyas `RATELIMIT_STORAGE_OPTIONS` no incluyan `socket_connect_timeout` /
`socket_timeout` recibe un segundo para cada uno, de modo que un Redis
bloqueado retrasa una petición alrededor de un segundo en lugar del tiempo de
espera de TCP. Un `RATELIMIT_STORAGE_URI` inutilizable (esquema desconocido,
mal formado, controlador no instalado) detiene el servidor al arrancar con el
código de salida 2 y un mensaje sin sus credenciales.

stdio no tiene límites de peticiones: se ejecuta en local con un único token
configurado, así que quien puede iniciarlo ya tiene acceso al propio servidor.

## Enrutamiento con Traefik

El servidor habla HTTP sin cifrar en `127.0.0.1:8765`; Traefik termina TLS.
Encamine una ruta o un subdominio a esa dirección y conserve la cabecera
`Host` original (el comportamiento por defecto de Traefik):

- Ruta: `PathPrefix(`/mcp`)` en el host del SGC, URL del servicio `http://127.0.0.1:8765`.
- Subdominio: `Host(`mcp.qms.example.com`)`, la misma URL del servicio.

Traefik se ejecuta en la misma máquina, así que su conexión procede de
`127.0.0.1` y el valor por defecto de `MCP_TRUSTED_PROXIES` es correcto: el
registro de seguridad anota entonces el cliente real a partir de
`X-Forwarded-For`. Esa cabecera no tiene efecto en las peticiones de ningún
otro par. Si el proxy se ejecuta en otra máquina, incluya su dirección en
`MCP_TRUSTED_PROXIES`.

A continuación, defina `MCP_ALLOWED_HOSTS` con el nombre de host público (por
ejemplo, `MCP_ALLOWED_HOSTS=qms.example.com`) y reinicie la unidad. La URL del
cliente es `https://<host>/mcp`. Nunca exponga el puerto 8765 sin TLS: el
token *bearer* viaja en una cabecera.

## Configuración de los clientes

Sustituya `https://qms.example.com/mcp` por su URL. Todos los clientes remotos
envían `Authorization: Bearer <token>`.

### Claude Code

```bash
claude mcp add-json --scope user iso9001 \
  '{"type":"http","url":"https://qms.example.com/mcp","headers":{"Authorization":"Bearer ${ISO9001_TOKEN}"}}'
```

Las comillas simples mantienen literal `${ISO9001_TOKEN}`: Claude Code guarda
el marcador de posición y lo expande desde el entorno al conectarse, de modo
que el token nunca llega a `~/.claude.json`. Lo siguiente también funciona,
pero la shell expande antes la variable y el token se guarda en texto plano:

```bash
claude mcp add --transport http iso9001 https://qms.example.com/mcp \
  --header "Authorization: Bearer ${ISO9001_TOKEN}"
```

Evite `--scope project`: escribe `.mcp.json` en el repositorio (y necesita una
aprobación por proyecto).

Como alternativa, stdio local (el token se lee una sola vez al arrancar):

```bash
claude mcp add iso9001-local --transport stdio --env ISO9001_MCP_TOKEN="$ISO9001_TOKEN" \
  -- /path/to/iso9001/venv/bin/python -m app.mcp_server --transport stdio
```

### Codex

`~/.codex/config.toml`:

```toml
[mcp_servers.iso9001]
url = "https://qms.example.com/mcp"
bearer_token_env_var = "ISO9001_TOKEN"
```

### Pi

`~/.pi/agent/mcp.json` (o un `.pi/mcp.json` de proyecto):

```json
{
  "mcpServers": {
    "iso9001": {
      "url": "https://qms.example.com/mcp",
      "headers": { "Authorization": "Bearer ${ISO9001_TOKEN}" }
    }
  }
}
```

Pi llama a las herramientas MCP desde su modo de código por defecto
(`mcp__iso9001__qms_modules`). `pi -p` lee un `.pi/mcp.json` de proyecto, pero
`pi mcp list` lo ignora hasta que el proyecto se marca como de confianza.

### OpenCode

`opencode.json`:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "iso9001": {
      "type": "remote",
      "url": "https://qms.example.com/mcp",
      "enabled": true,
      "headers": { "Authorization": "Bearer {env:ISO9001_TOKEN}" }
    }
  }
}
```

`opencode mcp list` muestra si se ha conectado. Para las ejecuciones puntuales
(`opencode run`), cierre la entrada estándar (`< /dev/null`); una ejecución que
se quedó esperándola nunca llegó al servidor.

### OpenClaw

```json
{
  "mcp": {
    "servers": {
      "iso9001": {
        "transport": "streamable-http",
        "url": "https://qms.example.com/mcp",
        "headers": { "Authorization": "Bearer ${ISO9001_TOKEN}" }
      }
    }
  }
}
```

`openclaw mcp probe iso9001` enumera las herramientas. `openclaw agent` se
ejecuta a través de la pasarela (*gateway*), que lee su propia configuración;
añada `--local` para usar directamente la configuración anterior.

### Claude Desktop

Claude Desktop solo inicia procesos locales, así que use `mcp-remote` como
puente. Mantenga el token fuera de la lista de procesos con un fichero de
cabeceras (un `Name: value` por línea, modo `600`):

```bash
umask 077
printf 'Authorization: Bearer %s\n' "$ISO9001_TOKEN" > ~/.iso9001-mcp-headers
```

`claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "iso9001": {
      "command": "npx",
      "args": [
        "-y", "mcp-remote", "https://qms.example.com/mcp",
        "--transport", "http-only",
        "--header-file", "/home/you/.iso9001-mcp-headers"
      ]
    }
  }
}
```

### stdio local (cualquier cliente que lance una orden)

```json
{
  "mcpServers": {
    "iso9001-local": {
      "command": "/path/to/iso9001/venv/bin/python",
      "args": ["-m", "app.mcp_server", "--transport", "stdio"],
      "cwd": "/path/to/iso9001",
      "env": { "ISO9001_MCP_TOKEN": "<paste the token here>" }
    }
  }
}
```

### Estado de la verificación

- **Claude Code**: conectado a producción mediante Streamable HTTP con un
  token personal, según informó el responsable del mantenimiento
  (2026-10-06).
- **Codex 0.157, OpenCode 1.18, Pi 1.0, OpenClaw 2026.7 y Claude Code**: los
  fragmentos anteriores (con una URL local) se conectaron a un servidor local
  construido a partir de `main@69bcfa7` y llamaron a `qms_modules` con un
  token de solo lectura, cada uno mediante su orden habitual de ejecución
  puntual; el registro del servidor anotó las llamadas (2026-10-06). El
  marcador de posición `${...}` o `{env:...}` de cada cliente se expandió
  desde el entorno.
- **Claude Desktop mediante `mcp-remote`**: sin probar (no hay versión para
  Linux); las opciones `--header` / `--header-file` siguen la documentación de
  `mcp-remote` v0.14.3.

El servidor no tiene estado: no envía `Mcp-Session-Id` y responde con JSON.

## Prueba de humo

Para cada cliente, después de configurarlo con un token `read` de un usuario
que pueda leer no conformidades:

1. **Claude Code:** `claude mcp list` muestra `iso9001` conectado; pídale que
   ejecute `qms_modules` y que después enumere las no conformidades.
2. **Codex:** `codex mcp list` muestra el servidor; pídale que llame a
   `qms_modules`.
3. **Pi:** abra el panel MCP (`/mcp`) y compruebe las seis herramientas
   `qms_*`; llame a `qms_modules`.
4. **OpenCode:** `opencode mcp list` muestra `iso9001` conectado; llame a
   `qms_modules`.
5. **OpenClaw:** compruebe que el servidor aparece con las seis herramientas;
   llame a `qms_modules`.
6. **Claude Desktop:** reinícielo, compruebe que el icono de herramientas
   incluye `iso9001` y pídale los módulos.

A continuación, una sola vez, con un token `write` de un usuario de prueba:
cree una no conformidad, léala con `qms_get` y confirme que la fila de
auditoría tiene el canal `mcp`. Un token incorrecto debe dar `401` (por
ejemplo, `curl -i -X POST https://qms.example.com/mcp` sin cabecera).
