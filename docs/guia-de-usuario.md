# Guía de usuario

Versión en inglés: [User guide](user-guide.md).

Esta guía está dirigida a las personas que usan el SGC ISO 9001 desde un
navegador web: personal de calidad, responsables y auditores. Explica cada
pantalla, lo que se puede hacer en ella según el rol y las reglas que aplica
el sistema. Abarca los requisitos del sistema de gestión de la calidad de ISO
9001:2026 que la aplicación registra.

La guía cita los textos de la interfaz exactamente, en negrita: por ejemplo,
**No conformidades**. La sección [Términos](#términos), al final, explica
algunos términos con un significado propio en la aplicación.

Documentación técnica:

- la instalación y la administración del servidor, en la
  [guía de operaciones](operaciones.md);
- el servidor MCP para agentes de IA, en la [guía del servidor MCP](mcp.md);
- la arquitectura, la matriz de permisos y las reglas de estado, en la
  [capa de servicios](architecture/services.md) (en inglés, para
  desarrolladores).

## Contenido

- [Liderazgo y alta dirección](#liderazgo-y-alta-dirección)
- [Pedidos y contratos](#pedidos-y-contratos)
- [Producción y servicio](#producción-y-servicio)
- [Liberación](#liberación)
- [Infraestructura y mantenimiento](#infraestructura-y-mantenimiento)
- [Ambiente de los procesos](#ambiente-de-los-procesos)
- [Controles operacionales](#controles-operacionales)
- [Equipos y calibraciones](#equipos-y-calibraciones)
- [Conocimientos y lecciones](#conocimientos-y-lecciones)
- [Plan de comunicación](#plan-de-comunicación)
- [Inicio de sesión y cuenta](#inicio-de-sesión-y-cuenta)
- [Uso de las pantallas](#uso-de-las-pantallas)
- [Roles y acceso](#roles-y-acceso)
- [Panel de control](#panel-de-control)
- [Usuarios](#usuarios)
- [Registro de auditoría](#registro-de-auditoría)
- [Configuración](#configuración)
- [Personas y competencia](#personas-y-competencia)
- [No conformidades y acciones correctivas](#no-conformidades-y-acciones-correctivas)
- [Confirmaciones de lectura](#confirmaciones-de-lectura)
- [Sesiones de sensibilización](#sesiones-de-sensibilización)
- [Control de documentos](#control-de-documentos)
- [Programa de auditoría, auditorías y hallazgos](#programa-de-auditoría-auditorías-y-hallazgos)
- [Contexto de la organización](#contexto-de-la-organización)
- [Partes interesadas](#partes-interesadas)
- [Alcance del SGC](#alcance-del-sgc)
- [Procesos](#procesos)
- [Riesgos y oportunidades](#riesgos-y-oportunidades)
- [Objetivos de la calidad](#objetivos-de-la-calidad)
- [Cambios en el SGC](#cambios-en-el-sgc)
- [Diseño y desarrollo](#diseño-y-desarrollo)
- [Proveedores externos](#proveedores-externos)
- [Revisión por la dirección](#revisión-por-la-dirección)
- [Clientes, reclamaciones y satisfacción](#clientes-reclamaciones-y-satisfacción)
- [Mejoras](#mejoras)
- [Otros registros](#otros-registros)
- [Informes y notificaciones por correo electrónico](#informes-y-notificaciones-por-correo-electrónico)
- [Términos](#términos)

## Liderazgo y alta dirección

En **Liderazgo → Liderazgo** (`/liderazgo/`), conserva evidencia del compromiso de
la dirección y del enfoque al cliente (5.1). Todos los roles consultan;
administradores y auditores registran evidencias, también mediante MCP.

1. En **Roles y responsabilidades**, marca **Alta dirección** en los roles que
   correspondan. La marca empieza desactivada, también en los roles existentes.
   Asigna esos roles desde la ficha de cada persona.
2. En **Liderazgo → Alta dirección**, comprueba las personas activas que desempeñan
   al menos uno de esos roles. Las personas desactivadas no aparecen.
3. Pulsa **Registrar evidencia** e indica fecha no futura, persona de alta dirección,
   apartado **5.1.1 a–j**, **Promover la cultura de la calidad y el comportamiento
   ético** (5.1.1, sin letra) o **5.1.2 a–c** y descripción. Puedes añadir **Documento o
   referencia (opcional)** y cualquier número de citas a revisiones por la dirección,
   comunicaciones realizadas y objetivos de calidad existentes. La referencia es
   texto, como en los registros de ejecución: no sube ni sustituye un archivo.

La actividad de la persona y su rol se comprueban al registrar, no históricamente
para la fecha indicada. Se permiten fechas anteriores y repeticiones. Cambios
posteriores en la persona o el rol no alteran las evidencias guardadas. Los registros
citados quedan protegidos del borrado; una cita no cambia su estado ni implica aprobación.

El filtro por persona del listado ofrece la alta dirección actual y a quien tenga
evidencias registradas, aunque ya no desempeñe un rol de alta dirección o esté
desactivado.

**Las evidencias no se editan ni eliminan.** Solo un Administrador desde la web
puede **Anular evidencia**, con motivo obligatorio. La anulación tampoco se modifica:
el original y el motivo permanecen visibles. Cada alta y anulación deja auditoría
con el usuario y el canal de registro.

**Cobertura por apartado** muestra los catorce apartados (el de cultura de la calidad y comportamiento ético, entre 5.1.1 j y 5.1.2 a), su número de evidencias
no anuladas y la última por fecha (en empate, la última registrada). No es una
declaración automática de cumplimiento. La lista filtra por apartado y persona;
los valores desconocidos no filtran. Las revisiones citadas conservan sus propios
permisos: un lector sin acceso ve su identificador, no su contenido.

## Pedidos y contratos

En **Operación → Pedidos y contratos** (`/pedidos/`), registra un pedido, contrato
u oferta aceptada con código interno único (hasta 50 caracteres), cliente,
fecha de recepción no futura y requisitos obligatorios. Referencia del cliente,
requisitos de entrega y posventa son opcionales. Filtra por estado, tipo o cliente.
Todos consultan; administradores y auditores crean y editan borradores.

**Revisar requisitos** corresponde solo a administradores web con persona activa
vinculada. Revisa las cinco comprobaciones de 8.2.3: cliente, entrega y posventa,
no declarados pero necesarios, legales y propios; cada una tiene resultado
**cumple**, **no cumple** o **no aplica**, y nota opcional. Aceptar requiere que
ninguna sea «no cumple» y que **Diferencias resueltas** sea **Sí**. Sin declaración
documentada del cliente, registra su confirmación con fecha no futura y medio.
Se conservan resultado aceptado/rechazado, persona revisora y fecha de hoy del
servidor; no puedes cambiarlos. No se exige separación entre autor y revisor.

Solo el pedido cuya **última** revisión está aceptada está **comprometido**.
Una revisión revisada es de solo lectura. **Nueva revisión**, tras aceptación o
rechazo, exige motivo y a quién se ha comunicado el cambio; abre el siguiente
número (1, 2, …) pendiente de revisión y deja las anteriores inmutables. Solo
la última sin revisar se edita. La identidad comercial queda fija tras la primera
revisión; los requisitos cambiados se guardan en la nueva. La cancelación exige
motivo y administrador web y congela el pedido. Solo un administrador web elimina
un pedido no cancelado con una única revisión sin revisar. Clientes y revisores
citados quedan protegidos del borrado. MCP mantiene borradores y consulta las
revisiones y sus revisiones de requisitos, pero nunca decide, cancela ni elimina.
En la ficha, **Editar vínculos** permite citar comunicaciones realizadas del módulo
7.4 y reclamaciones existentes del mismo cliente. Administradores y auditores
pueden cambiar estos conjuntos incluso después de aceptar; un pedido cancelado
es de solo lectura. Elige «Sin comunicaciones» o «Sin reclamaciones» para vaciar,
sin combinar esa opción con registros. Los vínculos son evidencia: no cambian
los requisitos ni sustituyen una revisión. Las reclamaciones y comunicaciones
citadas quedan protegidas del borrado; las comunicaciones realizadas nunca se eliminan.
La ficha lista también las órdenes de producción que citan el pedido, sin editarlas.

## Producción y servicio

En **Producción y servicio** (`/produccion/`), crea una orden de producción o
servicio con código propio único, descripción y proceso obligatorio. Puedes añadir
cliente, versión exacta aprobada de una salida del diseño, lote o referencia,
responsable y fechas previstas (fin no anterior al inicio). No necesitas números de serie.
El **Pedido aceptado** es opcional: una nueva cita exige un pedido comprometido
y, si indicas cliente, debe ser el mismo. Puedes conservar una cita existente
si después el pedido vuelve a pendiente, se rechaza o se cancela; también puedes
quitarla. La ficha enlaza al pedido y muestra su estado actual. Los pedidos citados
por producción no se pueden eliminar.

Las condiciones controladas enlazan revisiones documentales exactas aprobadas o
vigentes que puedas consultar, equipos actualmente aptos y personas activas.
Puedes sustituir o vaciar cada conjunto mientras la orden esté planificada o en curso.
Los vínculos ya guardados se conservan si cambian la vigencia, aptitud o actividad;
la ficha muestra la aptitud actual y oculta los datos de revisiones restringidas.
La aplicabilidad de 8.5.1 y 8.5.2 se lee del alcance aprobado, sin modificarlo.

Todos los roles consultan; administradores y auditores crean, editan e inician o
terminan órdenes. Solo desde la web: **planificada → en curso → terminada**,
o **planificada/en curso → cancelada** con motivo obligatorio. Terminada y
cancelada no admiten cambios en la orden. Solo un administrador puede eliminar una
orden planificada sin registros, incluidos sus vínculos; queda su instantánea auditada.

**Terminar una orden nunca equivale a liberar el producto.** «Terminada» significa
trabajo terminado, NO autorización de entrega. La liberación (8.6) es independiente
y dispone de un registro con autorización independiente. No necesitas registros para terminar una orden.
Las actividades posteriores a la entrega se registran en **Posventa** (8.5.5).

### Actividades de posventa (8.5.5)

En **Posventa** (`/produccion/posventa/`), registra obligación o descripción, tipo
(garantía, mantenimiento, asistencia técnica, retirada/reciclaje, servicio complementario
u otra), persona responsable activa al elegirla y fecha prevista obligatoria. Puedes
indicar el origen del requisito (legal, contractual, comentarios del cliente…) y citar
cliente, reclamación, NC y varias órdenes existentes. Los nuevos vínculos requieren
órdenes no canceladas; los existentes se conservan. Para vaciar, elige «Sin órdenes»;
combinarlo con una orden se rechaza. Se conservan responsables desactivados ya citados.

Todos consultan; administradores y auditores crean y editan pendientes. Solo en la web,
**Registrar realización** exige fecha no futura, resultado y evidencia textual o referencia
(no archivo); **Anular actividad** exige fecha no futura y motivo. Realizadas y anuladas
son de solo lectura. Solo un administrador web elimina pendientes sin órdenes vinculadas.
Las citas quedan protegidas del borrado. Filtra por estado, tipo, cliente, responsable o
**Vencidas**: pendiente con fecha prevista anterior a hoy; vencer hoy no cuenta.
MCP consulta todo el historial y crea/edita pendientes, pero no realiza, anula ni elimina.
**Ninguna actividad modifica las órdenes ni libera producto (8.6).**

### Propiedad de clientes y proveedores (8.5.3)

En **Propiedad de terceros** (`/produccion/propiedad/`), filtra por tipo de dueño,
estado, cliente o proveedor. Para recibir propiedad, elige **exactamente un dueño**
(cliente o proveedor) e indica identificación, descripción, fecha de recepción no
futura, persona responsable activa, ubicación y estado en la recepción. Referencia
 o serie y órdenes son opcionales; los nuevos vínculos requieren órdenes no canceladas.
Los vínculos existentes se conservan aunque la persona se desactive o la orden se cancele.
Para vaciar las órdenes, selecciona «Sin órdenes».

Todos los roles consultan; administradores y auditores registran y editan la custodia.
Desde la ficha, **Registrar devolución o baja** requiere fecha no futura y nota.
Devuelta y dada de baja son de solo lectura, pero aún admiten incidencias.
Cada incidencia es inmutable: fecha no futura, tipo (pérdida, daño, no apta para su
uso u otra), descripción y **notificación obligatoria al dueño**, con fecha igual
 o posterior a la incidencia y no futura, y medio/referencia. No se admite notificación
pendiente. Puedes citar una reclamación y/o NC existente; no se crean automáticamente.
Solo un administrador web elimina propiedad en custodia sin incidencias ni órdenes.
Las citas se conservan mediante restricciones de borrado. MCP no devuelve, da de baja
ni elimina. **Ninguna operación libera el producto (8.6).**

### Cambios de producción (8.5.6)

Desde **Cambios de producción** (`/produccion/cambios/`), consulta el historial
por estado u orden. Cada ficha de orden enumera los cambios que la afectan.
Administradores y auditores proponen y editan cambios **propuestos**: motivo,
descripción, acciones y al menos una orden no cancelada (también terminadas).
Puedes citar un cambio del diseño autorizado y/o un cambio del SGC en cualquier
estado. Completa la **Revisión de los resultados** antes de autorizar.

Solo un administrador desde la web, con persona vinculada distinta de **todos**
los responsables de las órdenes afectadas, puede **Autorizar cambio** o
**Rechazar cambio**. Rechazar requiere motivo. Autorizados y rechazados son
inmutables; ningún cambio se elimina, ni siquiera propuesto: recházalo.
Las órdenes, cambios citados y persona que autoriza quedan protegidos del borrado.
El registro conserva la autorización, pero **no bloquea transiciones de las órdenes
ni libera el producto**. MCP solo crea, consulta, lista y actualiza propuestas.

### Ejecución, control y preservación

En la ficha de la orden, **Registros de ejecución y control** y **Preservación**
muestran el historial por fecha e identificador, más reciente primero. Todos los roles
consultan; administradores y auditores añaden registros. Nunca se editan ni eliminan:
si necesitas corregir una evidencia, registra otra con la referencia a la anterior.

- Ejecución/control: solo en curso. Elige inspección/control, medición, verificación
  de condiciones u otra; indica fecha no futura, persona activa, descripción, resultado
  (conforme/no conforme) y evidencia o referencia textual (no archivo). Si no es conforme,
  enlaza una NC existente o indica las acciones; no se abre una NC automáticamente.
- Equipo opcional: debe estar apto en la fecha del registro. Se usa la última comprobación
  de esa fecha o anterior; si hay varias, la de mayor identificador. El vencimiento es
  inclusivo. Se respeta la retirada actual, pues no existe historial fechado de retirada.
- Preservación: en curso o terminada, para documentar también el almacenamiento posterior.
  Indica fecha no futura, persona activa, condición/descripción, resultado y aspecto:
  identificación, manipulación (incluido control de contaminación), embalaje, almacenamiento,
  transporte (incluida transmisión), protección u otro. Puedes enlazar una NC existente.
- Las órdenes canceladas no admiten registros. Las personas, equipos y NC citados se
  conservan: no puedes eliminarlos mientras sigan referenciados. Las citas no cambian
  cuando una persona se desactiva o un equipo pierde aptitud.


## Liberación

En **Liberación** (`/liberacion/`), todos los roles consultan el registro y filtran
por estado, orden, cliente de la orden o **Con concesión** (también **Sin concesión**).
Los valores de filtro desconocidos se ignoran. Administradores y auditores crean un
**borrador** sobre exactamente una orden terminada; no puede cambiar de orden.
Se heredan cliente, lote y trazabilidad. Solo puede existir una liberación no
rechazada por orden. Las notas son opcionales y la ficha de la orden enlaza sus liberaciones.

Añade verificaciones con **Criterio**, **Resultado** (conforme/no conforme),
**Evidencia o referencia** textual, **Persona** activa al elegirla y **Fecha** no
futura (se admiten fechas anteriores a la orden). Mientras sea borrador, administradores
y auditores pueden editar y eliminar verificaciones; se conserva una persona ya
citada si después se desactiva. Solo un administrador web elimina el borrador junto
con sus verificaciones; todas las escrituras dejan auditoría y las citas están protegidas.
Una liberación decidida y sus verificaciones son inmutables y nunca se eliminan.

### Autorizar o rechazar

Solo un **administrador por web**, con una **persona vinculada activa distinta del
responsable de la orden**, puede decidir desde la ficha de un borrador. Se conserva
la persona, el usuario y la fecha de hoy, que no puedes modificar. La autorización
requiere al menos una verificación y que todas sean **conformes**, salvo concesión.
Una orden que haya dejado de estar terminada no se puede autorizar.

Para autorizar **Con concesión**, marca la casilla e indica un motivo y la persona
activa que la aprueba. Esta puede ser la misma persona que decide la liberación:
es la autoridad pertinente. Puedes registrar una concesión aunque todas las
verificaciones sean conformes. La aprobación del cliente es opcional, pero debes
indicar **fecha no futura y medio/referencia juntos**, o dejar ambos vacíos.
Los datos de concesión no se aceptan si no marcas la casilla.

Para **rechazar**, indica el motivo. La liberación queda conservada y puedes crear
otra sobre la misma orden. Ni una autorización ni un rechazo se pueden editar,
eliminar o volver a decidir; tampoco sus verificaciones. La ficha de la liberación
y la de la orden muestran la decisión, quién la tomó, la concesión y la aprobación
del cliente. Las personas citadas y el usuario de la decisión están protegidos
frente al borrado; puedes desactivar una persona sin perder la trazabilidad.

**Tener borrador o verificaciones no autoriza la entrega. Ninguna decisión cambia
la orden.** MCP crea, consulta, lista y edita borradores; para verificaciones solo
crea, consulta y lista, nunca edita, elimina ni decide.

## Infraestructura y mantenimiento

En **Apoyo → Infraestructura** (`/infraestructura/`), registra los
recursos que dan soporte a los procesos (7.1.3): código único, nombre y tipo
(**Edificio**, **Equipo de proceso**, **Hardware/software**, **Transporte** o
**TIC**), ubicación, responsable y procesos soportados. La persona responsable
es opcional y debe estar activa al elegirla; el vínculo histórico se conserva
si después se desactiva. La selección de procesos sustituye el conjunto anterior;
no modifica el texto de recursos del proceso.

Indica una frecuencia de mantenimiento en texto libre y una próxima fecha
explícita. La lista permite filtrar por código, tipo, estado, mantenimiento
(**Vencidos** o **No vencidos**) y proceso; ignora valores de selector
desconocidos. Un elemento no retirado figura **Vencido** desde el día siguiente
a su próxima fecha, sin generar notificaciones; el panel de control los cuenta
en la tarjeta **Infraestructura**.

En la ficha, pulsa **Registrar mantenimiento**:
1. Indica fecha (no futura ni anterior al último mantenimiento), tipo
   **Preventivo** o **Correctivo**, resultado y quién lo realizó.
2. Añade evidencia o referencia obligatoria, como el parte de intervención;
   no se adjuntan ficheros. **No conforme** exige explicar las acciones realizadas,
   incluso si se cita una no conformidad.
3. Si procede, elige manualmente una **no conformidad ya existente**. Es opcional:
   registrar un mantenimiento no crea ninguna no conformidad automáticamente.
4. Indica la nueva próxima fecha, posterior a la intervención. Se conserva en
   el historial y actualiza la ficha en la misma transacción, con auditoría de
   ambos registros; nunca se calcula a partir de la frecuencia.

El historial es inmutable en web y MCP: un error se rectifica mediante una nueva
intervención, sin editar ni borrar la anterior. Se admiten varias el mismo día,
ordenadas por identificador. Una **retirada** impide nuevos mantenimientos y
conserva el historial. Todos consultan; Administrador y Auditor mantienen y
registran. Solo Administrador puede eliminar elementos sin historial; con
historial, retíralos. Las personas y no conformidades citadas quedan protegidas
frente al borrado. La organización conserva la responsabilidad de realizar el
mantenimiento y custodiar la evidencia. El ambiente para la operación de los
procesos se registra por separado en el apartado siguiente (7.1.4).

## Ambiente de los procesos

En **Apoyo → Ambiente de los procesos** (`/ambiente/`), conserva las
condiciones necesarias para operar cada proceso (7.1.4). Todos consultan;
Administrador y Auditor crean, editan, retiran y registran comprobaciones.

1. Pulsa **Nueva condición**. Elige exactamente un **Proceso** y un **Factor**:
   **Físico**, **Social** o **Psicológico**.
2. Indica **Descripción**, **Criterio de aceptación**, **Frecuencia de comprobación**
   en texto libre y **Próxima comprobación**, todos obligatorios. La persona
   **Responsable** es opcional y debe estar activa al elegirla; se conserva el
   vínculo si después se desactiva.
3. Desde la ficha, pulsa **Registrar comprobación** e indica fecha no futura ni
   anterior a la última registrada, resultado **Conforme** o **No conforme**,
   quién la realizó y evidencia o referencia textual obligatoria (no un fichero).
   **No conforme** exige explicar las acciones realizadas. No hay cita de NC.
4. Indica la **Nueva próxima fecha**, obligatoria y posterior a la comprobación.
   Se conserva en el historial y actualiza la condición en la misma transacción
   auditada. Nunca se calcula a partir de la frecuencia.

La lista filtra por proceso, factor, estado y plazo; ignora selectores desconocidos.
**Vencida** significa no retirada con próxima fecha anterior a hoy: la fecha es
válida durante todo ese día. No se envían notificaciones. La ficha del proceso
muestra sus condiciones con enlaces; no cambia su texto de recursos.

El historial es inmutable en web y MCP: no se edita ni elimina. Para rectificar,
registra otra comprobación; se admiten varias el mismo día, por orden de registro.
Una condición **Retirada** conserva el historial y no admite comprobaciones nuevas.
Solo Administrador web elimina condiciones sin historial; con historial, retíralas.
Los procesos y personas citados no se pueden eliminar, incluso tras la retirada.
La organización decide la suficiencia de los criterios, realiza las comprobaciones
y custodia la evidencia; registrar condiciones no prueba que se hayan comprobado.

## Controles operacionales

En **Operación → Controles operacionales** (`/controles/`), conserva el plan de
control de cada proceso (8.1). Todos consultan; Administrador y Auditor crean,
editan, retiran y registran ejecuciones. También puedes abrir los controles desde
la ficha del proceso o pulsar allí **Nuevo control**.

1. Elige exactamente un **Proceso** e indica **Qué se controla**, el **Criterio
   de aceptación del control**, la **Frecuencia** libre, el **Registro esperado**
   en texto y la **Próxima fecha**, todos obligatorios. **Responsable** es opcional
   y debe ser una persona activa al elegirla; su vínculo se conserva si después
   se desactiva. El formulario muestra los criterios existentes de los procesos
   como referencia de solo consulta; la ficha muestra los del proceso elegido.
   No se modifican los criterios ni las columnas del proceso.
2. Desde la ficha, pulsa **Registrar ejecución**. Indica una fecha no futura ni
   anterior a la última ejecución, resultado **Conforme** o **No conforme**,
   quién la realizó y evidencia o referencia textual obligatoria (no un fichero).
   **No conforme** exige explicar las acciones realizadas. Puedes citar una
   **No conformidad existente**, elegida manualmente; nunca se crea una NC
   automáticamente y la cita no modifica la NC.
3. Indica la **Nueva próxima fecha**, obligatoria y posterior a la ejecución.
   Se conserva en el historial y actualiza y audita el control en la misma
   transacción. No se calcula a partir de la frecuencia.

La lista filtra por proceso, estado y plazo; ignora selectores desconocidos.
**Vencido** significa no retirado con próxima fecha anterior a hoy: la fecha es
válida durante todo ese día. No se envían notificaciones.

El historial es inmutable en web y MCP: no se edita ni elimina. Para rectificar,
registra otra ejecución; se admiten varias el mismo día, por orden de registro.
Un control **Retirado** conserva el historial y no admite ejecuciones nuevas.
Solo Administrador web elimina controles sin historial; con historial, retíralos.
Los procesos, personas responsables y NC citados no se pueden eliminar, incluso
tras la retirada. La organización define criterios suficientes, realiza los
controles y custodia la evidencia; un plan sin ejecuciones no demuestra su cumplimiento.

## Equipos y calibraciones

En **Apoyo → Equipos y calibraciones** (`/equipos/`), registra el código
único del equipo, nombre, número de serie, ubicación, uso previsto y responsable.
Para cumplir 7.1.5, la ficha también describe **Identificación del estado de
calibración** (qué etiqueta lleva el equipo y dónde se coloca) y **Medidas de
protección** (almacenamiento, manipulación, precintos frente a ajustes, daños
o deterioro). Ambos campos son opcionales y se editan donde el resto de la ficha;
si están vacíos, la ficha muestra «Sin registrar».
Todos los roles consultan; Administrador y Auditor registran y modifican;
solo Administrador elimina equipos que todavía no tengan comprobaciones.

La lista muestra el estado de cada equipo (**Apto**, **No apto · fuera de
servicio**, **Vencido**, **Sin comprobar** o **Retirado**) y permite filtrar por
código y por estado. El panel de control cuenta en la tarjeta **Equipos de
seguimiento y medición** los equipos en uso vencidos, no aptos o sin comprobar.

En la ficha, pulsa **Registrar comprobación**:
1. Indica la fecha (no futura), el tipo **Calibración** o **Verificación**,
   el resultado y la persona o laboratorio que la realiza.
2. Describe el patrón o la referencia de trazabilidad y, si existe,
   la referencia del certificado (texto). Opcionalmente, selecciona el
   **Certificado PDF** antes de guardar: solo PDF, validado por contenido,
   máximo **20 MB**. También se puede registrar sin fichero.
3. Si es **Apto**, indica la próxima fecha, posterior a la comprobación.
   El equipo sigue apto durante todo ese día; al siguiente figura vencido.
4. Si es **No apto**, deja vacía la próxima fecha y explica la validez de
   las mediciones anteriores y las acciones sobre las salidas afectadas.
   El equipo queda **No apto · fuera de servicio** automáticamente.
5. Responde **Etiqueta de estado actualizada** y **Protección intacta** con
   **Sí** o **No**; ambas son obligatorias en toda comprobación nueva. Si alguna
   respuesta es **No**, la **Observación** es obligatoria: indica qué ocurrió y
   qué se hizo. Las respuestas no cambian el resultado, la próxima fecha, la
   evaluación del impacto, el patrón citado ni las reglas del certificado.

Las comprobaciones registradas antes de que existieran estas respuestas conservan
los tres valores vacíos y se muestran como «No registrado»; no se rellenan
retroactivamente. Como el historial no se edita, una respuesta equivocada se
corrige con una comprobación nueva.

Para recuperarlo, registra una nueva comprobación apta, con su evidencia y próxima
fecha. Si tras un fallo reenvías una comprobación apta idéntica a una ya registrada,
se rechaza y el equipo sigue no apto; para recuperarlo, registra una nueva con otra
referencia o certificado. El historial no se edita ni se elimina. No se admiten comprobaciones
anteriores a la última registrada; si hay varias el mismo día, manda la última
registrada. Los datos erróneos se rectifican mediante otra comprobación, no
reescribiendo evidencia. Una comprobación apta no levanta una **retirada** manual.

**Equipo patrón (opcional)** permite citar otro equipo del registro; déjalo en
**Sin equipo patrón** si se ha usado un laboratorio externo u otra referencia.
El selector ofrece los equipos salvo el que se comprueba. Al guardar, el patrón
debe existir, no estar retirado y tener como última comprobación en esa fecha o
anterior un resultado **Apto**; en empates se usa la última registrada. Una
comprobación apta posterior no valida una fecha anterior. Esta regla usa el
resultado histórico, no la fecha de próxima comprobación del patrón.

La cita queda inmutable y enlaza la ficha del patrón desde la comprobación.
En la ficha del patrón, **Utilizado como patrón en** enlaza las 20 comprobaciones
más recientes que lo citan (por fecha y, en empate, por registro), también tras
retirarlo; si hay más, indica cuántas hay en total. La retirada conserva la cadena histórica;
no permite nuevas citas. Los equipos con comprobaciones no se eliminan: retíralos.
La referencia textual de trazabilidad y los registros sin patrón siguen igual.

El PDF queda inmutable junto con la comprobación: no se puede añadir después,
sustituir ni eliminar. En el historial, **Descargar certificado** muestra su nombre,
tamaño y SHA-256; todos los roles con permiso de consulta de equipos pueden
descargarlo tras iniciar sesión. La descarga es un adjunto, nunca una vista previa.
La validación del formato no acredita el contenido ni la conformidad metrológica.

Para administración: los certificados se guardan fuera de `static/`, en
`equipment-certificates/` dentro de `DOCUMENT_STORAGE_DIR` (por defecto,
`instance/documents/`). Incluye ese subdirectorio en las copias de seguridad junto
con la base de datos. `DOCUMENT_MAX_BYTES` limita cada fichero: para certificados
se aplica el menor valor entre esa configuración y 20 MB. Si la comprobación se
rechaza, se revierte y se elimina el fichero recién subido. Si falla la
confirmación en la base de datos, el resultado es incierto: la confirmación pudo
completarse aunque se perdiera su respuesta, y entonces la comprobación queda
guardada. Por eso el fichero se conserva y se anota en el registro; comprueba el
historial del equipo antes de volver a registrarla; `flask cleanup-document-files` elimina después los
certificados sin referencia con más de una hora. Si se revierte la migración,
los ficheros permanecen en disco, aunque se pierda su metadato en la base de datos.

Un equipo sin comprobaciones figura **Sin comprobar**. El estado sirve para
el control documental del SGC: no bloquea físicamente el instrumento ni certifica
su calibración. La organización sigue siendo responsable de sus patrones,
certificados, identificación física, custodia y uso.

## Conocimientos y lecciones

En **Apoyo → Conocimientos y lecciones** (`/conocimientos/`), conserva el
saber hacer de la organización y las lecciones aprendidas en un único registro.
Todos los roles consultan. Administrador y Auditor crean, editan y retiran;
solo Administrador puede eliminar elementos que nadie cite. MCP nunca elimina.

1. Pulsa **Nuevo conocimiento** y elige **Conocimiento de la organización**
   o **Lección aprendida** en **Tipo**.
2. Escribe un **Título** y un **Resumen** obligatorios. El resumen conserva
   el contenido del conocimiento, no solo una referencia. **Origen** es texto
   libre opcional: una fuente externa, una experiencia o una referencia.
3. Elige una persona **Responsable** activa. Si después se desactiva, sigue
   figurando y puedes editar el resto de los datos; para cambiarla, elige otra
   persona activa. No se puede eliminar una persona responsable de un elemento.
4. Si quieres revisarlo periódicamente, indica **Próxima revisión**. La fecha
   sigue vigente durante ese día; al siguiente figura **Revisión vencida**.
   Sin fecha no hay vencimiento. Edita la fecha cuando registres la revisión.
5. Cuando deje de usarse, edítalo y marca **Retirado** en lugar de eliminarlo.
   Sigue siendo legible en su ficha y nunca figura como revisión vencida.

La lista oculta los retirados al abrirla. Usa **Tipo**, **Revisión** y **Estado**
para filtrar; **Retirados** muestra solo los retirados y **Todos**, ambos estados.
Las modificaciones quedan en el registro de auditoría; guardar sin cambios no
crea una entrada adicional.

### Vínculos para conservar y transmitir el conocimiento

En el formulario puedes seleccionar varios registros existentes:

- **Procesos afectados**: los procesos donde se aplica el conocimiento.
- **Documentos donde se recoge**: los documentos controlados que lo explican.
  Solo se admiten documentos en uso para un vínculo nuevo (no dados de baja;
  no se exige que tengan ya una revisión publicada).
- **Personas expertas**: personas activas que lo poseen, además del responsable.
  Puedes incluir también al responsable si es una de las personas expertas.
- **Formación para transmitirlo**: sesiones de **Capacitaciones**.
- **Requisitos de competencia**: lo que los roles necesitan saber o demostrar.

Mantén pulsado Ctrl (Cmd en macOS) para seleccionar o quitar varias opciones.
Guardar sustituye la selección de cada grupo; dejarla vacía quita esos vínculos.
Una persona ya vinculada se conserva aunque después se desactive, y un documento
ya vinculado se conserva aunque se dé de baja. Se muestran marcados en el formulario.
Una nueva elección de una persona desactivada o un documento de baja se rechaza.

Para indicar el registro del que nace una lección, elige **como máximo uno**
entre **Origen: no conformidad**, **Origen: hallazgo de auditoría**, **Origen:
mejora** y **Origen: acción de revisión por la dirección**. Deja los demás vacíos.
Para cambiar de tipo de origen, vacía el anterior en el mismo guardado.
Este vínculo opcional también se admite en un **Conocimiento de la organización**;
no se pierde si cambias su clasificación. **Origen** sigue siendo texto libre
independiente. Se registra a mano y no se crea nada automáticamente.

La ficha muestra los vínculos y permite abrir los registros citados. La formación
abre su PDF; un requisito abre la lista de requisitos de su rol. Un vínculo no
concede permisos adicionales: un origen restringido o un documento no visible
no revela sus datos. Los registros citados no se modifican al vincularlos.

Los cambios de selecciones se auditan en el propio conocimiento. Retirarlo
conserva todos los vínculos y sigue protegiendo los registros citados contra el
borrado; para eliminar uno de ellos, quita antes el vínculo. Las personas expertas
citadas tampoco pueden eliminarse: desactívalas. Eliminar un conocimiento sin
citas entrantes elimina sus vínculos propios, no los registros a los que apuntan.

## Plan de comunicación

En **Apoyo → Plan de comunicación** (`/comunicaciones/`),
planifica las comunicaciones del apartado 7.4. **El plan no acredita que la
comunicación se haya realizado. La aplicación no envía nada.** Registra cada
comunicación realizada por separado, con su fecha y evidencia.

Todos los roles consultan. Administrador y Auditor crean, editan y retiran;
solo Administrador elimina entradas que nadie cite. MCP nunca elimina.

1. Pulsa **Nueva comunicación planificada** y escribe **Asunto** (hasta 200
   caracteres) y **Contenido o propósito**, ambos obligatorios.
2. Elige **Ámbito**: **Interna**, **Externa** o **Ambas**. Selecciona las
   **Partes interesadas destinatarias**, **Clientes destinatarios**,
   **Proveedores destinatarios** o **Personas destinatarias** existentes y,
   si quieres, añade una **Descripción de destinatarios** libre. Es obligatorio
   al menos un vínculo o una descripción: **Indica al menos un destinatario o
   una descripción de destinatarios.** Puedes combinar todos los grupos.
3. Elige **Canal**: **correo**, **reunión**, **teléfono**, **tablón o intranet**,
   **web** u **otro**. **Detalle del canal** es texto opcional.
4. Elige **Quién comunica**: una persona activa, obligatoria. Escribe la
   **Frecuencia o desencadenante** y la **Próxima fecha**, ambos obligatorios.
   La fecha es válida durante todo ese día; al siguiente figura **Vencida**.
   No se recalcula automáticamente ni se programan envíos.
5. Guarda. La ficha muestra todos los datos y enlaza los destinatarios.
   **Editar comunicación planificada** permite cambiarlos o marcar **Retirada**
   cuando ya no se use. Sigue siendo legible y nunca aparece como vencida.
   La casilla **Plan de contingencia** marca el plan como de contingencia
   (véase [Comunicación con los clientes en una contingencia (8.2.1 e)](#comunicación-con-los-clientes-en-una-contingencia-821-e)).
   La ficha y la lista muestran la marca.

La lista oculta las retiradas por defecto. Filtra por **Ámbito**, **Canal**,
**Vencimiento**, **Estado** y **Plan de contingencia** (**Todos**, **Solo planes
de contingencia** o **Sin marca de contingencia**); pulsa **Filtrar**.
**Retiradas** muestra solo esas entradas y **Todas**, ambos estados. Se conserva
la selección al pasar de página.

Mantén Ctrl (Cmd en macOS) para seleccionar o quitar varias opciones.
Guardar sustituye cada grupo seleccionado; vaciarlo quita esos vínculos, siempre
que quede otro destinatario o descripción. Los nuevos vínculos requieren personas
activas y proveedores no bloqueados. Las personas ya elegidas, incluido quien
comunica, se conservan aunque se desactiven; los proveedores ya enlazados se
conservan aunque se bloqueen. Clientes y partes interesadas no tienen estado activo.

No se pueden eliminar los destinatarios citados ni la persona que comunica,
también tras retirar el plan. Las personas se desactivan; para quitar otro
registro, elimina antes sus vínculos. Las selecciones se auditan con el plan;
guardar sin cambios no añade auditoría y un rechazo no cambia nada.

### Registrar una comunicación realizada

En la ficha de una entrada en uso, Administrador y Auditor pueden pulsar
**Registrar comunicación**:

1. Indica **Fecha de comunicación**, obligatoria y nunca futura. Como regla
   de conservación del orden del historial, no se admite una fecha anterior
   a la última comunicación registrada de esa entrada; sí el mismo día.
2. Elige **Quién comunicó**, una persona activa. El formulario sugiere la
   persona del plan; si se ha desactivado, elige otra activa. Indica el
   **Canal utilizado** y, si quieres, su detalle y los **Destinatarios de la
   comunicación** reales. El canal, detalle y destinatarios empiezan con los
   del plan, pero puedes cambiarlos. Puedes añadir texto libre y seleccionar
   **Partes interesadas que recibieron la comunicación** del registro 4.2;
   estas selecciones reales no se copian del plan.
3. Añade, si quieres, un **Resumen de lo comunicado**. Escribe obligatoriamente
   la **Evidencia o referencia**: por ejemplo, el acta, la referencia del correo
   o la lista de asistencia. Es texto, no una carga de ficheros.
4. Elige obligatoriamente la **Nueva próxima fecha**, posterior a la fecha
   de comunicación. Empieza vacía: no se calcula a partir de la frecuencia ni
   se copia la anterior. Al guardar, se aplica al plan en la misma transacción
   y se auditan tanto el cambio del plan como el nuevo registro.

El **Historial de comunicaciones** de la ficha muestra primero las fechas más
recientes; en empates, la última registrada. Conserva el canal y los destinatarios
reales, el resumen, la evidencia y la próxima fecha elegida en ese momento.
Los registros **no se modifican ni se eliminan**, ni desde la web ni desde MCP:
para rectificar, registra otra comunicación explicando la corrección.

**Registro de comunicaciones** (`/comunicaciones/registro`), accesible desde
el plan o su ficha, permite a todos los roles filtrar por **Entrada del plan**,
**Quién comunicó**, **Desde** y **Hasta**, ambas fechas incluidas. Incluye el
historial de entradas retiradas y personas desactivadas. Las selecciones se
conservan al pasar de página.

Una entrada retirada conserva su historial, pero no admite nuevos registros.
Una entrada con comunicaciones realizadas no se puede eliminar: retírala.
La persona que comunicó queda protegida contra el borrado incluso si ya no
figura en el plan o se retira la entrada; puedes desactivarla.
Un rechazo no cambia ni el plan ni el registro ni la auditoría.

### Difundir la política de la calidad

1. Crea o reutiliza un plan de comunicación de ámbito **Externa**, con asunto
   **política de la calidad**, destinatarios del registro 4.2 y el canal previsto.
2. Tras realizar la comunicación, pulsa **Registrar comunicación**. Selecciona
   la **Revisión de la política difundida (opcional)** y las **Partes interesadas
   que recibieron la comunicación**, además de fecha, canal, evidencia y nueva
   próxima fecha. Selecciona los destinatarios reales aunque difieran del plan.
3. Guarda y comprueba el vínculo **Comunicación registrada** desde el historial.
   La ficha del documento de política lista las difusiones de todas sus revisiones,
   junto a su estado de publicación pública; la ficha de cada parte interesada
   muestra solo las difusiones que la nombran como destinataria real. Las tres
   fichas enlazan el registro, la política y las partes interesadas.

La cita debe ser de categoría `POLITICA_CALIDAD` y haber estado vigente en la
fecha comunicada: `effective_from ≤ fecha < obsolete_from` (sin límite superior
si no ha quedado obsoleta). La fecha de entrada en vigor se incluye; la de
obsolescencia se excluye, también al retirar el documento. No se aceptan
borradores, revisiones en revisión o aprobadas sin publicar, otras categorías ni
revisiones sin fecha de entrada en vigor. Ser la revisión actual no permite citarla
antes de su entrada en vigor. Se puede citar una revisión ya obsoleta para una
comunicación histórica dentro de su intervalo de vigencia, respetando el orden
cronológico del registro 7.4.

Ambos campos son opcionales para el resto de comunicaciones. Las selecciones
quedan auditadas e inmutables al crear el registro: no se editan ni se eliminan.
Las partes interesadas y las revisiones citadas quedan protegidas contra el
borrado; una política citada no puede cambiar de categoría. Publicar la política
no registra ni realiza por sí solo una difusión, y una difusión no prueba por sí
sola la comprensión: la organización realiza la comunicación y custodia la evidencia.

## Inicio de sesión y cuenta

### Inicio de sesión

1. Abra la dirección de la aplicación. Aparece la página **Acceso**.
2. Escriba su **Usuario** y su **Contraseña** y pulse **Entrar**.
3. Se abre el **Panel de control**.

Las credenciales erróneas y las cuentas que un administrador ha desactivado
reciben el mismo mensaje: **Credenciales inválidas**. Tras cinco intentos en
un minuto desde el mismo lugar, los intentos siguientes se rechazan durante un
tiempo.

No hay registro público: un administrador crea las cuentas (véase
[Usuarios](#usuarios)). Para salir, pulse **Salir** en la barra superior. La
sesión también termina sola al cerrar el navegador, tras ocho horas sin
actividad y, aunque siga trabajando, doce horas después de iniciarla; la
página de acceso lo indica con un aviso y basta con volver a iniciar sesión.
En un equipo compartido, pulse **Salir** o cierre el navegador al terminar.

### Contraseña olvidada

1. En la página de acceso, siga el enlace **¿Has olvidado tu contraseña?**.
2. En **Recuperar contraseña**, escriba la dirección de correo electrónico de
   su cuenta y pulse **Enviar enlace**.
3. La página responde siempre que se ha enviado un correo, tanto si la
   dirección pertenece a una cuenta activa como si no, para que nadie pueda
   usarla para descubrir cuentas.
4. Abra el enlace del correo. Caduca al cabo de una hora y deja de funcionar
   en cuanto cambia la contraseña.
5. En **Nueva contraseña**, escriba dos veces la nueva contraseña (al menos 8
   caracteres) y pulse **Guardar contraseña**. Después, inicie sesión con ella.

Un administrador también puede enviarle el enlace desde la lista de usuarios
(véase [Usuarios](#usuarios)).

### Su perfil

**Mi perfil** (`/perfil/`) está abierto a todos los usuarios. Se llega
haciendo clic en el nombre de usuario de la barra superior.

- **Datos de la cuenta**: el nombre de usuario, la dirección de correo
  electrónico, el rol y el estado de la cuenta. Solo un administrador cambia
  el rol.
- **Cambiar correo electrónico**: escriba el **Nuevo correo electrónico** y la
  **Contraseña actual** y pulse **Cambiar correo**. Se rechaza una dirección
  que ya usa otra cuenta.
- **Cambiar contraseña**: escriba la **Contraseña actual**, la **Nueva
  contraseña** (al menos 8 caracteres y distinta de la actual) y **Confirmar
  nueva contraseña**, y pulse **Cambiar contraseña**.
- Los dos formularios comparten un límite de diez intentos por hora para cada
  cuenta. Una contraseña actual errónea muestra **La contraseña actual no es
  correcta.**
- **Mis tokens de API**: los tokens emitidos a su nombre para agentes de IA,
  con su **Nombre**, **Prefijo**, **Permisos**, **Estado** (**Activo**,
  **Caducado**, **Revocado**), **Caduca** y **Último uso**. **Revocar**
  invalida un token al instante. El secreto no se vuelve a mostrar después de
  emitirlo; los tokens se emiten desde la línea de órdenes del servidor (véase
  [Agentes y tokens de API](#agentes-y-tokens-de-api)).

## Uso de las pantallas

### Navegación

El menú de la izquierda agrupa los módulos por capítulos de ISO 9001:2026.
Cada capítulo se despliega al pulsarlo; al abrir una página, su capítulo queda
desplegado y los demás plegados. Cada opción muestra el apartado al que da
soporte. Solo aparecen las opciones que su rol puede consultar.

| Capítulo | Opciones |
|---|---|
| (arriba) | **Panel**, **Guía ISO 9001** |
| **4 Contexto** | **Cuestiones del contexto** 4.1, **Partes interesadas** 4.2, **Alcance del SGC** 4.3, **Procesos** 4.4 |
| **5 Liderazgo** | **Liderazgo** 5.1, **Política de la calidad** 5.2, **Roles y responsabilidades** 5.3 |
| **6 Planificación** | **Riesgos** 6.1, **Oportunidades** 6.1, **Objetivos de calidad** 6.2, **Cambios** 6.3 |
| **7 Apoyo** | **Recursos de capacitación** 7.1, **Infraestructura** 7.1.3, **Ambiente de los procesos** 7.1.4, **Equipos y calibraciones** 7.1.5, **Conocimientos y lecciones** 7.1.6, **Personas** 7.2, **Competencias requeridas** 7.2, **Matriz de competencias** 7.2, **Capacitaciones** 7.2, **Sensibilización** 7.3, **Confirmaciones de lectura** 7.3, **Plan de comunicación** 7.4, **Documentos** 7.5 |
| **8 Operación** | **Controles operacionales** 8.1, **Clientes** 8.2, **Pedidos y contratos** 8.2, **Diseño y desarrollo** 8.3, **Proveedores** 8.4, **Producción y servicio** 8.5, **Liberación** 8.6 |
| **9 Evaluación del desempeño** | **Indicadores de auditoría** 9.1, **Reclamaciones** 9.1.2, **Satisfacción** 9.1.2, **Metas de satisfacción** 9.1.2, **Análisis de satisfacción** 9.1.2, **Auditorías** 9.2, **Programas de auditoría** 9.2.2, **Revisión por la dirección** 9.3 |
| **10 Mejora** | **Mejoras** 10.1, **No conformidades** 10.2 |
| **Administración** | **Usuarios** 5.3, **Registro de auditoría** 7.5.3, **Configuración** (solo el Administrador) |

**Guía ISO 9001** (`/guia-iso-9001/`) explica con palabras propias los
capítulos 0 a 3 de la norma, que no contienen requisitos (introducción,
principios y ciclo PHVA; objeto y campo de aplicación; normas para consulta;
glosario de términos), y ofrece un mapa de los capítulos 4 a 10 con un enlace a
la pantalla de cada apartado; los que su rol no puede abrir aparecen sin
enlace. También se llega desde **Cláusulas ISO 9001:2026**, al pie del menú.
No reproduce el texto de la norma, que se adquiere en UNE.

**Política de la calidad** abre la lista de documentos filtrada por la
categoría «Política de Calidad». La barra superior indica el capítulo y la
página en la que está, y su nombre de usuario lleva a **Mi perfil**.

En una pantalla estrecha, el menú se abre con el botón situado a la izquierda
de la barra superior.

### Convenciones

- **Listas.** Las listas tienen un panel **Filtros**: indique los valores y
  pulse **Buscar**; **Limpiar** los quita. Un valor de filtro que no existe se
  ignora.
- **Los botones solo aparecen cuando se pueden usar.** El rol del usuario y el
  estado del registro deciden qué botones muestra cada página.
- **Confirmaciones.** Eliminar, y la mayoría de los cambios de estado, piden
  confirmación previa.
- **Mensajes.** Al guardar, un mensaje verde lo confirma. Cuando el sistema
  rechaza una acción, un mensaje rojo explica el motivo (esta guía cita los
  textos) y el formulario vuelve con lo que se había escrito. Abrir una página
  que su rol no puede usar muestra **No tienes permiso para acceder a esta
  página.** y devuelve al panel de control.
- **Fechas.** Se muestran como día/mes/año. «Hoy» es la fecha en la zona
  horaria de la organización, configurada en el servidor.
- **Selectores de personas.** Muchos formularios eligen una persona de
  **Personas** (véase [Personas y competencia](#personas-y-competencia)). Solo
  se ofrecen las personas activas; un registro conserva a una persona aunque
  se desactive después.
- **Su propia persona.** Cuando su cuenta de usuario está vinculada a una
  persona, algunos formularios empiezan con esa persona seleccionada (el autor
  de un documento nuevo, quien registra una medición, quien aprueba un
  programa de auditoría), y el sistema la registra cuando usted celebra una
  revisión por la dirección, aprueba el alcance del SGC o da de baja un
  documento. Pida a un administrador
  o a un auditor que vincule su cuenta con su persona.
- **Nombres heredados.** Los registros antiguos de capacitaciones, no
  conformidades y auditorías guardan un nombre en texto libre (**Personal**,
  **Responsable**, **Auditor**) junto al selector de persona. Los textos
  existentes se conservan y nunca se asocian a una persona. Si deja el texto
  en blanco y elige una persona, el texto toma el nombre de esa persona. El
  texto solo es obligatorio cuando no se elige ninguna persona.
- **Los PDF** se abren en una pestaña nueva del navegador.

## Roles y acceso

Cada cuenta tiene uno de estos tres roles: **Administrador**, **Auditor** u
**Operativo**. El rol decide qué se puede consultar, crear, editar, eliminar y
aprobar en cada módulo.

| Módulo | Administrador | Auditor | Operativo |
|---|---|---|---|
| Usuarios | Consultar, crear, editar, desactivar, reactivar, enviar enlaces de restablecimiento | Consultar | Sin acceso |
| Perfil propio | Todo | Todo | Todo |
| Tokens de API propios (en **Mi perfil**) | Consultar y revocar | Consultar y revocar | Consultar y revocar |
| Registro de auditoría | Consultar, incluidas las entradas de los tokens de API y de la configuración | Consultar, salvo las entradas de los tokens de API y de la configuración | Sin acceso |
| Configuración (datos de la empresa, logotipo y servidor de correo) | Consultar, editar y enviar un correo de prueba | Sin acceso | Sin acceso |
| Personas | Consultar, crear, editar, eliminar | Consultar, crear, editar | Consultar |
| Ambiente de los procesos | Consultar, crear, editar, retirar; eliminar sin historial; registrar comprobaciones inmutables | Consultar, crear, editar, retirar y registrar comprobaciones inmutables | Consultar |
| Infraestructura y mantenimiento | Consultar, crear, editar, retirar; eliminar sin historial; registrar mantenimientos inmutables | Consultar, crear, editar, retirar y registrar mantenimientos inmutables | Consultar |
| Equipos y calibraciones | Consultar, crear, editar, retirar; eliminar sin comprobaciones; registrar comprobaciones inmutables | Consultar, crear, editar, retirar y registrar comprobaciones inmutables | Consultar |
| Conocimientos y lecciones | Consultar, crear, editar, retirar; eliminar si nada lo cita | Consultar, crear, editar, retirar | Consultar |
| Competencia (requisitos, competencias acreditadas, matriz) | Consultar, crear, editar, eliminar | Consultar, crear, editar | Consultar |
| Capacitaciones | Consultar, crear, editar, eliminar | Consultar, crear, editar | Consultar, crear, editar |
| Confirmaciones de lectura | Consultar y crear; anular documentos con motivo solo web; editar y eliminar objetivos | Consultar y crear; editar objetivos | Consultar y crear; editar objetivos |
| Sensibilización | Consultar, crear, editar y cerrar; eliminar borradores | Consultar, crear, editar y cerrar | Consultar, crear, editar y cerrar |
| Plan de comunicación | Consultar, crear, editar, retirar, eliminar si no está citado | Consultar, crear, editar, retirar | Consultar |
| Registro de comunicaciones | Consultar y registrar; nunca editar ni eliminar | Consultar y registrar; nunca editar ni eliminar | Consultar |
| No conformidades | Consultar, crear, editar, eliminar; cancelar, cerrar, reabrir | Consultar, crear, editar; cancelar, cerrar | Consultar, crear, editar |
| Acciones correctivas | Consultar, crear, editar, eliminar; verificar | Consultar, crear, editar; verificar | Consultar, crear, editar |
| Documentos | Consultar todas las revisiones, crear, editar, enviar a revisión, rechazar, publicar, adjuntar ficheros; aprobar, dar de baja, registrar la disposición, activar o desactivar la publicación pública y el requisito de confirmación de lectura | Consultar todas las revisiones, crear, editar, enviar a revisión, rechazar, publicar, adjuntar ficheros | Consultar la revisión vigente |
| Cuestiones del contexto | Consultar, crear, editar, eliminar | Consultar, crear, editar | Consultar |
| Alcance del SGC | Consultar; crear, editar y eliminar borradores; aprobar | Consultar; crear, editar y eliminar borradores | Consultar |
| Liderazgo (evidencias de la alta dirección) | Consultar; registrar evidencias inmutables; anularlas con motivo, solo web | Consultar; registrar evidencias inmutables | Consultar |
| Programas de auditoría, auditorías y hallazgos | Consultar, crear, editar, eliminar; aprobar programas | Consultar, crear, editar | Sin acceso |
| Riesgos, oportunidades y sus acciones | Consultar, crear, editar, eliminar; evaluar la eficacia de las acciones | Consultar, crear, editar; evaluar la eficacia de las acciones | Consultar |
| Objetivos de la calidad y mediciones | Consultar, crear, editar, cambiar el estado, eliminar | Consultar, crear, editar, cambiar el estado | Consultar |
| Cambios en el SGC y sus tareas | Consultar, crear, editar, eliminar; aprobar, cancelar, registrar la implantación, revisar la eficacia | Consultar, crear, editar; registrar la implantación, revisar la eficacia | Consultar |
| Diseño y desarrollo | Consultar y mantener proyectos, etapas, entradas, salidas borrador y planes; registrar evidencias, proponer y aplicar cambios; aprobar salidas, autorizar/rechazar cambios y completar como persona distinta del responsable; planificar, iniciar, cancelar; eliminar proyectos borrador vacíos, etapas pendientes no citadas, entradas y primeras versiones borrador de salidas | Consultar y mantener; registrar evidencias, proponer y aplicar cambios; planificar, iniciar, cancelar; eliminar etapas pendientes no citadas, entradas y primeras versiones borrador de salidas; sin aprobaciones | Consultar |
| Controles operacionales | Consultar, crear, editar, retirar; eliminar sin historial; registrar ejecuciones inmutables | Consultar, crear, editar, retirar y registrar ejecuciones inmutables | Consultar |
| Producción y servicio | Consultar; crear, editar, iniciar, terminar y cancelar órdenes; mantener posventa y propiedad de terceros; añadir registros de ejecución, preservación e incidencias; proponer y editar cambios; autorizar o rechazar cambios como persona distinta de los responsables; eliminar órdenes planificadas sin registros ni cambios, posventa pendiente sin órdenes y propiedad en custodia sin órdenes ni incidencias | Consultar; crear, editar, iniciar, terminar y cancelar órdenes; mantener posventa y propiedad de terceros; añadir registros de ejecución, preservación e incidencias; proponer y editar cambios | Consultar |
| Liberación | Consultar; crear y editar borradores; añadir, editar y eliminar sus verificaciones; autorizar o rechazar como persona distinta del responsable de la orden; eliminar borradores | Consultar; crear y editar borradores; añadir, editar y eliminar sus verificaciones | Consultar |
| Proveedores externos y sus evaluaciones | Consultar, crear, editar, eliminar; aprobar, condicionar, bloquear | Consultar, crear, editar | Consultar |
| Revisiones por la dirección y sus acciones | Consultar, crear, editar, eliminar; celebrar, cerrar | Consultar, crear, editar | Sin acceso |
| Clientes | Consultar, crear, editar, eliminar | Consultar, crear, editar | Consultar |
| Pedidos y contratos | Consultar y mantener borradores; revisar, cancelar y eliminar borradores únicos desde la web | Consultar y mantener borradores | Consultar |
| Reclamaciones | Consultar, crear, editar; responder, cerrar, cancelar y reabrir | Consultar, crear, editar; responder, cerrar y cancelar | Consultar, crear, editar; responder, cerrar y cancelar |
| Metas de satisfacción | Consultar, crear, editar y retirar; nunca eliminar | Consultar, crear, editar y retirar | Consultar, crear, editar y retirar |
| Análisis de satisfacción | Consultar | Consultar | Consultar |
| Mejoras, satisfacción del cliente, partes interesadas | Consultar, crear, editar, eliminar | Consultar, crear, editar | Consultar, crear, editar |
| Procesos, roles, recursos de capacitación | Consultar, crear, editar, eliminar | Consultar, crear, editar | Consultar |
| Indicadores de auditoría (histórico) | Consultar, eliminar | Consultar | Consultar |

- Nadie elimina usuarios ni documentos: los usuarios se desactivan y los
  documentos se dan de baja, de modo que el historial queda completo.
- Los tokens de API no se emiten desde la web. Se emiten, se listan todos y se
  revoca cualquiera desde la línea de órdenes del servidor, que no pide una
  cuenta de la aplicación: quien tiene acceso al servidor actúa como
  administrador. Desactivar un usuario revoca además sus tokens activos.
- Otras reglas dependen del estado del registro; cada sección de módulo las
  enumera más abajo.
- Cada cambio queda registrado en el registro de auditoría con el usuario que
  lo hizo.

### Agentes y tokens de API

Los agentes de IA (por ejemplo, Claude Code o Codex) trabajan con el SGC a
través de su servidor MCP. Un administrador emite a cada agente un token de
API desde la línea de órdenes del servidor (véase
[Tokens de API](operaciones.md#tokens-de-api) en la guía de operaciones).

- Un token actúa como el usuario al que se emitió, con el rol de ese usuario.
  Sus permisos solo pueden reducir los derechos del rol: un token `read` solo
  consulta, y un token `write` nunca llega a un módulo en el que el rol del
  usuario no puede escribir.
- Un agente nunca elimina, nunca escribe documentos y nunca gestiona tokens.
  Verificar acciones correctivas; cerrar, cancelar y reabrir no
  conformidades; aprobar programas de auditoría; celebrar y cerrar revisiones
  por la dirección; aprobar, condicionar y bloquear proveedores; aprobar el
  alcance del SGC; aprobar, implantar, revisar la eficacia y cancelar cambios
  en el SGC; responder, cerrar, cancelar y reabrir reclamaciones, y los PDF,
  solo se hacen desde la interfaz web.
- Lo que guarda un agente lleva el nombre de su usuario en el registro de
  auditoría, igual que un cambio hecho desde la web.
- Cada usuario ve y revoca sus propios tokens en **Mi perfil**; desactivar un
  usuario revoca sus tokens activos.

Los módulos, los campos y la configuración de los clientes están en la
[guía del servidor MCP](mcp.md).

## Panel de control

El **Panel de control** (`/dashboard/`) se abre al iniciar sesión. Muestra el
estado del SGC a todos los roles. La cifra **Auditorías** y la tarjeta
**Auditorías próximas** solo las ven los roles que pueden consultar las
auditorías (administradores y auditores); un usuario con rol Operativo no ve
ninguna cifra, área ni fecha de auditoría.

**Botones de acceso rápido**, en la parte superior, para crear registros:
**+ Auditoría** (administradores y auditores), **+ No conformidad**,
**+ Capacitación** y **+ Encuesta** (encuesta de satisfacción del cliente).

**Cifras:**

| Cifra | Qué cuenta |
|---|---|
| **Auditorías** | Todas las auditorías registradas, en cualquier estado; debajo, cuántas quedan por celebrar en los próximos 7 días |
| **No conformidades abiertas** | Las no conformidades abiertas (ni cerradas ni canceladas) sobre el total; debajo, las cerradas |
| **Satisfacción media** | La puntuación media de todas las encuestas de satisfacción, sobre 10 |
| **Capacitaciones** | Todas las sesiones de capacitación registradas; debajo, cuántas tienen fecha en los próximos 30 días |

**Tarjetas de aviso.** Las tarjetas que tienen algo pendiente aparecen
primero, en **Requiere atención**; las demás se agrupan, más compactas, en
**Al día**, con el texto que indica que no hay nada pendiente. Dentro de cada
bloque siguen el orden de los apartados de la norma. Cada rol solo ve las
tarjetas de lo que puede consultar.

- **Auditorías próximas**, para administradores y auditores: las auditorías
  que quedan por celebrar (ni completadas ni canceladas) con fecha de hoy o de
  los próximos 7 días, de la más próxima a la más lejana, con su área y su
  fecha.
- **No conformidades abiertas**: las no conformidades abiertas, de la
  detectada hace más tiempo a la más reciente, con su responsable o **Sin
  asignar**.
- **Capacitaciones próximas**: las sesiones de capacitación con fecha en los
  próximos 30 días.
- **Revisión de documentos**: los documentos en uso cuya revisión periódica
  está vencida o vence en los próximos 30 días, con la etiqueta **Vencida** en
  las vencidas. Un usuario con rol Operativo solo ve los documentos vigentes.
  Cuando hay revisiones vencidas, un enlace abre la lista de documentos
  filtrada por ellas.
- **Objetivos de calidad**: los objetivos de la calidad activos que no
  alcanzan su meta (**No cumple la meta**) o tienen una medición vencida
  (**Medición vencida**). Cuando los hay, un enlace muestra la lista de
  objetivos activos.
- **Riesgos y oportunidades**: cuántos registros abiertos requieren atención,
  cada cifra con un enlace a la lista filtrada por ellos: **Riesgos altos o
  críticos sin acción abierta** (sin ninguna acción pendiente ni en curso),
  **Riesgos con la revisión vencida**, **Oportunidades con la revisión
  vencida**, **Riesgos sin valorar** y **Oportunidades sin valorar**. Solo
  aparecen las cifras que no son cero; sin ninguna, la tarjeta muestra
  **Ningún riesgo ni oportunidad requiere atención.**
- **Contexto**: cuántas cuestiones del contexto vigentes y cuántas partes
  interesadas tienen la revisión vencida, cada cifra con un enlace a la lista
  filtrada por ellas: **Cuestiones del contexto con la revisión vencida** y
  **Partes interesadas con la revisión vencida**. Solo aparecen las cifras que
  no son cero; sin ninguna, la tarjeta muestra **Ninguna cuestión ni parte
  interesada tiene la revisión vencida.**
- **Acciones de la revisión por la dirección**, para administradores y
  auditores: las acciones vencidas, con su responsable y su fecha límite.
  Cuando las hay, un enlace abre el registro de acciones filtrado por ellas.
- **Proveedores**: cuántos proveedores requieren atención, cada cifra con un
  enlace a la lista filtrada por ellos: **Proveedores con la evaluación
  vencida**, **Proveedores bloqueados con procesos** (bloqueados pero todavía
  vinculados a algún proceso) y **Proveedores aprobados con resultado «No
  apto»** (en su última evaluación). Solo aparecen las cifras que no son cero;
  sin ninguna, la tarjeta muestra **Ningún proveedor requiere atención.**
- **Cambios en el SGC**: cuántos cambios requieren atención, cada cifra con
  un enlace a la lista de cambios filtrada por ellos: **Cambios pendientes de
  aprobación** (propuestos), **Cambios aprobados con la implantación vencida**
  (fuera de plazo), **Cambios con tareas vencidas** (cada cambio cuenta una
  vez, aunque tenga varias tareas vencidas) y **Cambios implantados sin
  revisar su eficacia**. Solo aparecen las cifras que no son cero; sin
  ninguna, la tarjeta muestra **Ningún cambio requiere atención.**
- **Infraestructura**: cuántos elementos en uso tienen el mantenimiento
  vencido, con un enlace a la lista filtrada por ellos (**Elementos con el
  mantenimiento vencido**); sin ninguno, la tarjeta muestra **Ningún elemento
  tiene el mantenimiento vencido.**
- **Equipos de seguimiento y medición**: **Equipos con la comprobación
  vencida**, **Equipos no aptos** y **Equipos sin comprobar** (todos en uso),
  cada cifra con un enlace a la lista de equipos filtrada por ese estado; sin
  ninguno, la tarjeta muestra **Todos los equipos en uso están comprobados y
  aptos.**
- **Controles operacionales**: cuántos controles operacionales tienen la
  próxima ejecución vencida, con un enlace a la lista filtrada por ellos
  (**Controles operacionales vencidos**); sin ninguno, la tarjeta muestra
  **Ningún control operacional está vencido.**
- **Reclamaciones**: **Reclamaciones sin responder** (recibidas) y
  **Reclamaciones respondidas sin cerrar**, cada cifra con un enlace a la lista
  filtrada por ese estado; sin ninguna, la tarjeta muestra **Ninguna
  reclamación está pendiente de respuesta ni de cierre.**
- **Mejoras**: **Mejoras propuestas pendientes de aprobación** y **Mejoras
  implantadas sin revisar su eficacia**, cada cifra con un enlace a la lista
  filtrada por ese estado; sin ninguna, la tarjeta muestra **Ninguna mejora
  está pendiente de aprobación ni de revisar su eficacia.**

**Gráficos**, en **Tendencias**:

- **No conformidades**: no conformidades abiertas frente a cerradas.
- **Satisfacción del cliente**: la puntuación media de las encuestas de cada
  mes, en los últimos 12 meses.

## Usuarios

**Usuarios** (`/usuarios/`, menú **Administración**) gestiona las cuentas que
inician sesión (apartado 5.3 de ISO 9001:2026). Los administradores las
gestionan; los auditores ven la lista en modo de solo lectura; los usuarios
con rol Operativo no pueden abrirla.

**Último acceso**: la lista y la página de edición muestran el último inicio
de sesión correcto de cada cuenta, en la zona horaria de la aplicación, o
**Nunca** si no ha entrado. No cambia con intentos fallidos ni con el uso de
tokens de la API.

La lista muestra el **Usuario**, el **Correo electrónico**, el **Rol** y el
**Estado** (**Activo** o **Inactivo**) de cada cuenta.

**Para crear un usuario**, pulse **+ Nuevo usuario** y rellene:

- **Nombre de usuario**: de 4 a 150 caracteres, único; no cambia nunca
  después;
- **Correo electrónico**: único, sin distinguir mayúsculas de minúsculas;
- **Rol**: **Administrador**, **Auditor** u **Operativo** (el valor por
  defecto);
- **Contraseña** y **Confirmar contraseña**: al menos 8 caracteres.

Pulse **Crear usuario**.

**Para cambiar el correo electrónico o el rol**, pulse **Editar** en la lista.

**Acciones sobre la cuenta** (en la lista y en la página de edición):

- **Enviar enlace de contraseña** envía al usuario por correo un enlace de
  restablecimiento válido durante una hora. Requiere una cuenta activa con
  dirección de correo electrónico. Cada administrador envía como máximo diez
  enlaces por hora, desde cualquier dirección de red.
- **Desactivar**: el usuario ya no puede iniciar sesión, pierde cualquier
  sesión abierta y sus tokens de API activos se revocan. El registro de
  auditoría conserva su nombre.
- **Reactivar** le devuelve el acceso.

**Rechazos:**

- **No puedes cambiar tu propio rol.** y **No puedes desactivar tu propia
  cuenta.**
- **No se puede desactivar ni retirar el rol al último administrador activo.**
  Siempre queda al menos un administrador activo.
- **Ya existe un usuario con ese nombre de usuario.** y **Ya existe un
  usuario con ese correo electrónico.**

Los cambios en las cuentas se anotan también en el registro de seguridad.

## Registro de auditoría

**Administración › Registro de auditoría** (7.5.3) está disponible para los
roles Administrador y Auditor. Muestra, de más reciente a más antiguo, quién
creó, modificó o eliminó cada registro, cuándo y por qué canal. La pantalla es
de solo consulta: nadie puede cambiar ni borrar una entrada.

- **Filtros**: **Registro**, **Id del registro**, **Usuario**, **Acción** y las
  fechas **Desde** y **Hasta**, ambas inclusive. Un valor que no se entiende se
  ignora.
- **Entrada**: la de una modificación muestra cada campo cambiado con su valor
  anterior y el nuevo; la de un alta o una baja, el contenido completo del
  registro en ese momento.
- Las contraseñas y los tokens nunca se muestran, y las entradas de los tokens
  de API y de la [Configuración](#configuración) solo las ve el Administrador.
- **Motivo del borrado**: borrar un registro de forma definitiva sigue siendo
  cosa de los administradores, pero el botón **Eliminar** pide siempre el
  **Motivo del borrado** (obligatorio, hasta 500 caracteres); sin motivo no se
  borra nada. El motivo queda en el registro de auditoría junto con la
  instantánea del registro borrado y se ve en la entrada y en la lista
  (columna **Motivo del borrado**). Los borrados anteriores a este cambio no
  tienen motivo. Por MCP no se puede borrar.
- **Agentes MCP**: el módulo `registro_auditoria` permite a un agente con un
  token de lectura y rol Administrador o Auditor consultar y filtrar las
  entradas (con los mismos filtros que la pantalla, con las fechas en UTC),
  pero nunca crearlas, modificarlas ni borrarlas. Las entradas de los tokens de
  API no se devuelven por MCP, tampoco al Administrador (véase la
  [guía del servidor MCP](mcp.md)).

## Configuración

**Administración › Configuración** (`/configuracion/`) guarda los datos de la
empresa que usa esta instalación. Solo el rol Administrador ve el enlace y abre
la pantalla; ningún agente MCP puede leerla ni cambiarla. Cada instalación
atiende a una sola empresa.

**Datos de la empresa**: **Razón social**, **Nombre comercial**, **NIF**,
**Dirección**, **Código postal**, **Localidad**, **Provincia**, **País**,
**Teléfono**, **Correo electrónico de contacto** y **Web**. Todos son
opcionales; dejar un campo en blanco y guardar borra el valor guardado.

- El **NIF** se guarda en mayúsculas y sin espacios, puntos ni guiones
  («b-1234 5678» queda «B12345678»); solo admite letras y números.
- El **Teléfono** admite números, espacios y los signos + - ( ) .
- La **Web** tiene que ser una dirección `http` o `https`; si se escribe sin
  `https://`, se añade al guardar. Admite dominios con ñ o tildes.
- Cada cambio queda en el **Registro de auditoría** con su valor anterior y
  el nuevo; esas entradas solo las ve el Administrador, ni los auditores ni
  los agentes MCP. Guardar sin cambiar nada no escribe nada.

**Logotipo**: un PNG o JPEG de hasta 2 MB, que se sube con el resto de datos
y se guarda con **Guardar datos de la empresa**. La pantalla muestra el actual;
subir otro lo sustituye y **Quitar el logotipo** lo elimina.

**Dónde se ven**: el **Nombre comercial** (o, si falta, la **Razón social**)
y el logotipo aparecen al pie de la barra lateral, con el logotipo en un
círculo (sin logotipo, el círculo muestra las iniciales del nombre); arriba de
la barra lateral se mantienen «ISO 9001» y la marca «Q». En la pantalla de
acceso y en la cabecera de los informes en PDF, el nombre y el logotipo
sustituyen a «ISO 9001» y a la marca «Q»; el pie de cada página de los PDF
muestra la **Razón social** (o, si falta, el nombre comercial). Sin datos
guardados, todo se ve como siempre. El logotipo es público, porque la pantalla
de acceso lo muestra antes de iniciar sesión.

**Servidor de correo**: el servidor por el que salen los avisos, los informes
y los enlaces para restablecer la contraseña. Se guarda con **Guardar servidor
de correo**.

- **Servidor de correo (SMTP)**: un nombre como `smtp.ejemplo.es` o una
  dirección IP. Si se deja en blanco y se guarda, se borran todos los datos del
  servidor (también la contraseña) y el correo vuelve a salir con la
  configuración del servidor de la aplicación; la pantalla lo indica.
- **Puerto**, **Seguridad** y **Correo del remitente** son obligatorios cuando
  hay servidor. La seguridad puede ser **STARTTLS** (normalmente el puerto
  587), **SSL/TLS** (normalmente el 465) o **Sin cifrado**, solo para un
  servidor de la red interna. La aplicación comprueba el certificado del
  servidor.
- **Usuario** y **Contraseña** son los de la cuenta de correo. La contraseña
  no vuelve a mostrarse nunca: déjala en blanco para conservar la guardada o
  marca **Borrar la contraseña guardada**. Se guarda cifrada y no aparece en el
  registro de auditoría, que solo anota cuándo cambió. Al cambiar de servidor,
  o al pasar a **Sin cifrado**, hay que escribirla de nuevo: la contraseña
  guardada nunca se envía a un servidor distinto del suyo.
- **Nombre del remitente**: si se deja en blanco, los correos salen a nombre
  de la empresa (nombre comercial o razón social).
- Si la pantalla avisa de que la contraseña guardada no se puede leer, el
  técnico ha cambiado la clave de la instalación (`SECRET_KEY`): vuelve a
  escribirla y guarda. Mientras tanto no sale ningún correo por ese servidor.

**Enviar correo de prueba** manda un mensaje a tu propia dirección (la de
**Mi perfil**) con la configuración guardada y dice si ha salido. Si falla,
indica si el servidor rechazó el usuario o la contraseña o si no se pudo
conectar (espera como mucho unos 10 segundos en cada paso de la conexión); el detalle queda en el registro
de la aplicación. Cada administrador puede enviar hasta 10 pruebas por hora.

## Personas y competencia

Estos módulos registran quién trabaja bajo el SGC, qué roles desempeña, la
competencia que exige cada rol y la competencia que cada persona ha acreditado
(apartados 5.3 y 7.2 de ISO 9001:2026). **Roles y responsabilidades** está en
el capítulo **5 Liderazgo** del menú; **Personas**, **Competencias requeridas**
y **Matriz de competencias**, en **7 Apoyo**. Todos los roles consultan las
personas y la competencia; los administradores y los auditores crean y editan;
solo los administradores eliminan. **Capacitaciones** y **Recursos de
capacitación**, también en **7 Apoyo**, se describen en
[Otros registros](#otros-registros).

### Roles y responsabilidades

**Roles y responsabilidades** (`/roles/`) son los roles del SGC, con sus
responsabilidades y sus autoridades (apartado 5.3). Las personas eligen sus
roles en **Personas**, y cada requisito de **Competencias requeridas** cita un
rol. Para añadir un rol, pulse **+ Nuevo rol** y rellene:

- **Nombre** (obligatorio y único: **Ya existe un rol con ese nombre.**);
- **Reporta a**: el rol del que depende, o **— No reporta a ningún rol —**;
- **Responsabilidades** y **Autoridades**, como elementos, uno por línea
  (hasta 500 caracteres cada uno);
- **Procesos**: los procesos de los que el rol es responsable;
- **Compromiso con la calidad** y **Política de calidad**.

Cada rol cita los procesos de los que es responsable (la ficha del proceso
lista los roles responsables; un proceso citado por un rol, o un rol con
procesos, no se elimina). Las responsabilidades y las autoridades se escriben
como elementos, uno por línea (hasta 500 caracteres cada uno). El texto libre
escrito antes se muestra como «Texto anterior» y ya no se edita.

**Reglas:**

- Un rol no puede reportar a sí mismo, y el selector no lo ofrece. Tampoco
  puede reportar a un rol que ya le reporta, directa o indirectamente: **La
  línea de reporte no puede formar un ciclo: ese rol ya reporta, directa o
  indirectamente, a este.**
- No se puede eliminar un rol que citan requisitos de competencia: **No se
  puede eliminar un rol que citan requisitos de competencia; elimínalos o
  asígnalos a otro rol antes.**
- No se puede eliminar un rol que citan sesiones de sensibilización o cambios
  en el SGC: **No se puede eliminar un rol que citan sesiones de sensibilización
  o cambios del SGC: quita la cita de las sesiones en borrador y de los cambios
  que aún se pueden editar; las sesiones cerradas y los demás cambios la
  conservan como evidencia.** Las citas de una sesión cerrada, o de un cambio
  implantado, con la eficacia revisada o cancelado, ya no se pueden quitar: ese
  rol se conserva.
- No se puede eliminar un rol al que reportan otros roles: **No se puede
  eliminar un rol al que reportan otros roles; cambia antes a quién
  reportan.** Las personas que desempeñan un rol eliminado simplemente lo
  pierden.

**Pantallas:**

- **La lista**, por nombre, muestra a quién reporta cada rol, cuántas personas
  lo desempeñan (también las inactivas) y su compromiso con la calidad.
- **La página de un rol** muestra sus textos; su **Línea de reporte**, desde
  el rol del que depende directamente hasta la cúspide; los **Roles que le
  reportan** directamente; las **Personas que lo desempeñan**, y su
  **Competencia requerida**, con el enlace **Ver en competencias**.
- Junto a cada persona que lo desempeña, quien puede consultar las sesiones de
  sensibilización ve su **última sesión cerrada** que cita el rol y a la que
  asistió (fecha con enlace y resultado, **Comprende** o **Requiere
  refuerzo**), o **Pendiente** si no hay ninguna. La última es la de fecha más
  reciente; en empates, la de mayor identificador. Los borradores, las
  sesiones que citan otros roles y las sesiones que se impartieron sin asistir
  no cuentan. El resultado de cada asistente es lo que acredita que entendió
  las responsabilidades y las autoridades comunicadas.
- Quien puede consultar los cambios en el SGC ve además la tarjeta **Cambios
  del SGC que lo citan**, con el estado de cada cambio que lo incluye entre
  sus **Roles afectados**; sin ninguno, **Ningún cambio del SGC cita este
  rol.**
- Cuando un rol tiene requisitos de competencia, roles que le reportan, o lo
  citan sesiones de sensibilización o cambios en el SGC, su página no muestra
  **Eliminar**.

### Personas

**Personas** (`/personas/`) son las personas que realizan trabajos bajo el
SGC. Son independientes de las cuentas de usuario: una persona puede no tener
cuenta.

- **Campos**: **Nombre completo**, **Correo electrónico** (opcional, único
  entre las personas), **Roles** (cualquier número de roles del SGC),
  **Usuario vinculado** (cuenta de usuario vinculada; como máximo una persona
  por usuario), **Activa** y **Notas**.
- **Filtros de la lista**: **Nombre**, **Estado** (**Todas**, **Activas**,
  **Inactivas**) y **Rol**.
- **La página de una persona** muestra sus datos, sus roles y las
  **Competencias acreditadas**, sus **Confirmaciones de lectura** y su estado
  e historial de **Sensibilización · 7.3**.
- **Eliminación**: no se puede eliminar una persona que citan otros registros
  (una no conformidad, una acción, una auditoría, un documento, una revisión,
  un proceso del que es responsable, etc.): **No se puede eliminar una persona
  citada en otros registros; desactívala en su lugar.** En su lugar, desmarque
  **Activa**.

### Competencias requeridas

**Competencias requeridas** (`/competencias/requisitos/`) enumera lo que exige
cada rol. Para añadir un requisito, pulse **+ Nuevo requisito** y rellene:

- **Rol**;
- **Tipo**: **Educación**, **Formación**, **Habilidad** o **Experiencia**;
- **Descripción**;
- **Criterio para evidenciarla**.

La lista se filtra por rol. No se puede eliminar un requisito que citan
competencias acreditadas.

### Competencias acreditadas

En la página de una persona, **+ Añadir competencia** registra una evidencia:

- **Requisito de competencia** (opcional; solo los registros vinculados a un
  requisito cuentan en la matriz);
- **Evidencia** (un texto o una referencia);
- **Capacitación** (opcional; una sesión de capacitación como evidencia);
- **Fecha de obtención** y **Fecha de caducidad** (opcional);
- **Evaluación de la eficacia**: **Pendiente**, **Eficaz** o **No eficaz**;
- **Fecha de evaluación** y **Evaluador** (la persona que evalúa).

**Reglas:**

- La fecha de caducidad no puede ser anterior a la fecha de obtención.
- Una evaluación distinta de pendiente necesita la fecha de evaluación y el
  evaluador: **Una evaluación de eficacia distinta de «pendiente» necesita la
  fecha de evaluación y el evaluador.**
- La fecha de evaluación no puede ser anterior a la fecha de obtención.

En la ficha de una competencia acreditada (**Editar**) puedes **adjuntar
certificados** (PDF, PNG o JPEG, hasta 10 MB). Administradores y auditores los
suben; todos los roles los descargan desde la ficha o desde la página de la
persona; solo los administradores los eliminan, indicando el motivo. Una
competencia con certificados no se puede eliminar hasta quitarlos. Por MCP solo
se leen (nombre, tamaño, tipo y SHA-256).

### Matriz de competencias

**Matriz de competencias** (`/competencias/matriz`) muestra, para cada rol con
requisitos, sus personas activas (filas) frente a cada requisito (columnas),
evaluadas a fecha de hoy. Se puede filtrar por **Rol**. Un registro sin fecha
de caducidad no caduca nunca, y uno que caduca hoy sigue siendo válido. Cada
celda enlaza con la página de la persona y muestra uno de estos estados:

| Estado | Significado |
|---|---|
| **Cumplida** | Hay un registro sin caducar evaluado como eficaz, aunque un intento posterior no lo fuera |
| **Pendiente de evaluación** | Si no, el registro sin caducar más reciente sigue pendiente |
| **No eficaz** | Si no, el registro sin caducar más reciente no fue eficaz |
| **Caducada** | Todos los registros han caducado |
| **Falta** | No hay ningún registro |

## No conformidades y acciones correctivas

**No conformidades** (`/no_conformidades/`, apartados 8.7 y 10.2 de ISO 9001:2026)
registra lo que ha fallado, el tratamiento de la salida no conforme, cómo se contuvo, su causa raíz, las acciones
correctivas emprendidas y si fueron eficaces. Todos los roles registran no
conformidades y acciones correctivas.

### Pantallas

- **La lista** se filtra por **Descripción**, **Estado**, **Origen**,
  **Gravedad**, **Detectada el** (fecha de detección) y **Producto o lote**,
  que busca el texto en el producto o servicio y en el lote sin distinguir
  mayúsculas. Cada fila tiene
  **Ver**, **Editar** (mientras está abierta), **PDF** y, para los
  administradores, **Eliminar**.
- **+ Nueva no conformidad** abre el formulario; **Registrar no conformidad**
  la guarda.
- **La página de una no conformidad** (**No conformidad n.º** *N*) muestra su
  **Estado** con el botón de cierre, sus **Datos**, la tabla **Acciones
  correctivas** y, al final, el formulario de cancelación.

### Campos

- **Descripción** y **Fecha Detectada**, ambas obligatorias;
- **Origen**: **Auditoría**, **Cliente**, **Proceso**, **Proveedor** u
  **Otro**;
- **Proveedor (solo con el origen «Proveedor»)**: el proveedor externo que la
  causó (véase [Proveedores externos](#proveedores-externos));
- **Gravedad**: **Mayor**, **Menor** u **Observación**;
- **Responsable** (texto libre heredado) y **Responsable (persona)**;
- **Proceso**: opcional; enlaza con el proceso afectado. Su página muestra las
  no conformidades que lo citan y la lista de procesos las cuenta;
- **Riesgos actualizados a raíz de ella**, **Oportunidades actualizadas a raíz
  de ella** y **No conformidades similares**: opcionales; véase «Vínculos de la
  no conformidad (10.2)», más abajo;
- **Tratamiento de la salida no conforme**: opcional; **Corrección**,
  **Separación**, **Devolución**, **Concesión**, **Reproceso** o **Desecho**;
- **Concesión autorizada por** (una persona) y **Fecha de la concesión**:
  ambos obligatorios solo si el tratamiento es **Concesión**. Con otro
  tratamiento, o sin tratamiento, ambos deben quedar vacíos; para cambiar
  desde **Concesión**, quítalos en el mismo guardado;
- **Justificación de la concesión**: texto opcional;
- **Contención** y **Causa raíz**;
- **Producto o servicio afectado** (hasta 200 caracteres) y **Lote o partida**
  (hasta 100): opcionales;
- **Cantidad afectada**: opcional; un número mayor que cero, con hasta tres
  decimales (se admite coma o punto).

El antiguo campo **Acción Correctiva** en texto libre ya no se escribe ni se
edita: las acciones correctivas se registran como acciones, más abajo. Si una
no conformidad conserva texto de versiones anteriores, la ficha y el PDF lo
muestran, solo de lectura, como **Acción correctiva (texto heredado)**.

La ficha y el PDF muestran también el tratamiento, el proceso, los datos de la
concesión y el producto o servicio, el lote y la cantidad afectada. El
tratamiento no sustituye a las acciones correctivas ni cambia las reglas de
cierre.

### Vínculos de la no conformidad (10.2)

Mientras la no conformidad está abierta, el formulario permite citar:

- los riesgos y las oportunidades que se actualizaron a raíz de ella (véase
  [Riesgos y oportunidades](#riesgos-y-oportunidades));
- otras no conformidades similares. Una no conformidad no puede citarse a sí
  misma.

Su página y su PDF muestran esos vínculos, las no conformidades que la citan
(**Citada como similar por**) y los cambios del SGC que nacen de ella. La página
de cada riesgo u oportunidad muestra **No conformidades que lo citan**.

- Un riesgo, una oportunidad o una no conformidad citados no se pueden eliminar
  hasta quitar la cita; al eliminar una no conformidad desaparecen sus propias
  citas.
- Una no conformidad cerrada o cancelada no admite cambios en sus vínculos.

### Estados

Una no conformidad pasa por **Abierta** → **Acción planificada** → **En
verificación** → **Cerrada**, o termina **Cancelada**. Nadie elige el estado
en el formulario:

- mientras está abierta, sigue a sus acciones correctivas:
  - sin acciones, está **Abierta**;
  - la primera acción la pasa a **Acción planificada**, donde permanece
    mientras haya alguna acción sin realizar;
  - cuando todas las acciones están realizadas, pasa a **En verificación**;
  - cuando la última acción se verifica como no eficaz, vuelve a **Acción
    planificada**: registre una nueva acción;
- el cierre, la cancelación y la reapertura son botones, que se describen más
  abajo.

### Acciones correctivas

En la página de la no conformidad, **+ Añadir acción** registra una acción:

- **Descripción**;
- **Responsable** (una persona);
- **Fecha prevista**;
- **Fecha de realización**, cuando se ha realizado.

El estado de la acción se deduce de sus datos: **Planificada**, **Realizada**,
**Verificada eficaz** o **Verificada no eficaz**.

- La fecha de realización no puede ser anterior a la fecha de detección, y la
  fecha de detección no puede llevarse más allá de la fecha de realización de
  una acción.
- Una acción verificada ya no se puede editar: **Una acción correctiva
  verificada no se puede modificar.** Un administrador todavía puede
  eliminarla mientras la no conformidad está abierta.

### Verificación de la eficacia

Los administradores y los auditores pulsan **Verificar** en una acción
realizada y registran:

- **Resultado**: **Eficaz** o **No eficaz**;
- **Fecha de verificación**: no anterior a la fecha de realización;
- **Verificada por**: nunca el responsable de la acción, que no aparece en el
  selector;
- **Evidencia**.

Pulse **Registrar verificación**. Solo se puede verificar una acción
realizada: **Solo se puede verificar una acción correctiva realizada; indica
antes su fecha de realización.**

### Cierre, cancelación y reapertura

Al cerrar una no conformidad se guardan quién la cerró y cuándo; la página y
el PDF lo muestran como **Cierre registrado por** y la fecha y hora en que se registró. Al reabrirla se
borran. Las cerradas antes de esta versión y las canceladas no tienen cerrador.

- **Para cerrarla**, un administrador o un auditor pulsa **Cerrar no
  conformidad**. Requiere al menos una acción, todas las acciones realizadas y
  verificadas, y la última acción verificada como eficaz. Una acción anterior
  no eficaz se conserva como evidencia y no impide el cierre cuando una acción
  posterior ha resultado eficaz. Mientras falte algo, la página lo enumera
  bajo **No se puede cerrar todavía:** (por ejemplo, *1 acción pendiente de
  verificar* o *la última acción correctiva no fue eficaz; registra una nueva
  acción correctiva*).
- **Para cancelarla**, un administrador o un auditor escribe el **Motivo de la
  cancelación** al final de la página y pulsa **Cancelar no conformidad**. El
  motivo es obligatorio.
- Una no conformidad cerrada o cancelada, y sus acciones, son de solo
  lectura: **Esta no conformidad está cerrada o cancelada y no se puede
  modificar; un administrador puede reabrirla.**
- **Para reabrirla**, un administrador pulsa **Reabrir**. La no conformidad
  vuelve al estado que corresponde a sus acciones y pierde la fecha de cierre
  y el motivo de cancelación.
- **Eliminar** una no conformidad (administradores) elimina también sus
  acciones correctivas. El hallazgo de auditoría que la abrió sigue
  existiendo, sin el vínculo.

### PDF

**PDF** genera el **Informe de no conformidad**: sus campos, su estado y la
fecha de cierre o de cancelación (con el motivo), y una tabla de sus acciones
correctivas con sus fechas, su estado y su verificación (resultado, fecha,
verificador y evidencia). Incluye también los riesgos, las oportunidades y las
no conformidades similares citados, las que la citan como similar y los cambios
del SGC que nacen de ella.

## Confirmaciones de lectura

**Confirmaciones de lectura** (`/confirmaciones/`), en **Apoyo**,
conserva evidencia de lectura para los apartados 5.1, 5.2 y 7.3. Todos los roles
consultan y crean, para sí mismos o para otra persona. Las de **Documento** son
inmutables, también las antiguas: no se editan ni eliminan. Las de **Objetivos de
calidad** se siguen editando por todos los roles y solo un administrador las elimina
por web. Cada cambio conserva autoría e historial de auditoría.

1. Pulse **+ Nueva confirmación** y elija **Persona**, activa al seleccionarla.
2. Elija **Tipo**: **Documento** exige la **Revisión del documento** actualmente
   vigente, de cualquier categoría y de un documento en uso. Se rechazan borradores,
   revisiones en revisión, aprobadas sin publicar, obsoletas y documentos dados de baja.
   No puedes confirmar dos veces la misma revisión para la misma persona mientras
   exista una confirmación no anulada. **Objetivos de calidad** exige dejar la revisión vacía. No se congela una
   lista de objetivos: puede explicar lo comunicado en **Notas**.
3. Indique **Fecha de confirmación** (hoy por defecto, nunca futura) y las
   **Notas** opcionales; pulse **Crear**.

La lista se filtra por persona, tipo y revisión; muestra primero las fechas
más recientes y, en empates, la última entrada registrada. Los valores desconocidos
no filtran. La ficha permite **Editar** y, para administradores, **Eliminar** solo
para objetivos. No se puede eliminar una persona citada; las claves foráneas
RESTRICT conservan también la revisión citada.

Para corregir una confirmación documental, un Administrador desde la web pulsa
**Anular** e indica el **Motivo de anulación**, obligatorio. La anulación no se
modifica ni se repite: original y motivo permanecen visibles como **Anulada**.
No cuenta para el estado y permite registrar otra confirmación correcta.
MCP crea y consulta las confirmaciones, pero nunca anula.

### Documentos que requieren confirmación y estado por persona

En la ficha de cualquier documento, un Administrador web pulsa **Requerir
confirmación de lectura** o **Desactivar requisito de lectura**. La marca empieza
desactivada, también para los documentos existentes. Es una acción explícita y
auditada; no cambia el contenido ni publica una revisión y no está disponible por MCP.

La ficha de cada persona muestra **Estado de lectura de documentos requeridos**:
**Confirmada** si tiene una confirmación no anulada de la revisión vigente y
**Pendiente** si no. Una nueva revisión vigente exige confirmar otra vez sin perder
el historial anterior. Solo se enumeran documentos visibles para quien consulta;
sin revisión vigente se indica **Sin revisión vigente**, nunca el borrador.
**Historial de confirmaciones** conserva también las anuladas y las antiguas,
aunque después se desactive la persona. La ficha documental muestra las
**Lecturas de la revisión vigente**, con persona, fecha y enlace a la confirmación.

Una política se registra como documento de categoría **Política de Calidad**.
Las filas históricas conservan sus revisiones y posibles duplicados sin alterarse;
las reglas de vigencia y unicidad se aplican a nuevas confirmaciones. No es una firma
electrónica ni una prueba automática de comprensión, y no cambia la visibilidad del texto documental.

Al actualizar PostgreSQL, la migración completa las categorías documentales
que faltaban. Deshacerla elimina las confirmaciones, pero conserva los valores
añadidos al enumerado nativo para no arriesgar los documentos existentes.

## Sesiones de sensibilización

**Sensibilización** (`/sensibilizacion/`), en **Apoyo**, registra
las sesiones del apartado 7.3. Todos los roles consultan, crean, editan y cierran
sesiones en la web; solo los administradores eliminan borradores. Cada cambio
conserva autoría y auditoría, también los resultados de los asistentes.

1. Pulse **+ Nueva sesión**, indique fecha y **Impartida por** (persona activa).
2. Marque al menos un tema de la lista fija: a) política de la calidad;
   b) objetivos pertinentes; c) contribución a la eficacia del SGC y beneficios
   de mejorar el desempeño; d) implicaciones de incumplir sus requisitos; y
   cultura de la calidad y comportamiento ético (sin letra). Las sesiones
   anteriores no tienen marcado este último tema.
3. Seleccione al menos un asistente activo y, opcionalmente, revisiones
   documentales exactas. Se admite cualquier revisión existente; a diferencia de
   las nuevas confirmaciones de lectura documental, no exige vigencia. Sus
   identificadores no dan acceso al texto.
   Si la sesión comunicó las responsabilidades y las autoridades de uno o
   varios roles (apartado 5.3), elíjalos en **Roles cuyas responsabilidades y
   autoridades se comunicaron (opcional)**. Como las revisiones documentales,
   los roles se pueden cambiar y quitar solo mientras la sesión es un
   borrador, y quedan fijados al cerrarla; las sesiones anteriores no citan
   ninguno. Un rol desconocido se rechaza (**El campo «role_ids» no
   corresponde a ningún rol.**).
   Añada la evidencia o referencia, como un acta o una lista de asistencia.
4. En la ficha, pulse **Registrar resultado** para cada asistente: **Comprende**
   o **Requiere refuerzo**, comprobado mediante **Pregunta**, **Cuestionario** u
   **Observación**. Si requiere refuerzo, indique la acción que se realizará.
5. Pulse **Cerrar sesión**. Se exige evidencia, asistentes y un resultado
   completo para cada uno. El cierre es irreversible: no se pueden editar ni
   eliminar la sesión, asistentes, resultados, documentos ni foto de objetivos,
   tampoco mediante MCP. Una sesión con refuerzo puede cerrarse si indica la acción.

Si se trató b), el cierre copia los objetivos con estado **Activo** en ese
momento: título, identificador, meta, unidad y sentido (mayor o igual / menor
o igual). El modelo de objetivos no tiene código independiente. La copia incluye todos los
objetivos en estado activo, sin filtrar por las fechas del periodo; no incluye
alcanzados, no alcanzados ni cancelados. La foto se muestra en la ficha, en
**Objetivos comunicados (foto al cierre)**, y no cambia al editar, cancelar o
eliminar después un objetivo. Sin b), queda vacía.
Las confirmaciones de lectura existentes no se modifican ni obtienen esta foto.

La lista permite filtrar por estado y persona que impartió la sesión; los
valores desconocidos se ignoran. Las personas y revisiones citadas no se pueden
eliminar, ni los roles citados (véase [Roles y responsabilidades](#roles-y-responsabilidades));
las personas desactivadas posteriormente conservan sus citas históricas.
La ficha de la sesión muestra sus roles, o **Sin roles citados.** El registro
no evalúa automáticamente la comprensión ni custodia los archivos referenciados.

### Estado por persona

Desde la lista de sesiones, pulse **Estado por persona** (`/sensibilizacion/estado`).
Todos los roles consultan esta lista de personas activas, ordenada por nombre:
última sesión **cerrada** a la que asistió cada persona (fecha y enlace), su
resultado, estado y motivo pendiente. Impartir una sesión sin asistir no cuenta.
La última es la de fecha más reciente; en empates, la de mayor identificador.
Los borradores no cuentan, aunque tengan resultados.

| Estado | Motivo |
|---|---|
| **Pendiente** | **Sin sesión**: no tiene ninguna sesión cerrada como asistente |
| **Pendiente** | **Requiere refuerzo**: ese es su resultado en la última sesión cerrada |
| **Pendiente** | **Antigüedad mayor que la periodicidad**: la última sesión cerrada es anterior a la fecha límite |
| **Al día** | Su última sesión cerrada tiene resultado **Comprende** y no es anterior a la fecha límite |

Si coinciden refuerzo y antigüedad, se muestra **Requiere refuerzo**. Una nueva
sesión cerrada con resultado **Comprende** y dentro del plazo deja a la persona
al día. Filtre por **Estado** y **Motivo pendiente** y pulse **Buscar**; ambos
se combinan y los valores desconocidos se ignoran. **Limpiar** restaura la lista.
La página de cada persona muestra también su estado y sus sesiones con fecha,
estado, resultado y enlace, incluidos los borradores identificados como tales.
Las personas inactivas conservan esa información en su ficha, pero no aparecen
en la lista de cobertura. Consultar estas pantallas no modifica registros.

**Periodicidad del servidor:** `AWARENESS_PERIOD_MONTHS` es un entero positivo,
con valor predeterminado **12**, definido en `app/config.py`. La administración
puede establecerlo mediante la variable de entorno del mismo nombre antes de
iniciar la aplicación; no se cambia desde estas pantallas. Ambas consultan el
mismo ajuste. La fecha límite es hoy en la zona horaria de la organización menos
ese número de **meses naturales**, ajustando al último día del mes de destino
si no existe el día original. Una sesión en la fecha límite sigue al día;
solo una anterior está pendiente por antigüedad. Por ejemplo, el 30/11/2026,
con 12 meses, el límite es 30/11/2025; con 9 meses, es 28/02/2026. El 29/02/2024,
con 12 meses, es 28/02/2023. La organización determina una periodicidad adecuada,
realiza las sesiones, comprueba la comprensión y custodia la evidencia referenciada.

## Control de documentos

**Documentos** (`/documents/`, apartado 7.5 de ISO 9001:2026) controla la
información documentada del SGC. Un documento conserva su identidad y su
propietario; su texto está en revisiones numeradas (1, 2, 3…) que se revisan
y se aprueban antes de entrar en vigor.

### Quién ve qué

- Todos los roles consultan la revisión en vigor (**Vigente**) de cada
  documento.
- Los borradores, las revisiones en revisión y las revisiones aprobadas aún
  no publicadas solo las ven los administradores y los auditores. Un usuario
  con rol Operativo no ve los documentos que no tienen ninguna revisión
  vigente.
- Los administradores y los auditores crean documentos, redactan borradores,
  los envían a revisión, los rechazan, los publican y adjuntan ficheros. Solo
  los administradores aprueban y dan de baja.

### Pantallas

- **La lista** se filtra por **Categoría**, **Propietario**, **Estado**
  (**Vigente**, **Sin publicar**, que nunca se ha publicado, o **De baja**) y
  **Solo con la revisión periódica vencida**. Muestra el **Código**, el
  **Título**, la **Categoría**, el **Propietario**, la **Revisión vigente**,
  la **Próxima revisión** con la etiqueta **Vencida** y el **Estado**.
- **La página de un documento** muestra sus **Datos**, la revisión vigente con
  su texto y su fichero, la revisión en preparación (para administradores y
  auditores) y el **Historial de revisiones**: número, estado, autor, quien la
  aprobó, fecha de aprobación, vigente desde, obsoleta desde, resumen de
  cambios, último rechazo y fichero.

### Creación de un documento

Pulse **+ Nuevo documento** y rellene:

- **Título** y **Código de Identificación** (único);
- **Categoría**: **Manual de Calidad**, **Procedimiento Operativo**,
  **Instrucción de Trabajo**, **Plan de Acción Correctiva**, **Plan de Acción
  Preventiva**, **Registro de Calidad**, **Informe de Revisión por la
  Dirección**, **Política de Seguridad y Salud Ocupacional**, **Indicador de
  Desempeño**, **Plan de Capacitación**, **Política de Calidad** u **Otro**;
- **Propietario** (una persona; obligatorio);
- **Próxima revisión** (fecha de la siguiente revisión periódica; opcional);
- **Autor de la revisión 1** y **Contenido** (el texto de la revisión 1).

El documento empieza con la revisión 1 en **Borrador**.

**Editar datos** cambia después los campos propios del documento. El código
solo se puede cambiar hasta que se publica una revisión; a partir de entonces
se muestra en modo de solo lectura y se rechaza cualquier cambio.

### Flujo de revisiones

| Estado | Significado | Paso siguiente |
|---|---|---|
| **Borrador** | Borrador en redacción | **Enviar a revisión** |
| **En revisión** | Pendiente de aprobación | **Aprobar** o **Rechazar** (vuelve a borrador) |
| **Aprobado** | Aprobado, aún no vigente | **Publicar** |
| **Vigente** | En vigor | La sustituye la siguiente revisión publicada |
| **Obsoleto** | Sustituido o dado de baja; se conserva como evidencia | Ninguno |

1. **Redactar.** **Editar borrador** cambia el **Contenido**, el **Resumen de
   cambios** y el **Autor de la revisión**.
2. **Enviar.** **Enviar a revisión** requiere el resumen de cambios: **El
   resumen de cambios es obligatorio para enviar la revisión a revisión.**
3. **Aprobar o rechazar.**
   - Un administrador pulsa **Aprobar** y elige en **Aprobada por** a la
     persona que aprueba. Quien aprueba nunca puede ser el autor de la
     revisión: el autor no puede ser ni la persona indicada ni la persona
     vinculada al usuario que aprueba (**El autor de una revisión no puede
     aprobarla.**).
   - **Rechazar** devuelve la revisión a borrador con un **Motivo del
     rechazo**, que el historial muestra como **Último rechazo**.
4. **Publicar.** **Publicar** pone en vigor una revisión aprobada desde hoy;
   la revisión a la que sustituye pasa a **Obsoleto** el mismo día. Las
   revisiones vigentes u obsoletas ya no cambian nunca.
5. **Siguiente revisión.** En un documento vigente sin nada en preparación,
   **+ Nueva revisión** inicia un borrador a partir del texto vigente; indique
   su **Autor de la revisión** y, si lo desea, un resumen de cambios. Un
   documento tiene como máximo una revisión en preparación (**El documento ya
   tiene una revisión en preparación.**) y como máximo una vigente.
6. **Descartar.** **Descartar borrador** elimina un borrador posterior y su
   fichero. La revisión 1 de un documento que nunca ha estado vigente no se
   puede descartar: dé de baja el documento.

### Publicar la política para partes interesadas externas

1. Cree un documento de categoría **Política de Calidad** y ponga su revisión
   aprobada en **Vigente** siguiendo el flujo de revisiones.
2. Como administrador, abra su ficha y pulse **Activar publicación pública** en
   **Publicación externa**. Esta acción queda atribuida y auditada; no está
   disponible para auditores, operativos ni MCP.
3. Comparta la URL que muestra la ficha: `/politica-calidad`. No requiere inicio
   de sesión y no incluye la navegación ni el menú de usuario internos.

El público ve únicamente el título, número de revisión, fecha de entrada en
vigor, texto y enlace de descarga del fichero de la revisión **Vigente** de las
políticas cuya publicación se haya activado. No ve borradores, revisiones
obsoletas, otros documentos, autores, aprobadores, notas internas ni auditoría.
El fichero es exactamente el adjunto verificado de esa revisión; no se genera
un PDF nuevo si no existe un adjunto.

**Activar publicación pública** no pone en vigor un borrador: sin revisión
vigente no se muestra ningún contenido. Una nueva revisión que entra en vigor
sustituye automáticamente a la anterior en la página pública y su enlace de
descarga anterior deja de estar disponible. **Desactivar publicación pública**
retira el acceso público al texto y al fichero; la baja también los oculta. Las
respuestas públicas no se almacenan en caché, aunque no se pueden retirar las
copias que alguien ya haya descargado. Desactive la publicación antes de
cambiar la categoría del documento. Cuando no hay políticas disponibles, la
página muestra un mensaje neutro, sin indicar si existen políticas internas.

La disponibilidad pública no registra por sí sola a quién se ha difundido la
política ni acredita su comprensión.

### Ficheros adjuntos

Cada revisión puede llevar un fichero: PDF, DOCX, XLSX u ODT.

- **Para adjuntarlo** mientras la revisión es un borrador, elija el fichero
  bajo la revisión en preparación y pulse **Adjuntar**. Un fichero nuevo
  sustituye al anterior; **Quitar fichero** lo quita.
- La página muestra el tamaño máximo (20 MB, salvo que el servidor fije otro).
- El tipo de fichero se comprueba por su contenido además de por su
  extensión:
  - **Solo se admiten ficheros PDF, DOCX, XLSX u ODT.**;
  - **La extensión del fichero no corresponde a su contenido.**;
  - **El fichero está vacío.**
- Una vez vigente, la revisión y su fichero no cambian nunca.
- **Descarga:** todos los roles descargan el fichero de la revisión vigente;
  solo los administradores y los auditores descargan los ficheros de las demás
  revisiones. El fichero siempre se descarga; el navegador no lo abre.

Cómo almacena el servidor los ficheros y cómo se hacen sus copias de
seguridad se explica en la
[guía de operaciones](operaciones.md#ficheros-adjuntos-de-los-documentos).

### Origen, conservación y disposición (7.5.3)

- **Origen externo**: al crear o editar un documento puede marcarse e
  indicarse el **Emisor**, obligatorio si el origen es externo y vacío si es
  interno. La lista filtra por **Origen** (interno o externo).
- **Conservación (meses)**: cuánto tiempo se conservan las revisiones
  obsoletas desde que dejan de estar vigentes; vacío significa siempre.
- Cuando termina la conservación, la revisión aparece en **Revisiones con la
  conservación cumplida**, que ven los administradores y los auditores.
- Un administrador registra su **disposición**: **Destruida** o **Archivada
  fuera del sistema**, con fecha (no futura ni anterior al fin de la
  conservación), persona y nota. La disposición no se puede modificar ni
  eliminar. El fichero de una revisión destruida ya no se puede descargar,
  pero se conservan su nombre y su huella SHA-256 como evidencia.

### Baja

Los documentos nunca se eliminan. Un administrador pulsa **Dar de baja** y
escribe el **Motivo de la baja**:

- la revisión vigente pasa a obsoleta;
- se registran la fecha, el motivo y la persona del administrador;
- el documento pasa a ser de solo lectura (**El documento está dado de baja y
  no se puede modificar.**) y muestra **De baja**.

### Revisión periódica

Un documento en uso cuya fecha de **Próxima revisión** ha pasado aparece
marcado como **Vencida** en la lista y en su página. La tarjeta **Revisión de
documentos** del panel de control enumera las revisiones vencidas o que
vencen en los próximos 30 días, y un correo semanal se lo recuerda a los
propietarios y a los administradores (véase
[Notificaciones por correo electrónico](#notificaciones-por-correo-electrónico)).
Actualizar la fecha de la próxima revisión con **Editar datos** quita la
marca.

## Programa de auditoría, auditorías y hallazgos

Las auditorías internas (apartado 9.2 de ISO 9001:2026) se planifican en un
programa anual, las realiza un equipo independiente y se documentan con
hallazgos clasificados. Los hallazgos de no conformidad alimentan el ciclo de
acciones correctivas. Los administradores y los auditores usan estas
pantallas; los usuarios con rol Operativo no tienen acceso.

### Programa de auditoría

**Programas de auditoría** (`/programas-auditoria/`, apartado 9.2.2) contiene
un programa por año.

- **Para crearlo**, pulse **+ Nuevo programa** y rellene **Año** (de 2000 a
  2100, un programa por año), **Objetivos** y **Alcance**. Empieza en
  **Borrador**.
- **Para aprobarlo**, un administrador pulsa **Aprobar** en su página y elige
  **Aprobado por**. El selector empieza con la persona del propio
  administrador, y la fecha de aprobación es la de hoy. El programa pasa a
  **Aprobado**.
- El año de un programa aprobado no cambia nunca, ni tampoco el de un
  borrador que ya tiene auditorías.
- **La página del programa** muestra su estado y su aprobación, sus objetivos
  y su alcance, y **Auditorías del programa**: cada auditoría con su fecha,
  su área, su auditor jefe, su estado y sus hallazgos contados por tipo
  (hasta las primeras 100 auditorías). **+ Nueva auditoría** en esa página
  crea una auditoría ya incluida en el programa.
- **Procesos planificados** (apartado 9.2.2 a): en la página del programa,
  **+ Añadir proceso** pide el proceso, la **Frecuencia de auditoría**
  (**Mensual**, **Trimestral**, **Semestral**, **Anual** o **Bienal**), el
  **Método de auditoría** (**En el lugar**, **A distancia**, **Revisión
  documental** o **Mixta**) y la **Importancia del proceso** (por qué importa:
  resultados de auditorías anteriores o riesgos; hasta 1000 caracteres). Cada
  proceso aparece una sola vez y se puede editar o quitar también en un
  programa aprobado. Junto a cada proceso se listan las auditorías del
  programa que lo citan, sin contar las canceladas, y **Sin auditar** si no
  hay ninguna. El PDF del programa repite esa tabla.
- No se puede eliminar un programa que tiene auditorías: **No se puede
  eliminar un programa que tiene auditorías; quítalas antes.** Al eliminar un
  programa sin auditorías se eliminan también sus procesos planificados.
- **PDF** genera el programa: año, estado, quien lo aprobó y fecha de
  aprobación, objetivos y alcance, y todas las auditorías por fecha con su
  área, su auditor jefe, su estado y sus hallazgos por tipo.

### Auditorías

**Auditorías** (`/auditorias/`) muestra las auditorías de diez en diez y se
filtra por **Área auditada**, **Auditor**, **Estado**, **Desde** y **Hasta**
(intervalo de fechas). Haga clic en el área de una auditoría para abrir su
página.

**Para planificar una auditoría**, pulse **+ Nueva auditoría** y rellene:

- **Área Auditada** y **Fecha**;
- **Programa de auditoría** (opcional): la fecha de la auditoría debe caer en
  el año del programa;
- **Auditor** (texto heredado) y **Auditor (persona)**: el auditor jefe;
- **Equipo auditor** (varias personas);
- **Responsable del área auditada** (una persona);
- **Objetivos de la auditoría** (opcional; cláusula 9.2.2), **Alcance** y
  **Criterios de auditoría** (por ejemplo, *ISO 9001:2026, procedimientos
  internos*). Las auditorías anteriores se quedan sin objetivos; muestran
  **—** hasta que se rellenen;
- **Resultado** (obligatorio): el resumen del informe;
- **Conclusión del informe** (**Conforme**, **Conforme con observaciones** o
  **No conforme**), **Fecha del informe** e **Informado a** (la persona a
  quien se comunicaron los resultados; apartado 9.2.2 e). Los tres son
  obligatorios para pasar la auditoría a **Completada**; si falta alguno, el
  formulario vuelve con **Para completar la auditoría indica la conclusión,
  la fecha del informe y la persona a quien se informó.** La fecha del informe
  no puede ser posterior a hoy ni anterior a la de la auditoría. Las
  auditorías que ya estaban completadas antes siguen guardándose sin informe;
- **Procesos auditados** (varios): los procesos que cubre la auditoría. Un
  proceso citado no se puede eliminar;
- **Estado**: **Pendiente**, **En Proceso**, **Completada** o **Cancelada**.

La página y el PDF de la auditoría muestran el **Informe · 9.2.2 e** y los
**Procesos auditados**.

El antiguo campo **Acción Correctiva** de la auditoría ya no se edita: las
acciones nacen de los hallazgos. Si hay texto de versiones anteriores, la ficha
y el PDF lo muestran como **Acción correctiva (texto heredado)**.

**Independencia.** Ni el auditor jefe ni ningún miembro del equipo pueden ser
el responsable del área auditada. El formulario vuelve con el motivo: **El
auditor jefe no puede ser el responsable del área auditada.** o **Ningún
miembro del equipo auditor puede ser el responsable del área auditada.**

**La página de la auditoría** (**Auditoría n.º** *N*) muestra la
planificación, los objetivos, el alcance y los criterios, el resultado y los
**Hallazgos**.

**Eliminar** una auditoría (administradores) se rechaza mientras tenga
hallazgos: **No se puede eliminar una auditoría que tiene hallazgos; elimina
antes sus hallazgos.**

**PDF** genera el **Informe de auditoría**: programa, área, responsable del
área, auditor jefe, equipo, fecha, estado, objetivos, alcance, criterios,
resultado y acción correctiva, y una tabla de hallazgos (tipo, cláusula, descripción,
evidencia y número de no conformidad).

### Hallazgos

En la página de la auditoría, **+ Añadir hallazgo** registra un hallazgo:

- **Tipo**: **No conformidad mayor**, **No conformidad menor**,
  **Observación** u **Oportunidad de mejora**;
- **Cláusula de la norma** (opcional): números separados por puntos del 4 al
  10, como `8.5.1`;
- **Descripción** (obligatoria) y **Evidencia**.

**Reglas:**

- Un hallazgo nunca pasa a otra auditoría.
- Una auditoría completada sigue admitiendo hallazgos. Los hallazgos de una
  auditoría cancelada son de solo lectura: **No se pueden añadir ni modificar
  hallazgos de una auditoría cancelada.**

### No conformidades abiertas por hallazgos

Un hallazgo **No conformidad mayor** o **No conformidad menor** abre su no
conformidad al guardarse, y la confirmación la indica (**Se ha abierto la no
conformidad n.º** *N*). La no conformidad toma:

- el origen **Auditoría** y la gravedad **Mayor** o **Menor**;
- la fecha de la auditoría como fecha de detección;
- la descripción *Hallazgo de auditoría (área, fecha): descripción del
  hallazgo*;
- el responsable del área auditada como responsable, si esa persona está
  activa.

El hallazgo queda vinculado a la no conformidad, que sigue después el
[ciclo de acciones correctivas](#no-conformidades-y-acciones-correctivas).
A partir de entonces:

- cambiar el hallazgo entre *mayor* y *menor* cambia la gravedad de la no
  conformidad solo mientras esta está **Abierta**; en otro caso, el cambio se
  rechaza;
- cambiar el hallazgo a otro tipo conserva la no conformidad y el vínculo;
  volver al tipo anterior reutiliza ese vínculo, o abre una nueva no
  conformidad si la anterior se eliminó;
- las demás modificaciones nunca afectan a la no conformidad, que es un
  registro propio;
- eliminar un hallazgo (administradores) nunca elimina su no conformidad, y
  eliminar la no conformidad borra el vínculo del hallazgo.

## Contexto de la organización

**Contexto** (`/contexto/`), en el menú **Contexto**, es el registro de las
cuestiones externas e internas del apartado 4.1 de ISO 9001:2026: los factores
que pueden afectar a la capacidad de la organización para lograr los
resultados previstos de su SGC. Recoge también lo que la norma pide decidir
sobre el cambio climático: si es una cuestión pertinente. Todos los roles
consultan el registro; los administradores y los auditores crean y editan
cuestiones; solo los administradores las eliminan.

### La cuestión

Pulse **+ Nueva cuestión** y rellene:

- **Tipo**: **Externa** o **Interna**;
- **Categoría (según el tipo)**: en una cuestión externa, **Política**,
  **Económica**, **Social**, **Tecnológica**, **Legal** o **Ambiental**; en
  una interna, **Cultura**, **Recursos**, **Conocimiento**, **Desempeño** o
  **Estructura**. El selector ofrece los dos grupos, pero el sistema rechaza
  una categoría del otro tipo: **La categoría no corresponde al tipo: una
  cuestión externa es política, económica, social, tecnológica, legal o
  ambiental, y una interna, de cultura, recursos, conocimiento, desempeño o
  estructura.**;
- **Título** y **Descripción**;
- **Efecto** sobre los resultados del SGC: **Positivo**, **Negativo** o
  **Neutro**;
- **Pertinente para el SGC** (**Sí** o **No**) y **Justificación de la
  pertinencia (obligatoria si no es pertinente)**;
- **Relacionada con el cambio climático**;
- **Responsable** (una persona, opcional);
- **Fecha de identificación**: nunca futura (**La fecha de identificación no
  puede ser futura.**);
- **Próxima revisión** (opcional): nunca anterior a la fecha de
  identificación;
- **Estado**: **Vigente** o **Superada**;
- **Notas**.

La página de una cuestión superada muestra además **Superada el**, la fecha en
que pasó a ese estado. La fija el sistema, no se escribe: se pone al marcar la
cuestión como **Superada** y se borra si vuelve a ser **Vigente**.

### Pertinencia y cambio climático

- Una cuestión no pertinente explica por qué: **Indica por qué la cuestión no
  es pertinente («justificacion_pertinencia»).**
- Marque **Relacionada con el cambio climático** en las cuestiones que tienen
  que ver con él, sean pertinentes o no. El registro deja así constancia de
  que la organización ha determinado si el cambio climático es una cuestión
  pertinente: una cuestión marcada y pertinente lo afirma; una marcada y no
  pertinente lo descarta, con su justificación.
- Una cuestión que deja de aplicar pasa a **Superada**: no se elimina y queda
  como evidencia.
- **Historial de la pertinencia.** Cada vez que cambia **Pertinente para el
  SGC** o su justificación, el sistema anota en **Historial de la pertinencia**
  la fecha, quién lo hizo y los valores anterior y nuevo (**Pertinente**,
  **Justificación anterior** y **Justificación nueva**). Las anotaciones no se
  pueden editar ni eliminar.
- **Regla de vencimiento.** Una cuestión vigente cuya **Próxima revisión** es
  anterior a hoy muestra **Revisión vencida**, y el panel de control la
  señala.

### Pantallas

- **La lista**, por tipo, categoría y título, se filtra por **Tipo**,
  **Categoría**, **Pertinente**, **Cambio climático**, **Estado**,
  **Responsable** y **Revisión vencida**. Muestra de cada cuestión su efecto,
  su pertinencia, si se relaciona con el cambio climático (**Clima**), su
  responsable, su próxima revisión (con una etiqueta si está vencida), su
  estado y cuántos riesgos y oportunidades nacen de ella.
- **La página de una cuestión** muestra todos sus campos, el **Historial de la
  pertinencia**, enlaza sus riesgos y sus oportunidades, y abre las listas de riesgos y de oportunidades filtradas
  por ella.
- **Eliminación**: solo se puede eliminar una cuestión a la que no cita ningún
  riesgo ni oportunidad. En otro caso, su página no muestra **Eliminar** y el
  sistema la rechaza: **No se puede eliminar una cuestión del contexto a la
  que se refieren riesgos u oportunidades; quítala antes de esos registros.**

### Riesgos y oportunidades de una cuestión

Un riesgo o una oportunidad puede indicar la **Cuestión del contexto** de la
que nace (véase [Riesgos y oportunidades](#riesgos-y-oportunidades)). El
selector solo ofrece las cuestiones vigentes, y el sistema rechaza una
superada: **La cuestión del contexto está superada; elige una vigente.** Un
registro que ya citaba una cuestión que después se supera la conserva al
editarse: el selector la muestra con **(superada)**.

## Partes interesadas

**Partes interesadas** (`/partes_interesadas/`), en el menú **Contexto**, es el
registro del apartado 4.2: las partes interesadas pertinentes para el SGC y
sus necesidades y expectativas. Todos los roles consultan, crean y editan
partes interesadas; solo los administradores las eliminan.

Pulse **+ Nueva parte interesada** y rellene:

- **Nombre** (obligatorio y único: **Ya existe una parte interesada con ese
  nombre.**);
- **Tipo**: **Externa** o **Interna**, o **— Sin indicar —**;
- **Pertinente para el SGC**: **Sí**, **No** o **Sin evaluar**;
- **Responsable** (una persona, opcional);
- **Próxima revisión** (opcional): al indicarla o cambiarla, nunca es anterior
  a hoy (**La fecha de la próxima revisión («fecha_revision») no puede ser
  anterior a hoy.**);
- **Tiene requisitos relacionados con el cambio climático**;
- **Necesidades y Expectativas**, **Requisitos Identificados** y **Objetivo
  Estratégico**.

Las partes interesadas registradas antes de estos campos aparecen **Sin
evaluar** y sin tipo hasta que se editan.

- **La lista**, por nombre, muestra el tipo, la pertinencia, los requisitos
  climáticos (**Clima**), el responsable, la próxima revisión (con **Revisión
  vencida** si ya ha pasado, sea o no pertinente la parte) y las necesidades y
  expectativas. El panel de control enlaza la lista filtrada por las que
  tienen la revisión vencida.
- **La página de una parte interesada** muestra su identificación y sus
  textos. Si puede consultar el diseño y desarrollo, también muestra la
  sección **Proyectos de diseño que la citan** (8.3.2), con un enlace y el
  estado de cada proyecto, o **Ningún proyecto de diseño cita esta parte.**
  Los demás usuarios no ven esa sección.
- Un riesgo o una oportunidad puede citar su **Parte interesada**, y un
  proyecto de diseño puede citar las partes interesadas que participan en él
  (véase [Diseño y desarrollo](#diseño-y-desarrollo)); una parte citada por un
  proyecto de diseño no se puede eliminar.

### Requisitos de la parte interesada (4.2 c)

La página de cada parte interesada tiene la sección **Requisitos de la parte
interesada**, con la lista de lo que esa parte requiere y de si el SGC lo
aborda. Los textos libres de arriba (**Requisitos Identificados**) se
conservan tal como están; los requisitos de esta sección son un registro
aparte, uno por requisito.

Pulse **+ Nuevo requisito** y rellene:

- **Requisito** (obligatorio): lo que requiere la parte interesada;
- **¿Lo aborda el SGC?** (obligatorio): **Sí** o **No**; no hay un valor «sin
  decidir» (**Indica si el SGC aborda el requisito.**);
- **Cómo lo aborda el SGC o por qué no** (obligatorio): el proceso o el
  objetivo con el que se aborda o, si la respuesta es **No**, el motivo.

La lista muestra para cada requisito su texto, **Sí** o **No** y la
explicación. **Editar** cambia cualquiera de los tres campos y **Eliminar**
(solo administradores) quita el requisito. Quien puede editar partes
interesadas puede añadir y editar sus requisitos. Un formulario incompleto no
guarda nada y vuelve a mostrarse con los datos escritos y el motivo.

- Una parte interesada con requisitos no se puede eliminar: **No se puede
  eliminar una parte interesada que tiene requisitos; elimina antes sus
  requisitos.**
- Los agentes MCP pueden consultar, crear y modificar requisitos con el módulo
  `stakeholder_requirements`, y listarlos por parte interesada y por si el SGC
  los aborda (véase [`mcp.md`](mcp.md)); MCP no los elimina.
- La aplicación guarda la decisión de la organización; no determina qué
  requisitos son pertinentes ni comprueba que el SGC los cumpla.

## Alcance del SGC

**Alcance del SGC** (`/alcance/`), en el menú **Contexto**, recoge el alcance
del apartado 4.3: la declaración del alcance, los productos y servicios, los
centros y, para cada requisito de los capítulos 4 a 10, si aplica y, si no
aplica, por qué. El alcance se guarda por versiones numeradas. Todos los roles
consultan todas las versiones y sus PDF; los administradores y los auditores
preparan los borradores; solo los administradores los aprueban.

### Versiones y aprobación

| Estado | Significado |
|---|---|
| **Borrador** | La versión en preparación, la única que cambia; solo hay un borrador a la vez |
| **Vigente** | La versión aprobada en vigor; solo hay una |
| **Obsoleto** | Una versión sustituida por otra; se conserva como evidencia |

- **+ Nuevo borrador** empieza la versión siguiente con los textos y la
  aplicabilidad de la versión vigente, que se cambian después. En el primer
  borrador aplican todos los requisitos y la declaración es obligatoria: **La
  primera versión del alcance necesita su declaración («declaracion»).**
- Mientras hay un borrador, la página del alcance lo enlaza y no ofrece otro:
  **Ya hay un borrador del alcance; modifícalo o elimínalo antes de empezar
  otro.**
- **Editar** cambia los textos del borrador (**Declaración del alcance**,
  **Productos y servicios**, **Centros** y **Notas**), los procesos y los
  documentos que cita y su aplicabilidad. **Eliminar** borra el borrador, y su
  número de versión queda libre.
- **Aprobar**, solo para administradores, pone el borrador en vigor con la
  fecha de hoy y deja obsoleta desde hoy la versión vigente. Queda registrada
  como aprobadora la persona vinculada a su cuenta de usuario (**Tu usuario no
  está vinculado a ninguna persona; vincúlalo para aprobar el alcance.**);
  puede aprobar un borrador que haya preparado usted.
- Las versiones vigentes y obsoletas nunca cambian: **Una versión vigente u
  obsoleta del alcance no se puede modificar.**

### Procesos, documentos y líneas

Un borrador cita los procesos que cubre y los documentos que cita:

- **Procesos que cubre** y **Documentos que cita** (para elegir varios,
  mantenga pulsada la tecla Ctrl, o ⌘ en Mac). De los documentos solo se
  ofrecen los que usted puede consultar.
- **Productos y servicios (uno por línea: nombre | descripción)** y **Centros
  (uno por línea: nombre | descripción)**: cada línea es un producto, un
  servicio o un centro, con su descripción tras la barra vertical, que es
  opcional. Los textos libres anteriores (**Productos y servicios** y
  **Centros**) se conservan tal como estaban.
- Un borrador nuevo copia los procesos, los documentos y las líneas de la
  versión vigente, que se cambian después. Las versiones vigentes y obsoletas
  no cambian, tampoco en estas citas y líneas.
- Un proceso citado por una versión del alcance no se puede eliminar.

### Aplicabilidad

El formulario del borrador tiene una fila por cada uno de los 39 requisitos
del catálogo, de 4.1 a 10.2, con la casilla **Aplica** y una justificación. El
catálogo sigue la numeración de ISO 9001:2026: 6.1 se divide en 6.1.1
**Determinación de riesgos y oportunidades**, 6.1.2 **Acciones para abordar los
riesgos** y 6.1.3 **Acciones para abordar las oportunidades**, y 10.3 forma parte
de 10.1 **Mejora continua**. Desmarque **Aplica** en los requisitos que no aplican y justifique cada uno;
sin justificación, el error aparece en su fila y no se guarda nada: por
ejemplo, **Justifica por qué no aplica el apartado 8.3 (Diseño y desarrollo de
los productos y servicios).**

Las versiones aprobadas antes de la numeración de 2026 no se reescriben: la
página y el PDF de una versión muestran exactamente las filas que guardó, con sus
propios apartados (6.1, 10.3), y nunca una fila de 2026 que no guardó. Un
borrador nuevo que parte de una de esas versiones hereda con esta regla: cada
uno de 6.1.1, 6.1.2 y 6.1.3 toma lo que decía 6.1, y 10.1 aplica cuando
aplicaban 10.1 y 10.3, y conserva la justificación que guardara cualquiera de
los dos; si no, no aplica y conserva la justificación de cada uno de los que no
aplicaban. Las justificaciones se unen en el orden de los apartados. Un borrador que aún
guarda apartados de 2015 los muestra hasta que se escribe su aplicabilidad: su
formulario ya muestra las filas de 2026 y, al guardarlo, el borrador se
convierte con la misma regla. Aprobarlo sin guardar aprueba lo que guarda, y el
borrador siguiente lo convierte. Si se envía 6.1 o 10.3, aparece **Apartados
desconocidos en «aplicabilidad»: 6.1. Se admiten los del catálogo, de 4.1 a
10.2.**

### Pantallas del alcance

- **Alcance del SGC** muestra la versión vigente: su número, su estado, su
  aprobación, la declaración, los productos y servicios, los centros (con sus
  líneas), las notas, los **Procesos que cubre**, los **Documentos que cita** y
  la tabla **Aplicabilidad de los requisitos**. Sin versión vigente
  muestra **Todavía no hay un alcance aprobado.** y enlaza el borrador, si lo
  hay.
- **Historial** lista todas las versiones, de la más reciente a la más
  antigua, con su estado, cuántos procesos, documentos, productos y servicios
  y centros recoge cada una, quién la aprobó y cuándo, y desde cuándo está
  obsoleta.
- **La página de una versión** muestra lo mismo que la vigente y, en un
  borrador, **Editar**, **Eliminar** y **Aprobar** según el rol.

### PDF del alcance

**PDF**, en la página del alcance vigente y en la de cada versión, genera esa
versión del alcance (`alcance_sgc_v<N>.pdf`):

- la versión, su estado, quién la aprobó y cuándo, desde cuándo está
  obsoleta, y cuántos requisitos aplican y cuántos no;
- la declaración del alcance, los productos y servicios, los centros y las
  notas, con las líneas de productos, servicios y centros, los procesos que
  cubre y los documentos que cita;
- la tabla de aplicabilidad: apartado, requisito, **Aplica** o **No aplica**
  y justificación;
- al final, los requisitos que no aplican con su justificación, o **Todos los
  requisitos aplican.**

Cualquier versión se exporta, también un borrador, que el PDF identifica por
su estado. Sin versión vigente, el PDF del alcance vigente no se genera:
**No hay ninguna versión vigente del alcance.**

## Procesos

**Procesos** (`/procesos/`), en el menú **Contexto**, es el mapa de procesos del
SGC (apartados 4.4 y 8.1 de ISO 9001:2026): los procesos, su responsable, lo
que reciben y lo que entregan, los recursos y los criterios con que funcionan
y los procesos con los que interactúan. Los objetivos de la calidad y los
riesgos y oportunidades eligen su proceso en este registro. Todos los roles
consultan los procesos; los administradores y los auditores los crean y los
editan; solo los administradores los eliminan.

### El proceso

Para añadir un proceso, pulse **+ Nuevo proceso** y rellene:

- **Nombre** (obligatorio y único: **Ya existe un proceso con ese nombre.**);
- **Tipo**: **Estratégico**, **Operativo** o **Soporte** (opcional);
- **Responsable**: la persona responsable del proceso (opcional);
- **Procesos relacionados**: los procesos con los que interactúa (para elegir
  varios, mantenga pulsada la tecla Ctrl, o ⌘ en Mac);
- **Procesos anteriores (entregan sus salidas a este)** y **Procesos
  siguientes (reciben las salidas de este)**: la secuencia del proceso;
- **Información documentada que cita**: los documentos que consulta o usa;
- **Entradas**, **Salidas** y **Recursos**;
- **Criterios de operación** (8.1) y **Criterios de aceptación** de sus
  salidas;
- **Notas**.

«Control de proveedores externos» ya no se marca a mano: es «Sí» cuando al
menos un proveedor cita el proceso.

**Reglas:**

- La relación vale en ambos sentidos: la página de cada proceso relacionado
  también muestra este. Un proceso no puede relacionarse consigo mismo, y el
  selector no lo ofrece.
- Al editar, los procesos relacionados elegidos sustituyen a los anteriores;
  si no elige ninguno, el proceso deja de estar relacionado con otros.
- La secuencia tiene sentido: un proceso anterior entrega sus salidas a este y
  uno siguiente recibe las suyas, y la página de cada uno lo muestra. Un
  proceso no puede ser anterior ni siguiente de sí mismo: **Un proceso no
  puede ser anterior ni siguiente de sí mismo.**
- Al editar, los procesos anteriores, los siguientes y los documentos elegidos
  sustituyen a los anteriores. De los documentos solo se ofrecen los que usted
  puede consultar.

### Pantallas

- **La lista**, por nombre, muestra el tipo, el responsable y cuántos procesos
  relacionados, objetivos de la calidad y riesgos y oportunidades tiene cada
  proceso. **Filtros**: **Tipo** y **Responsable** (solo se ofrecen las
  personas responsables de algún proceso).
- **La página de un proceso** muestra todos sus campos, sus **Procesos
  relacionados**, sus **Procesos anteriores** y **Procesos siguientes**, la
  **Información documentada** que cita, el **Alcance del SGC** que lo cita
  (las versiones del alcance que lo cubren) y los **Registros que citan el proceso**: **Objetivos de
  calidad**, **Riesgos** y **Oportunidades**, cada uno con su enlace, y, para
  quien puede leer auditorías, las **Auditorías · 9.2** que lo citan y los
  **Programas de auditoría · 9.2.2** que lo planifican. Un proceso citado así
  no se puede eliminar. También
  muestra su **Plan de control operacional · 8.1** y sus condiciones de ambiente.
  La tarjeta **Cambios en el SGC · 6.3** lista los cambios existentes que lo
  citan, con título, estado y enlace, por fecha de propuesta más reciente y,
  en caso de empate, último registrado, como el registro de cambios. Es de
  solo consulta y respeta el permiso de lectura de los cambios; no crea
  registros nuevos. Sin citas, muestra **Ningún cambio en el SGC cita este proceso.**
  Un proceso citado por un cambio no ofrece **Eliminar**.
- **Eliminación**: solo se puede eliminar un proceso que no tiene procesos
  relacionados ni secuencia, que no cita documentos y al que no cita ningún
  objetivo, riesgo, oportunidad ni versión del alcance. En otro
  caso, su página no muestra **Eliminar** y el sistema rechaza la eliminación
  con uno de estos mensajes:
  - **No se puede eliminar un proceso relacionado con otros procesos; quita
    antes esas relaciones.**
  - **No se puede eliminar un proceso al que se refieren objetivos de calidad;
    quítalo antes de esos objetivos.**
  - **No se puede eliminar un proceso al que se refieren riesgos u
    oportunidades; quítalo antes de esos registros.**
  - **No se puede eliminar un proceso con procesos anteriores o siguientes;
    quita antes esa secuencia.**
  - **No se puede eliminar un proceso que cita documentos; quita antes esas
    citas.**
  - **No se puede eliminar un proceso al que se refieren versiones del alcance;
    quítalo antes de esas versiones.**
  - **No se puede eliminar un proceso vinculado a proveedores externos;
    quítalo antes de esos proveedores.**
  - **No se puede eliminar un proceso afectado por cambios en el SGC.**

## Riesgos y oportunidades

**Riesgos** (`/riesgos/`) y **Oportunidades** (`/oportunidades/`), en el menú
**Planificación**, son los dos registros del apartado 6.1 de ISO 9001:2026, que trata
los riesgos y las oportunidades como conceptos separados. Un riesgo se valora
por su probabilidad y su impacto; una oportunidad, por su beneficio y su
viabilidad. Cada registro tiene sus acciones, con responsable, fecha límite y
evaluación de la eficacia, y una valoración residual en el caso de los
riesgos. Todos los roles consultan los dos registros y sus PDF. Los
administradores y los auditores crean y editan registros, y añaden, editan y
evalúan acciones; solo los administradores eliminan.

### El registro

Pulse **+ Nuevo riesgo** o **+ Nueva oportunidad** y rellene:

- **Título** y **Descripción**;
- **Origen**: **Interno** o **Externo** a la organización;
- **Parte interesada** (opcional; véase
  [Partes interesadas](#partes-interesadas)), **Cuestión del contexto**
  (opcional; solo las vigentes, véase
  [Contexto de la organización](#contexto-de-la-organización)) y **Proceso**
  (opcional; véase [Procesos](#procesos));
- **Responsable** (una persona);
- la valoración, el **Tratamiento** del riesgo o la **Decisión** sobre la
  oportunidad (véase [Valoración](#valoración)) y el **Estado** (véase
  [Estados y revisión](#estados-y-revisión));
- **Fecha de identificación**: el formulario empieza con la de hoy; nunca es
  futura;
- **Próxima revisión** (opcional): nunca anterior a la fecha de
  identificación;
- **Notas**.

Un registro con acciones no se puede eliminar: **No se puede eliminar un
riesgo que tiene acciones; elimina antes sus acciones.** (o el mismo mensaje
para una oportunidad).

### Valoración

Cada valor va de 1 a 5. El producto de los dos valores de una pareja da el
nivel del riesgo o la prioridad de la oportunidad:

| Registro | Valores | Resultado |
|---|---|---|
| Riesgo | **Probabilidad (1-5)** × **Impacto (1-5)** | **Nivel**: **Bajo** 1–4, **Medio** 5–9, **Alto** 10–16, **Crítico** 20–25 |
| Oportunidad | **Beneficio (1-5)** × **Viabilidad (1-5)** | **Prioridad**: **Baja** 1–6, **Media** 8–12, **Alta** 15–25 |

- Los dos valores de una pareja se indican a la vez o se dejan los dos en
  **Sin valorar**. Mientras tanto, el registro aparece como **Sin valorar**:
  una tarea pendiente que señala el panel de control.
- **Tratamiento** de un riesgo: **Aceptar**, **Mitigar**, **Transferir** o
  **Evitar**. **Decisión** sobre una oportunidad: **Aprovechar**, **Posponer**
  o **Descartar**. Los dos pueden quedar en **— Sin decidir —**.
- **Valoración residual** de un riesgo: **Probabilidad residual (tras las
  acciones)** e **Impacto residual (tras las acciones)** dan el **Nivel
  residual** con las mismas bandas. Necesita antes la valoración del riesgo:
  **La valoración residual necesita antes la valoración del riesgo
  («probabilidad» e «impacto»).**

### Estados y revisión

| Registro | Estados abiertos | Estados cerrados |
|---|---|---|
| Riesgo | **Identificado**, **En tratamiento**, **Controlado** | **Cerrado** |
| Oportunidad | **Identificada**, **En curso** | **Aprovechada**, **Descartada** |

- El estado se cambia en el formulario del registro.
- Un registro cerrado no admite acciones nuevas: **El riesgo está cerrado: no
  admite acciones nuevas.** o **La oportunidad está aprovechada o descartada:
  no admite acciones nuevas.** Sus acciones existentes se siguen editando y
  evaluando.
- **Regla de vencimiento.** Un registro abierto cuya **Próxima revisión** es
  anterior a hoy muestra **Revisión vencida**. Un registro cerrado nunca está
  vencido.

### Acciones

En la página del registro, **+ Nueva acción** registra:

- **Descripción**;
- **Responsable** (una persona);
- **Fecha límite**;
- **Estado**: **Pendiente** (al empezar), **En curso**, **Completada** o
  **Cancelada**;
- **Fecha de finalización (solo si está completada)**: obligatoria en una
  acción completada, nunca futura y solo en ese estado.

Una acción pendiente o en curso cuya fecha límite ya ha pasado muestra
**Vencida**. Una acción nunca pasa a otro registro.

**Evaluación de la eficacia (6.1.2 b).** Una acción completada muestra
**Evaluar eficacia** (o **Reevaluar** si ya se evaluó), que registra:

- **Resultado**: **Eficaz** o **No eficaz**;
- **Fecha de la evaluación**: el formulario empieza con la de hoy; nunca es
  anterior a la finalización de la acción ni futura;
- **Comentario**.

Solo se evalúa una acción completada: **Solo se evalúa la eficacia de una
acción completada.**

### Pantallas

- **La lista** se filtra por **Estado**, **Nivel** (o **Prioridad**),
  **Responsable**, **Proceso**, **Cuestión del contexto**, **Origen**, **Sin
  valorar**, **Revisión vencida** y **Abierto** (o **Abierta**); los riesgos, además, por
  **Probabilidad**, **Impacto** y **Alto o crítico sin acción abierta**.
  Muestra de cada registro su proceso, su responsable, su nivel y su nivel
  residual con el tratamiento (o su prioridad con la decisión), su estado, su
  **Próxima revisión** (con una etiqueta si está vencida) y sus **Acciones
  abiertas** (pendientes o en curso).
- **El mapa de calor**, sobre la lista de riesgos, es una cuadrícula de 5 × 5:
  la probabilidad en las filas (5 arriba) y el impacto en las columnas. Cada
  casilla cuenta los riesgos abiertos valorados con esa probabilidad y ese
  impacto, tiene el color de su nivel y abre la lista filtrada por ella.
- **La página de un registro** muestra su **Valoración** (con el nivel antes y
  después de las acciones en un riesgo), su **Identificación**, su
  **Descripción**, sus **Notas** y la tabla **Acciones**.

### PDF

**PDF**, en cada lista, genera el registro completo a fecha de hoy:

- un resumen de los registros abiertos: cuántos hay por nivel (o prioridad),
  cuántos están **Sin valorar** y cuántos tienen la **Revisión vencida**, y
  cuántos están cerrados;
- en el de riesgos, el mapa de calor como tabla;
- los registros abiertos y, en otra sección, los cerrados, cada grupo por
  nivel (o prioridad) de mayor a menor, con los no valorados al final, y por
  título. De cada registro: proceso, responsable, origen, nivel y nivel
  residual con el tratamiento (o prioridad y decisión), estado, próxima
  revisión y descripción;
- una tabla de sus acciones: descripción, responsable, fecha límite, estado y
  eficacia (resultado, fecha y comentario).

Los riesgos por nivel y las oportunidades por prioridad son también entradas
de la revisión por la dirección (véase [Entradas (9.3.2)](#entradas-932)).

## Objetivos de la calidad

**Objetivos de calidad** (`/objetivos-calidad/`, apartado 6.2 de ISO
9001:2026) registra lo que el SGC se propone lograr, cómo se mide y si va por
buen camino. Todos los roles consultan los objetivos y las mediciones, porque
los objetivos de la calidad deben comunicarse. Los administradores y los
auditores crean, editan, registran mediciones y cambian el estado de un
objetivo; solo los administradores eliminan.

### El objetivo

Pulse **+ Nuevo objetivo** y rellene:

- **Título** y **Descripción**;
- **Proceso** (opcional; los procesos proceden del registro de procesos, véase
  [Otros registros](#otros-registros));
- **Responsable** (una persona);
- **Indicador** y **Unidad** (por ejemplo, %, días);
- **Meta** y **Sentido de la meta**: con **≥ igual o superior a la meta** se
  cumple al alcanzar o superar la meta; con **≤ igual o inferior a la meta**,
  al quedar en la meta o por debajo;
- **Valor inicial** (opcional);
- **Frecuencia de medición**: **Mensual**, **Trimestral**, **Semestral** o
  **Anual**;
- **Fecha de inicio** y **Fecha límite** (no anterior al inicio);
- **Año** (si se deja vacío, toma el año de la fecha de inicio);
- **Recursos necesarios** y **Cómo se evalúan los resultados**.

Los números admiten punto o coma decimal.

### Estados

Un objetivo empieza **Activo**. Su página lo cierra con **Alcanzado**, **No
alcanzado** o **Cancelar** (estado **Cancelado**); **Reactivar** lo vuelve a
activar. Solo un objetivo activo admite mediciones.

### Mediciones

En la página del objetivo, **+ Nueva medición** registra:

- **Fecha**: el formulario empieza con la de hoy;
- **Valor**;
- **Registrada por**: el formulario empieza con su propia persona;
- **Comentario**.

**Reglas:**

- Una medición por objetivo y fecha: **El objetivo ya tiene una medición en
  esa fecha.**
- La fecha está dentro del periodo del objetivo y nunca es futura.
- Las mediciones solo se añaden, editan y eliminan mientras el objetivo está
  **Activo**: **Solo se pueden añadir o modificar mediciones de un objetivo
  activo.**
- Cuando un objetivo tiene mediciones, su meta y su sentido quedan fijados y
  no se puede eliminar (elimine antes sus mediciones, mientras esté activo).
  Su periodo debe seguir incluyéndolas.

### Acciones del objetivo

En la página del objetivo se planifican las acciones (qué se va a hacer,
responsable, fecha límite, estado y resultado): una acción completada necesita
su fecha de finalización (no futura) y su resultado; las vencidas llevan la
etiqueta «Vencida» y aparecen en el PDF anual. Solo se añaden acciones a un
objetivo activo, un objetivo con acciones no se elimina y eliminar una acción
pide el motivo. El objetivo cita además la versión publicada de la política de
calidad que apoya y los riesgos y oportunidades que aborda (un riesgo u
oportunidad citado por un objetivo no se elimina).

### Cumplimiento y tendencia

- Cada medición cumple la meta o no, y lo mismo el objetivo, según su última
  medición: **Cumple**, **No cumple** o, sin mediciones, **Sin medir**.
- **Tendencia** compara la última medición con la anterior: **Sube**, **Baja**
  o **Estable**.
- **Regla de vencimiento.** La siguiente medición de un objetivo activo vence
  un periodo de su frecuencia después de su última medición, o de su fecha de
  inicio si no tiene ninguna, y nunca después de su fecha límite. Una vez
  pasada esa fecha, el objetivo muestra **Medición vencida**.

### Pantallas

- **La lista** se filtra por **Año**, **Estado**, **Responsable** y
  **Proceso**. Muestra de cada objetivo el indicador, la meta, el último
  valor, **Meta cumplida**, el responsable, la fecha límite, la **Próxima
  medición** (con una etiqueta si está vencida) y el estado.
- **La página de un objetivo** muestra su **Resultado** (meta, valor inicial,
  último valor y si cumple la meta, tendencia, próxima medición), su
  **Planificación**, la tabla **Mediciones** y el gráfico **Evolución** de las
  mediciones frente a la meta.

### PDF

**PDF** *año*, en la lista, genera los objetivos del año del filtro **Año**,
o del año en curso:

- los objetivos contados por estado, cuántos objetivos activos cumplen su
  meta y cuántos tienen una medición vencida;
- cada objetivo, por fecha límite y título, con su proceso, indicador, meta,
  valor inicial, responsable, fecha límite, frecuencia, estado, último valor y
  su fecha, si cumple o no, tendencia, próxima medición, recursos y
  evaluación;
- una tabla de sus mediciones: fecha, valor, si cumple o no y comentario.

## Cambios en el SGC

**Cambios** (`/cambios/`, en el menú **Planificación**) registra los cambios en el
sistema de gestión de la calidad que se planifican según el apartado 6.3 de
ISO 9001:2026. Cada cambio guarda de dónde nace, su propósito y sus
consecuencias potenciales, cómo se mantiene la integridad del SGC, los
recursos, las responsabilidades y autoridades, a quién y cómo se comunica, los
procesos y documentos que afecta y las tareas que lo llevan a cabo. Después
registra su aprobación, su implantación y la revisión de su eficacia. Todos los
roles consultan los cambios, sus tareas y sus PDF. Los administradores y los
auditores proponen y editan cambios y tareas, registran la implantación y
revisan la eficacia; solo los administradores aprueban, cancelan y eliminan.

### El cambio

Pulse **+ Nuevo cambio** y rellene:

- **Título** y **Descripción**;
- **Origen**: **Revisión por la dirección**, **No conformidad**,
  **Auditoría**, **Riesgo**, **Oportunidad**, **Cuestión del contexto** u
  **Otro**;
- **Registro que lo origina (del origen elegido)** (opcional): el registro del
  que nace el cambio, con los registros agrupados por origen. Solo se ofrecen
  las acciones de revisión del tipo **Cambio en el SGC** y las cuestiones del
  contexto vigentes. Un registro de otro origen se rechaza (**El registro
  elegido no corresponde al origen «…»; elige uno de ese origen o
  ninguno.**). El origen **Otro** no tiene registro;
- las consideraciones del apartado 6.3: **a) Propósito del cambio**
  (obligatorio), **a) Consecuencias potenciales**, **b) Integridad del SGC**,
  **c) Disponibilidad de recursos** y **d) Asignación de responsabilidades y
  autoridades**. Las cuatro últimas pueden quedar en blanco al proponer el
  cambio, pero aprobarlo las exige;
- **Comunicación (a quién y cómo)**;
- **Responsable** (una persona);
- **Fecha de propuesta**: el formulario empieza con la de hoy; nunca es
  futura;
- **Fecha prevista de implantación** (opcional al proponerlo; aprobarlo la
  exige): nunca anterior a la fecha de propuesta;
- **Procesos afectados** y **Documentos afectados** (solo los documentos que
  el rol puede consultar);
- **Roles afectados** (opcional): los roles del SGC a los que alcanza el
  cambio (apartado 5.3). Siguen las mismas reglas que los procesos y los
  documentos: se pueden cambiar mientras el cambio está propuesto o aprobado,
  y un rol desconocido se rechaza (**Roles desconocidos en «roles»: …**). La
  ficha del rol lista los cambios que lo citan.

Un registro que da origen a un cambio no se puede eliminar; por ejemplo:
**No se puede eliminar un riesgo al que se refieren cambios en el SGC.**

Una vez implantado el cambio, cada documento afectado puede indicar la
revisión que lo implanta (administradores y auditores). Cada cambio de la fecha
prevista queda en un historial inmutable (fecha, persona, fecha anterior y
nueva, motivo); con el cambio aprobado el motivo es obligatorio.

### Tareas del cambio

En la página del cambio, **+ Nueva tarea** registra:

- **Descripción**;
- **Responsable** (una persona);
- **Fecha límite**;
- **Estado**: **Pendiente** (al empezar), **En curso**, **Completada** o
  **Cancelada**;
- **Fecha de finalización (solo si está completada)**: obligatoria en una
  tarea completada, nunca futura y solo en ese estado;
- **Resultado**.

Las tareas se añaden, editan y eliminan mientras el cambio está propuesto o
aprobado; eliminarlas es cosa de los administradores. Una tarea nunca pasa a
otro cambio. Una tarea pendiente o en curso cuya fecha límite ya ha pasado,
en un cambio propuesto o aprobado, muestra **Vencida**.

### Ciclo de vida del cambio

| Estado | Qué se puede cambiar | Siguiente paso |
|---|---|---|
| **Propuesto** | Todo, con **Editar**, y sus tareas | Un administrador lo aprueba (**Aprobar**) o lo cancela |
| **Aprobado** | El responsable, la fecha prevista, la comunicación, los procesos, los documentos, los roles y las tareas | Un administrador o un auditor registra la implantación (**Registrar la implantación**); un administrador puede cancelarlo |
| **Implantado** | Nada | Un administrador o un auditor revisa la eficacia (**Revisar la eficacia**) |
| **Eficacia revisada** | Nada | Estado final |
| **Cancelado** | Nada | Estado final |

Las decisiones se toman en **Decidir sobre el cambio**, en la página del
cambio, que solo ofrece a cada rol las que puede tomar:

- **Aprobar** exige las cuatro consideraciones, la fecha prevista y al menos
  una tarea que no esté cancelada. Si falta algo, el mensaje lo enumera
  (**Para aprobar el cambio falta: …**). El cambio se aprueba hoy, a nombre
  de la persona vinculada al usuario. Desde entonces su plan (el título, la
  descripción, el origen con su registro, el propósito y las cuatro
  consideraciones) ya no cambia. La fecha prevista se puede mover, pero no
  quitar.
- **Registrar la implantación** exige que todas las tareas estén completadas
  o canceladas, y al menos una completada (**Quedan tareas pendientes o en
  curso; complétalas o cancélalas antes de implantar el cambio.**). La
  **Fecha de implantación** nunca es futura ni anterior a la aprobación.
- **Revisar la eficacia** registra el **Resultado** (**Eficaz** o **No
  eficaz**), la **Fecha de la revisión** (nunca anterior a la implantación ni
  futura) y el **Comentario (obligatorio si no ha sido eficaz)**. La revisa una persona distinta de la responsable del cambio (**La persona que
  revisa la eficacia no puede ser la responsable del cambio.**).
- **Cancelar el cambio** exige el **Motivo de la cancelación**; el cambio se
  cancela hoy y sus tareas quedan como estaban.
- **Eliminar** (administradores) solo es posible con un cambio propuesto, y
  elimina también sus tareas.

Un cambio aprobado está **Fuera de plazo** cuando su fecha prevista de
implantación es anterior a hoy. Ninguna de estas decisiones se toma desde el
servidor MCP (véase [Agentes y tokens de API](#agentes-y-tokens-de-api)).

### Pantallas de los cambios

- **La lista** se filtra por **Texto (título o descripción)**, **Estado**,
  **Origen**, **Responsable**, **Proceso**, **Fuera de plazo** y **Con tareas
  vencidas**, y se pagina; una página posterior a la última muestra la
  última. De cada cambio muestra el origen con el registro que lo origina, el
  responsable, el estado, la **Implantación prevista** (con la etiqueta
  **Fuera de plazo**) y las **Tareas abiertas** (pendientes o en curso).
- **La página del cambio** muestra el **Plan del cambio**, las
  **Consideraciones** de a) a d), los **Procesos afectados**, los
  **Documentos afectados** que el rol puede consultar (un usuario con rol
  Operativo solo ve los vigentes), los **Roles afectados**, las **Tareas** y **Aprobación,
  implantación y eficacia**. El registro que origina el cambio se enlaza
  para los roles que pueden consultarlo; los demás ven **Registro
  vinculado**.
- **Las páginas de los registros de origen.** La página de una no
  conformidad, una auditoría, un riesgo, una oportunidad o una cuestión del
  contexto muestra la tarjeta **Cambios en el SGC que origina**, con el
  estado de cada cambio. En la página de una revisión por la dirección, cada
  acción enumera los cambios que origina, y las acciones del tipo **Cambio en
  el SGC** ofrecen **Planificar cambio** a quien puede crear cambios: abre el
  formulario del cambio con el origen y la acción ya elegidos.
- **El panel de control** muestra la tarjeta **Cambios en el SGC** (véase
  [Panel de control](#panel-de-control)).

### PDF de los cambios

- **PDF**, en la lista, genera el registro de cambios a fecha de hoy:
  - cuántos cambios hay en cada estado y cuántos aprobados están fuera de
    plazo, con su lista;
  - los cambios agrupados por estado, primero los abiertos (propuestos,
    aprobados e implantados) y después los de eficacia revisada y los
    cancelados. De cada cambio: el origen con su registro, el responsable,
    las fechas de propuesta, prevista, de aprobación y de implantación, las
    tareas completadas sobre el total y el resultado (el de la eficacia, o la
    fecha y el motivo de la cancelación).
- **Plan PDF**, en la página del cambio, genera su plan:
  - el título, el estado, el origen con su registro, el responsable y las
    fechas de propuesta y prevista;
  - la descripción, las consideraciones de a) a d) y la comunicación;
  - los procesos, los documentos y los roles afectados, con la misma regla de
    visibilidad que la página;
  - las tareas: descripción, responsable, fecha límite (y si está vencida),
    estado, fecha de finalización y resultado;
  - la aprobación, la implantación, la revisión de la eficacia y, si se
    canceló, la cancelación.

Los cambios del periodo son también una entrada de la revisión por la
dirección (véase [Entradas (9.3.2)](#entradas-932)).

## Diseño y desarrollo

**Operación → Diseño y desarrollo** (`/diseno/`) registra los proyectos de diseño
de productos y servicios (8.3). Todos los roles consultan; Administrador y Auditor
crean y mantienen proyectos, etapas, entradas, salidas y controles planificados,
y registran evidencias inmutables de revisión, verificación y validación.
Las salidas aprobadas se conservan por versiones; los cambios autorizados abren
nuevos borradores. Solo un Administrador con persona vinculada distinta del
responsable del proyecto aprueba salidas, autoriza o rechaza cambios y aprueba
el cierre. Estas decisiones no están disponibles por MCP.

1. Pulsa **Nuevo proyecto**. Escribe **Título** (hasta 200 caracteres) y
   **Producto o servicio que se diseña**, ambos obligatorios.
2. Elige una persona **Responsable** activa, obligatoria. Añade, si procede,
   **Cliente**, varios **Procesos vinculados**, **Inicio previsto** y **Fin
   previsto**. Si indicas ambas fechas, el fin no puede ser anterior al inicio.
   Un responsable ya guardado se conserva aunque después se desactive.
   Elige también, si procede, varias **Partes interesadas que participan** (las
   del registro 4.2) y escribe **Participación de las partes interesadas**: un
   único texto, para todo el proyecto, sobre cómo participan (8.3.2). Ambos
   campos son opcionales y se pueden cambiar o vaciar mientras el proyecto está
   en **borrador**, **planificado** o **en curso**; en un proyecto completado o
   cancelado son de solo lectura, como los demás campos. La ficha del proyecto
   enlaza cada parte citada.
3. Marca **Crear etapas iniciales** solo si quieres la secuencia editable
   Planificación, Entradas, Diseño, Revisión, Verificación, Validación y Cierre.
   Todas empiezan pendientes y con el responsable del proyecto. Sin marcarla,
   el proyecto empieza sin etapas.
4. Guarda. En la ficha, **Añadir etapa** registra **Nombre**, **Responsable**
   activo y **Fecha prevista** opcional. **Editar / ordenar** permite cambiar
   esos datos y la **Posición** (desde 1); una etapa nueva sin posición va al
   final. No puedes mover una etapa a otro proyecto.
5. Para finalizar una etapa, marca **Finalizada** e indica **Fecha de
   finalización**, obligatoria solo al finalizar y nunca futura. Una etapa
   finalizada no se edita, reordena ni elimina; tampoco puedes desplazarla
   insertando, moviendo o eliminando otra etapa anterior.

### Ciclo de vida del proyecto

| Estado | Acción en la ficha | Resultado |
|---|---|---|
| **borrador** | **Planificar**, con al menos una etapa | **planificado** |
| **planificado** | **Iniciar** | **en curso** |
| **borrador**, **planificado** o **en curso** | **Cancelar proyecto**, con **Motivo de cancelación** no vacío | **cancelado**, conserva el motivo |

Administrador y Auditor ejecutan estas acciones exclusivamente desde la web.
El estado no se elige en el formulario. El cierre **en curso → completado** exige
la aprobación independiente descrita más abajo. Un proyecto cancelado o completado
y sus etapas, entradas, salidas, controles y cambios son de solo lectura, sin reapertura. Solo
Administrador elimina un proyecto **borrador sin etapas, entradas, salidas ni controles**
(sus citas de partes interesadas se eliminan con él);
Administrador y Auditor pueden eliminar etapas
pendientes cuando no estén citadas por controles y no se desplace una etapa finalizada.

La lista filtra por **Estado**, **Responsable** y **Cliente**. La lista y la
ficha muestran si 8.3 aplica según el alcance aprobado y su justificación cuando
no aplica. **Este módulo no modifica el alcance ni sus exclusiones**; crear un
proyecto no decide la aplicabilidad de la organización.

### Entradas y salidas del diseño (DD2)

En la ficha del proyecto aparecen **Entradas del diseño** (8.3.3) y **Salidas del
diseño** (8.3.5). Pulsa **Añadir entrada** o **Añadir salida**, elige **Tipo** y
escribe **Texto**, ambos obligatorios. Las salidas también necesitan **Criterios
de aceptación** no vacíos. Cada sección permite filtrar por tipo.

- Tipos de entrada: **funcional o de desempeño**, **legal o reglamentario**,
  **conocimiento previo**, **consecuencias de fallo**, **otro**.
- Tipos de salida: **especificación**, **plano o dibujo**, **procedimiento o
  instrucción**, **prototipo o muestra**, **software**, **información para el
  uso previsto** (la que el producto o servicio necesita para usarse como se
  pretende, 8.3.5), **otro**. La **información para el uso previsto** pasa por
  las versiones, los criterios de aceptación y la aprobación independiente
  igual que los demás tipos.
- Puedes elegir una **Revisión de documento controlado** opcional: debe estar
  aprobada o vigente y debes poder consultarla. No se admiten borradores,
  revisiones en revisión, desconocidas o que no puedas leer.
- El vínculo cita esa revisión exacta, no el documento ni su versión más
  reciente. El enlace abre el texto de esa revisión. Si después queda obsoleta,
  el vínculo se conserva y puedes guardar otros cambios sin perderlo. Elige
  **Sin revisión** para quitarlo. Las revisiones citadas están protegidas contra
  el borrado por RESTRICT; el control documental solo descarta borradores,
  que aquí no se pueden citar.
- Todos los roles leen los elementos, pero solo ven enlaces y datos de las
  revisiones que pueden consultar. En caso contrario aparece **Revisión
  vinculada**, sin código, título ni enlace. MCP devuelve únicamente el
  identificador de la revisión, igual que otros vínculos entre registros.
- Administrador y Auditor pueden editar entradas y salidas **borrador** mientras
  el proyecto no esté cancelado ni completado. No pueden moverlas a otro
  proyecto. Las entradas y las primeras versiones borrador se pueden eliminar
  desde la web; las versiones abiertas por un cambio se conservan incluso en
  borrador. MCP permite crear y editar borradores, nunca eliminar ni aprobar.
  Las entradas no tienen versiones.

Los responsables, clientes, procesos y partes interesadas citados quedan
protegidos contra el borrado por claves foráneas RESTRICT; para quitar un
vínculo opcional, edita antes el proyecto. Una parte interesada citada por un
proyecto de diseño no se puede eliminar: **No se puede eliminar una parte
interesada que citan proyectos de diseño: quita la cita de los proyectos que
aún se pueden editar; los proyectos completados o cancelados la conservan como
evidencia.** Los cambios de procesos y de partes interesadas se auditan con el
proyecto. Cada
escritura conserva atribución y auditoría; guardar sin cambios no escribe nada
y un rechazo no cambia datos ni auditoría. MCP permite leer, crear y editar los
campos ordinarios, nunca transiciones ni eliminaciones.

### Controles del diseño (DD3)

En la ficha, **Controles del diseño** separa lo planificado de las evidencias.
Todos los roles consultan; Administrador y Auditor planifican, editan planes
pendientes, los retiran con justificación y registran controles realizados.

1. Pulsa **Planificar control**. Elige **Tipo**: **revisión**, **verificación**
   o **validación**. Escribe **Descripción o propósito** y elige una persona
   **Responsable** activa; ambos son obligatorios. Puedes añadir **Etapa** del
   mismo proyecto y **Fecha prevista**. Los planes se mantienen en proyectos
   **borrador**, **planificado** o **en curso**, mientras estén pendientes.
2. En un proyecto **planificado** o **en curso**, pulsa **Registrar control**.
   Elige el tipo y el responsable activo, indica **Fecha del control** (obligatoria,
   nunca futura), **Resultado** y **Evidencia o referencia** no vacía. Es texto,
   no una carga de ficheros. Si el resultado es **conforme con observaciones**
   o **no conforme**, escribe también las **Acciones**; con **conforme** son
   opcionales. Puedes enlazar una etapa y un control planificado del mismo
   proyecto; el plan debe ser del mismo tipo que el registro.
3. Puedes registrar varios controles del mismo tipo, fecha o plan, también
   controles anteriores registrados después. El historial muestra primero las
   fechas más recientes; en empates, el último registrado. **Los registros no
   se editan ni se eliminan**, ni por web ni por MCP. Para rectificar, añade
   otro registro y explica la corrección en su evidencia.

**Resolución del plan:** figura **Resuelto** si tiene al menos un registro
vinculado **conforme** o **conforme con observaciones**, o si está retirado con
justificación. **no conforme** no lo resuelve; un registro posterior no conforme
no deshace una resolución anterior. Un registro sin vínculo al plan no lo
resuelve. La resolución se calcula, no se marca a mano; no aprueba ni completa
el proyecto; el cierre requiere una aprobación independiente.

Para omitir un plan pendiente, escribe **Justificación de la retirada** y pulsa
**Retirar control planificado**. No se acepta una justificación vacía. El plan
queda **Retirado**, conserva su motivo y cuenta como resuelto. Los planes no
se eliminan: así queda justificada cualquier omisión. Un plan resuelto ya no
cambia ni se reactiva. Un plan todavía pendiente con registros no conformes
puede editarse o retirarse, pero no cambiar de tipo si algún registro lo cita.
Guardar un formulario de edición sin cambios no crea auditoría.

Las personas responsables y las etapas citadas por planes o registros no se
pueden eliminar, ni siquiera tras retirar el plan; desactiva las personas.
Tampoco se elimina un proyecto con controles. Los proyectos cancelados o
completados no admiten escrituras de controles. Las negativas se explican y
no cambian datos ni auditoría.

### Aprobar salidas, autorizar cambios y completar (8.3.5–8.3.6)

1. En **Salidas del diseño**, revisa contenido y criterios de aceptación. Como
   Administrador independiente, pulsa **Aprobar**. Quedan registrados la persona
   y la fecha: esa versión ya no se edita ni elimina, ni siquiera por MCP.
2. Para modificarla, pulsa **Proponer cambio** en **Cambios del diseño**. Indica
   **Motivo**, **Impacto** y **Acciones** no vacíos. Selecciona al menos una
   **Salida afectada**: debe ser una versión actual aprobada del mismo proyecto.
   Puedes dejar pendiente la **Revisión** al proponer, pero es obligatoria para
   autorizar. Administrador y Auditor pueden editar propuestas desde la web.
3. Un Administrador distinto del responsable pulsa **Autorizar**, o escribe un
   **Motivo del rechazo** y pulsa **Rechazar**. La autorización conserva persona
   y fecha. Una decisión no se modifica ni elimina; también se conservan los
   rechazos. Si cambian las salidas mientras se revisa una propuesta, actualiza
   sus vínculos antes de autorizarla.
4. Administrador o Auditor pulsa **Aplicar cambio: abrir nuevas versiones**.
   Es una sola operación para todas las salidas afectadas: copia su texto,
   criterios y cita documental exacta en nuevos borradores numerados. El cambio
   permanece inmutable y solo se aplica una vez. Si otra autorización ya abrió
   una versión posterior de alguna salida, esta aplicación se rechaza entera;
   propone un nuevo cambio sobre las versiones actuales, sin borrar el anterior.
   Edita y aprueba los nuevos borradores. **Historial de versiones** conserva las
   versiones anteriores legibles; la numeración pertenece a cada salida original.
5. Cuando el proyecto esté **en curso**, consulta **Completar proyecto**. La ficha
   muestra cada condición pendiente. Para completar necesitas **al menos una
   salida**, todas sus versiones actuales aprobadas, todos los controles
   planificados resueltos, ningún cambio **propuesto** y ningún cambio
   **autorizado sin aplicar**: aplica cada cambio autorizado y aprueba sus nuevas
   versiones antes de cerrar. El Administrador independiente pulsa **Completar proyecto**:
   se guardan persona y fecha en **Aprobación final** y todo el proyecto queda de
   solo lectura, incluso los envíos sin cambios. Las evidencias nunca se borran.

La separación compara la persona vinculada al usuario, no el nombre ni el id
numérico del usuario con el del responsable. Si no tienes persona vinculada, se
rechaza con **Tu usuario debe tener una persona vinculada para aprobar.** Vincula
el usuario desde **Personas** antes de aprobar. Los formularios no aceptan
ficheros ni campos ajenos; una negativa no modifica datos ni auditoría.

Por MCP puedes consultar todo el historial y proponer cambios, pero no editar
propuestas, aprobar salidas, autorizar, rechazar, aplicar ni completar.

## Proveedores externos

**Proveedores** (`/proveedores/`), en el menú **Operación**, es el registro de
los proveedores externos de procesos, productos y servicios (apartado 8.4 de
ISO 9001:2026): quiénes son, qué suministran, a qué procesos afectan, con qué
criterios se seleccionaron, si pueden suministrar y cómo los evalúa la
organización. Todos los roles consultan los proveedores, sus evaluaciones y el
PDF. Los administradores y los auditores crean y editan proveedores, y
registran y editan evaluaciones; solo los administradores deciden el estado y
eliminan.

### El proveedor

Pulse **+ Nuevo proveedor** y rellene:

- **Nombre** (obligatorio y único: **Ya existe un proveedor con ese
  nombre.**);
- **NIF** (opcional y único cuando se indica): se guarda en mayúsculas, sin
  espacios ni guiones, y debe tener de 8 a 10 letras o cifras;
- **Persona de contacto**, **Correo electrónico** y **Teléfono**;
- **Tipo de suministro** (obligatorio): **Producto**, **Servicio** o
  **Proceso externalizado**, y **Qué suministra**;
- **Procesos afectados**: los procesos del SGC a los que afecta (para elegir
  varios, mantenga pulsada la tecla Ctrl, o ⌘ en Mac); al editar, los elegidos
  sustituyen a los anteriores;
- **Criterios de selección** (8.4.1);
- **Próxima evaluación** (véase
  [La próxima evaluación](#la-próxima-evaluación));
- **Notas**.

Un proveedor nuevo empieza **Pendiente**; el formulario nunca cambia el
estado.

### Estados y decisiones

| Estado | Significado |
|---|---|
| **Pendiente** | Registrado, todavía sin decisión |
| **Aprobado** | Puede suministrar |
| **Condicionado** | Puede suministrar con las condiciones que indica el motivo |
| **Bloqueado** | No debe suministrar |

- Solo los administradores deciden, en **Decidir sobre el proveedor**, en la
  página del proveedor: **Aprobar**, con un **Motivo (opcional)**, y
  **Condicionar** o **Bloquear**, con un **Motivo** obligatorio (**Indica el
  motivo de la decisión.**).
- La página no ofrece la decisión del estado actual, y el sistema la rechaza
  sin cambiar nada (por ejemplo, **El proveedor ya está aprobado.**).
- Cada decisión registra la fecha de hoy, la persona del administrador y el
  motivo, que la tarjeta **Estado** muestra como **Decidido el**, **Decidido
  por** y **Motivo**. El registro de auditoría guarda las decisiones
  anteriores.
- No se vuelve a **Pendiente**: una decisión se corrige con otra.
- Una evaluación nunca cambia el estado por sí sola: el administrador decide a
  la vista de los resultados. Los agentes de IA nunca deciden el estado.

### Verificaciones del suministro y historial

**Verificaciones del suministro (8.4.2 d).** En la ficha del proveedor,
**+ Nueva verificación** registra qué producto o servicio suministrado se ha
verificado: fecha (no futura), qué se verificó, método (inspección,
certificado del proveedor, ensayo, revisión documental u otro), resultado
(conforme o no conforme), quién verificó y, si dio lugar a una no
conformidad, esta. Administradores y auditores crean y editan; solo los
administradores eliminan, con un motivo. Un proveedor con verificaciones no se
puede eliminar.

**Historial de decisiones.** Cada vez que un administrador aprueba, condiciona
o bloquea, la ficha añade una línea con la fecha, quién decidió, el estado
anterior, el nuevo y el motivo. Las decisiones anteriores a este historial
solo constan en el registro de auditoría.

### Evaluaciones

En **Evaluaciones**, en la página del proveedor, **+ Nueva evaluación**
registra una evaluación:

- **Fecha de la evaluación**: hoy por defecto y nunca futura (**La fecha de la
  evaluación no puede ser futura.**);
- **Evaluador**: una persona activa;
- **Calidad**, **Plazo de entrega**, **Servicio** y **Documentación**, cada
  una de 1 a 5;
- **Comentario**;
- **Próxima evaluación**: posterior a la fecha de la evaluación (**La próxima
  evaluación debe ser posterior a la fecha de la evaluación.**).

La puntuación de una evaluación es la media de sus cuatro notas, con dos
decimales, y su resultado sale de ella:

| Puntuación | Resultado |
|---|---|
| 3,50 o más | **Apto** |
| De 2,50 a 3,49 | **Condicionado** |
| Menos de 2,50 | **No apto** |

- La puntuación y el resultado se calculan; nadie los escribe.
- La última evaluación de un proveedor es la de fecha más reciente; entre dos
  de la misma fecha, la registrada después.
- La **Puntuación media** del proveedor es la media de todas sus
  evaluaciones.
- Cualquier proveedor admite evaluaciones, también uno bloqueado, y una
  evaluación nunca pasa a otro proveedor.
- Los administradores y los auditores editan las evaluaciones; solo los
  administradores las eliminan.

### La próxima evaluación

La **Próxima evaluación** del proveedor sigue a sus evaluaciones:

- al registrar la última evaluación del proveedor con una **Próxima
  evaluación**, esa fecha pasa al proveedor; una evaluación anterior registrada
  más tarde no la cambia;
- después, el proveedor sigue a la última evaluación que tiene próxima
  evaluación: si una edición o una eliminación cambia esa fecha (porque se
  borra o se cambia, la evaluación cambia de fecha o se elimina), el proveedor
  toma la nueva; si no queda ninguna, conserva la suya;
- una fecha escrita en el formulario del proveedor se mantiene mientras
  ninguna evaluación cambie esa fecha.

La evaluación está **vencida** cuando un proveedor que no está bloqueado tiene
la próxima evaluación antes de hoy.

### No conformidades del proveedor

- Una no conformidad con el origen **Proveedor** puede indicar el proveedor
  que la causó en **Proveedor (solo con el origen «Proveedor»)**. Con otro
  origen, el sistema rechaza el proveedor
  (**Solo una no conformidad de origen «Proveedor» puede indicar el
  proveedor.**).
- La página del proveedor enumera sus no conformidades, cada una con su
  enlace, y la de la no conformidad enlaza al proveedor.
- La lista de no conformidades se filtra por **Proveedor**.

### Información comunicada al proveedor (8.4.3)

La aplicación no tiene un registro aparte para lo que se comunica a los
proveedores externos: se registra como un **plan de comunicación** (apartado
[Plan de comunicación](#plan-de-comunicación)) que tiene al proveedor como
destinatario. La aplicación no envía nada.

1. En **Apoyo → Plan de comunicación**, pulsa **Nueva
   comunicación planificada**. En **Asunto** y **Contenido o propósito**
   escribe los requisitos que se le comunican (por ejemplo, los criterios de
   aprobación del producto o servicio, los controles, las competencias que
   se exigen o la verificación que la organización hará en sus instalaciones).
2. Elige el ámbito **Externa** y selecciona el proveedor en **Proveedores**
   (un proveedor bloqueado no se ofrece para planes nuevos).
3. Tras comunicarlos, pulsa **Registrar comunicación** en el plan y guarda la
   fecha y la evidencia (por ejemplo, la referencia del correo o del acta).

La página del proveedor lista en **Comunicaciones al proveedor** los planes que
lo tienen como destinatario, cada uno con su enlace y su última comunicación
registrada (fecha y evidencia), o **Sin comunicaciones registradas** si aún no
hay ninguna. Si ningún plan se dirige al proveedor, la sección indica que
ningún plan de comunicación se dirige a este proveedor. Los planes retirados
siguen apareciendo con la etiqueta **Retirada**, porque son evidencia de lo
comunicado. La sección solo la ven los usuarios que pueden consultar el plan de
comunicación.

### Pantallas

- **La lista**, por nombre, muestra lo que suministra cada proveedor, su
  estado, el último resultado con su puntuación (y la media cuando hay más de
  una evaluación), la próxima evaluación con la etiqueta **Evaluación
  vencida** y sus no conformidades abiertas sobre el total. **Filtros**:
  **Nombre**, **Estado**, **Tipo de suministro**, **Proceso**, **Con
  procesos**, **Último resultado** y **Evaluación vencida**.
- **La página de un proveedor** muestra su **Identificación**, su **Estado**,
  su **Desempeño** (9.1.3 f: evaluaciones, último resultado, puntuación media
  y no conformidades abiertas sobre el total), lo que suministra, sus
  criterios de selección y sus notas, sus **Procesos afectados**, sus **No
  conformidades**, sus **Comunicaciones al proveedor** (8.4.3) y sus
  **Evaluaciones**.
- **Eliminación** (administradores): un proveedor con evaluaciones o no
  conformidades no se elimina. Su página no muestra **Eliminar** y el sistema
  lo rechaza (**No se puede eliminar un proveedor que tiene evaluaciones;
  bloquéalo en su lugar.**). Tampoco se elimina un proceso vinculado a
  proveedores.
- La tarjeta **Proveedores** del [panel de control](#panel-de-control) cuenta
  los proveedores que requieren atención.

### Lista de proveedores aprobados en PDF

**PDF**, en la lista, genera para todos los roles la lista de proveedores
aprobados que suele pedir una auditoría (`proveedores_AAAA-MM-DD.pdf`):

- la cabecera cuenta los proveedores registrados y por estado, las
  evaluaciones vencidas y la **Puntuación media de los aprobados**, que es la
  media de todas las evaluaciones de los proveedores aprobados;
- **Proveedores aprobados y condicionados**, por nombre: lo que suministra
  cada uno, sus procesos, su estado con la fecha y el motivo, la fecha, la
  puntuación y el resultado de su última evaluación, su puntuación media con
  el número de evaluaciones, su próxima evaluación (y si está vencida) y sus
  no conformidades abiertas;
- **Proveedores pendientes y bloqueados**, por nombre y con los mismos datos.

## Revisión por la dirección

**Revisión por la dirección** (`/revisiones-direccion/`, apartado 9.3 de ISO
9001:2026) registra cada revisión del SGC por la alta dirección: qué se
presentó, qué se concluyó y qué se decidió. Los administradores y los
auditores consultan y redactan las revisiones y sus acciones; solo los
administradores las celebran, las cierran y las eliminan. Los usuarios con
rol Operativo no tienen acceso.

### La revisión

Pulse **+ Nueva revisión** y rellene:

- **Fecha de la reunión**;
- **Periodo revisado: desde** y **hasta**: el periodo termina en la fecha de
  la reunión o antes (**El periodo revisado debe terminar en la fecha de la
  reunión o antes.**);
- **Asistentes** (personas);
- un comentario para cada entrada del apartado 9.3.2, de a) a f) (el
  comentario de c) cubre también a los proveedores externos).

### Estados

| Estado | Qué se puede cambiar | Quién lo cambia |
|---|---|---|
| **Borrador** | La reunión, el periodo, los asistentes y los comentarios: **Editar** | Un administrador pulsa **Celebrar revisión** |
| **Celebrada** | Solo los comentarios y las conclusiones: **Comentarios y conclusiones** | Un administrador pulsa **Cerrar revisión** |
| **Cerrada** | Nada; solo el seguimiento de sus acciones | Estado final: no hay vuelta atrás |

- **Celebrarla** requiere una fecha de reunión que no sea futura y al menos un
  asistente (**Indica al menos un asistente antes de celebrar la
  revisión.**). Registra la persona del administrador como **Celebrada por**
  y congela las entradas.
- **Conclusiones.** Una vez celebrada la revisión, **Comentarios y
  conclusiones** recoge los comentarios y las **Conclusiones sobre la
  conveniencia, adecuación y eficacia del SGC**.
- **Cerrarla** requiere las conclusiones (**Escribe las conclusiones antes de
  cerrar la revisión.**) y registra la fecha de cierre.
- **Eliminarla** (administradores) solo es posible en un borrador sin
  acciones.

### Entradas (9.3.2)

La página de la revisión enumera cada entrada con cifras obtenidas de los
registros del periodo, junto a su comentario:

- **a)** las acciones de revisiones anteriores: abiertas al final del
  periodo, por estado, completadas después del periodo, vencidas y
  completadas en el periodo;
- **b)** las cuestiones externas e internas: las nuevas, las modificadas y
  las superadas en el periodo, con su lista, y cuántas hay vigentes, cuántas
  son pertinentes y cuántas se relacionan con el cambio climático (todas y
  solo las pertinentes); las partes interesadas; la versión vigente del
  alcance del SGC y su fecha de aprobación; y los riesgos y oportunidades:
  registrados, nuevos y modificados en el periodo, los riesgos por nivel con
  los altos o críticos abiertos y las oportunidades por prioridad;
- **c)** la satisfacción del cliente (encuestas y puntuación media), junto al
  **Análisis de satisfacción del cliente** (9.3.2 c 1): encuestas, reclamaciones,
  plazo de respuesta, desglose por cliente y metas frente a sus valores reales
  para el periodo revisado, según las [definiciones del análisis](#análisis-de-satisfacción-912); los
  objetivos de la calidad (que cumplen la meta, que no la cumplen, sin
  medición, con una medición vencida, por estado), el desempeño de los
  procesos (registros de indicadores de auditoría), las no conformidades
  (detectadas, por gravedad y origen; cerradas; y eficacia de las acciones
  correctivas), las auditorías (en el periodo, completadas, hallazgos por
  tipo) y los proveedores externos (9.1.3 f): los proveedores por su estado
  actual (el sistema no guarda el historial de los estados), los que tienen la
  evaluación vencida en la fecha de corte, las evaluaciones del periodo con su
  puntuación media y sus resultados, los proveedores con una evaluación **No
  apto** en el periodo, y las no conformidades de origen **Proveedor**
  detectadas en el periodo, con los diez proveedores más citados; la
  **Conformidad de productos y servicios** (9.1.3 a), definida abajo; y los
  cambios en el SGC (6.3): los propuestos, aprobados, implantados, con la
  eficacia revisada (eficaces y no eficaces) y cancelados en el periodo, cada
  uno contado por la fecha de esa etapa; los implantados o revisados en el
  periodo, con su estado, sus fechas y su resultado, del más reciente al más
  antiguo; y los aprobados que en la fecha de corte estaban fuera de plazo
  sin implantar ni cancelar, con su responsable, del más atrasado al menos.
  Cada lista muestra como mucho diez y avisa cuando hay más (**Se muestran los
  10 más recientes de …**);
- **d)** la capacitación: sesiones, horas y temas;
- **e)** la **Eficacia de las acciones de riesgos y oportunidades** (9.1.3 e):
  acciones completadas en el periodo, eficaces, no eficaces y sin evaluar,
  con una fila para riesgos y otra para oportunidades y la lista de acciones
  no eficaces, junto al comentario; se define abajo;
- **f)** las mejoras implantadas en el periodo.

Los sucesos fechados cuentan todo el periodo, incluidos sus extremos. Las
situaciones al cierre (por ejemplo, objetivos o evaluaciones vencidas) se
valoran hasta su final, o hasta hoy si es anterior (la **Fecha de corte**);
los recuentos de cuestiones vigentes y la versión del alcance son los del
momento en que se calculan. Las revisiones
celebradas antes de que existiera el registro de proveedores no muestran la
parte de los proveedores, ni las celebradas antes del registro de cuestiones
del contexto muestran las cuestiones ni el alcance, ni las celebradas antes
del registro de cambios muestran los cambios. En un borrador se calculan
en el momento y
se marcan como **Datos provisionales**. Celebrar la revisión las congela, de
modo que la revisión y su acta siguen mostrando lo que se presentó aunque los
registros cambien después.

El **Análisis de satisfacción del cliente** conserva la media anterior como
entrada independiente. La revisión y su acta muestran hasta diez clientes por
nombre y diez metas en el orden del registro, con aviso si hay más; los nombres
se limitan a 120 caracteres y los totales no se recortan. Las medias sin
observaciones y las metas sin valor real indican **sin datos**, nunca
**cumplida**. Al celebrar la revisión se congelan las cifras, los estados,
los nombres y las comparaciones con las metas, también para la vista previa MCP;
cerrar no recalcula nada. Las revisiones antiguas sin esta entrada no la añaden.
El informe mensual muestra el mismo análisis para su mes, sin recortar listas.

#### Conformidad de productos y servicios (9.1.3 a)

Esta entrada de c) y el apartado del informe mensual muestran los mismos
indicadores, sin crear ni modificar registros:

- **Liberadas sin concesión**, **Liberadas con concesión** y **Rechazadas**:
  decisiones cuya **fecha de decisión** está entre el inicio y el fin del
  periodo, ambos incluidos. Los borradores no cuentan. Un rechazo y una
  liberación posterior son dos decisiones distintas, aunque sean de una orden.
- **Verificaciones de liberaciones decididas**: todas las verificaciones de
  esas decisiones, aunque la fecha de la verificación esté fuera del periodo.
  **Verificaciones conformes (%)** y **Verificaciones no conformes (%)** dividen
  cada resultado por ese total, redondeado a dos decimales; sin verificaciones
  se muestra **—**, no un 0 %.
- **No conformidades de producción**: identificadores distintos de NC citados
  por registros de control o preservación, o incidencias de propiedad, cuya
  fecha cae en el periodo; también por actividades de posventa **realizadas**
  cuya fecha de resultado cae en él. No cuentan posventas pendientes ni
  anuladas. Se usa la fecha de la evidencia, no la detección de la NC; el
  origen y el estado actual de la NC no la excluyen. No se exige liberación.
  Citar una NC varias veces solo la cuenta una vez en el total.

Las tablas **Por proceso de la orden** y **Por cliente de la orden** repiten
las mismas métricas. Usan el proceso y cliente actuales de las órdenes
vinculadas, no el dueño de una propiedad ni el cliente de una actividad de
posventa. Las citas sin orden cuentan en **Sin orden** (proceso) y **Sin
cliente**; las órdenes sin cliente también cuentan en **Sin cliente**.
Una NC vinculada a varias órdenes cuenta una vez por grupo afectado, por lo
que sumar grupos puede superar el total de NC distintas. Se muestran solo
los grupos con decisiones o citas en el periodo.

Como las evaluaciones de proveedores, estos sucesos se cuentan en todo el
periodo solicitado: la fecha de corte valora situaciones, no recorta las
fechas de las decisiones ni de las citas. La revisión y su acta muestran
hasta diez grupos por tabla, ordenados por nombre, y avisan si hay más; el
informe mensual muestra todos. Los totales nunca se recortan. Al celebrar la
revisión, las cifras y los nombres se congelan junto a proveedores; las
revisiones antiguas sin esta entrada no la muestran. Consúltala con los
mismos permisos de la revisión (administrador o auditor).

#### Eficacia de las acciones de riesgos y oportunidades (9.1.3 e)

La entrada e) resume solo acciones en estado **Completada** cuya **Fecha de
finalización** (`fecha_completada`) cae entre el inicio y el fin del periodo,
ambos incluidos. No cuentan pendientes, en curso ni canceladas, ni se usa la
fecha límite, de identificación o de evaluación para incluirlas. Como las
liberaciones, se usa todo el periodo solicitado, sin recortarlo por la fecha
de corte.

**Eficaces** y **No eficaces** cuentan el resultado registrado al consultar;
**Sin evaluar** son las completadas sin evaluación de eficacia. Una evaluación
posterior al periodo cuenta por su resultado actual: no se reconstruye su
estado histórico al cierre. El total y las filas de **Riesgos** y
**Oportunidades** no se recortan. **Acciones no eficaces** muestra descripción,
tipo, título del riesgo u oportunidad y fecha de finalización: hasta diez,
por finalización más reciente y, en caso de empate, identificador de acción
ascendente. Si hay más, avisa: **Se muestran los 10 más recientes de …**.
Descripciones y títulos se limitan a 120 caracteres.

Solo consulta registros: no cambia acciones ni evaluaciones. Tiene los mismos
permisos de la revisión (administrador o auditor). Al celebrarla se congelan
recuentos, resultados y textos para la pantalla, el acta y la vista previa MCP;
las revisiones antiguas sin esta entrada no añaden bloques nuevos. El informe
mensual no incluye este resumen.

### Acciones (9.3.3)

En **Resultados: acciones**, **+ Nueva acción** registra una decisión:

- **Tipo**: **Oportunidad de mejora**, **Cambio en el SGC** o **Necesidad de
  recursos**;
- **Descripción**, **Responsable** y **Fecha límite**;
- **Estado**: **Pendiente**, **En curso**, **Completada** o **Cancelada**;
- **Fecha de finalización** (solo cuando está completada) y **Resultado**.

**Reglas:**

- Las acciones se añaden, editan y eliminan mientras la revisión es un
  borrador o está celebrada. Una vez cerrada, **Seguimiento** solo cambia el
  estado, la fecha de finalización y el resultado.
- Una acción completada necesita su fecha de finalización: nunca futura ni
  anterior a la fecha de la revisión. La fecha de la revisión no puede pasar
  de la de una acción completada.
- Una acción está vencida cuando sigue **Pendiente** o **En curso** después de
  su fecha límite.

### Pantallas

- **La lista** se filtra por **Año** y **Estado**, y cuenta los asistentes de
  cada revisión y sus acciones abiertas, vencidas y totales.
- **La página de la revisión** muestra la **Reunión**, las conclusiones, las
  entradas con sus comentarios y las acciones con una etiqueta si están
  vencidas.
- **Registro de acciones** (`/revisiones-direccion/acciones`) enumera las
  acciones de todas las revisiones y se filtra por **Estado**,
  **Responsable**, **Tipo** y **Vencidas**.
- La tarjeta **Acciones de la revisión por la dirección** del panel de
  control enumera las acciones vencidas.

### Acta en PDF

**Acta PDF**, en la página de la revisión, genera el acta:

- la reunión: fecha, periodo, estado, asistentes, quién la celebró, la fecha
  de cierre y la fecha de corte de los datos;
- cada entrada con sus cifras y su comentario, marcada **BORRADOR — datos
  provisionales** mientras la revisión es un borrador;
- las conclusiones;
- las acciones: tipo, descripción con los cambios en el SGC que origina y su
  estado, responsable, fecha límite (y si está vencida), estado, fecha de
  finalización y resultado;
- la fecha en que se generó el acta.

## Clientes, reclamaciones y satisfacción

### Clientes (8.2)

**Clientes** (`/clientes/`), en **Operación**, abre el registro por nombre,
con búsqueda y páginas. Un administrador o un auditor registra **Nombre**,
**NIF**, **Persona de contacto**, **Correo electrónico**, **Teléfono** y **Notas**.
El nombre es obligatorio y único. El NIF es opcional y único cuando se indica:
se guarda en mayúsculas, sin espacios ni guiones, con entre 8 y 10 letras o
cifras. El correo se valida y se guarda en minúsculas.

Todos los roles consultan la ficha. Solo un administrador elimina clientes;
si hay encuestas o reclamaciones asociadas, el sistema lo impide con un aviso.
La ficha enlaza las encuestas y reclamaciones del cliente. Este registro no
sustituye una revisión de requisitos, pedidos o contratos (8.2.2–8.2.4).

### Comunicación con los clientes en una contingencia (8.2.1 e)

La aplicación no tiene un registro aparte para lo que se comunica a los clientes
cuando ocurre una contingencia: se registra como un **plan de comunicación**
(apartado [Plan de comunicación](#plan-de-comunicación)) marcado como **Plan de
contingencia** y con los clientes afectados como destinatarios. La aplicación no
envía nada.

1. En **Apoyo → Plan de comunicación**, pulsa **Nueva
   comunicación planificada**. En **Asunto** y **Contenido o propósito** escribe
   qué se comunica a los clientes y con qué propósito (por ejemplo, la
   interrupción del servicio, el plazo previsto o las medidas que se toman).
2. Elige el ámbito **Externa**, selecciona los clientes en **Clientes
   destinatarios** (o describe a los destinatarios) y marca **Plan de
   contingencia**.
3. Tras comunicarlo, pulsa **Registrar comunicación** en el plan y guarda la
   fecha y la evidencia (por ejemplo, la referencia del correo o del acta).

La marca se puede quitar y volver a poner al editar el plan. La lista de planes
se filtra por **Plan de contingencia** y la ficha del plan muestra la marca.
Los planes existentes empiezan sin marcar. En MCP, el módulo `communication`
admite el campo y el filtro `contingency`.

### Reclamaciones (9.1.2)

**Reclamaciones** (`/reclamaciones/`) se filtra por cliente, estado y canal.
Todos los roles pueden registrar y editar una reclamación mientras no esté
cerrada o cancelada: **Cliente**, **Fecha de recepción** (hoy por defecto,
nunca futura), **Descripción**, **Canal** opcional y **No conformidad relacionada**
opcional. Los canales son Teléfono, Correo electrónico, Presencial, Web,
Escrito y Otro. El vínculo con una no conformidad no la crea ni cambia su origen.

En la página de la reclamación, las operaciones son:

| Estado actual | Operación | Resultado |
|---|---|---|
| Recibida | **Registrar respuesta**, con una respuesta no vacía | Respondida; guarda la respuesta y la fecha de hoy, no anterior a la recepción |
| Respondida | **Cerrar** | Cerrada; guarda la fecha de hoy, no anterior a la respuesta |
| Recibida | **Cancelar reclamación**, con motivo | Cancelada; una reclamación respondida se cierra, nunca se cancela |
| Cerrada | **Reabrir**, solo un administrador | Respondida; borra la fecha de cierre y conserva la respuesta |
| Cancelada | **Reabrir**, solo un administrador | Recibida; borra el motivo de cancelación |

Responder, cerrar y cancelar están disponibles para todos los roles; reabrir,
solo para administradores. Los estados y sus fechas no se editan en el
formulario. El registro de auditoría conserva los valores anteriores. Estas
operaciones solo se realizan en la web, nunca mediante MCP.

### Encuestas de satisfacción (9.1.2)

**Satisfacción** (`/satisfaccion_cliente/`) elige un **Cliente** del registro,
no un nombre en texto libre. Son obligatorios el **Tipo de encuesta** (Postventa,
Periódica, Puntual u Otra), el **Canal**, la **Fecha de Encuesta** y la
**Puntuación (1-10)**. **Comentarios** es opcional. Las listas se filtran por
cliente, tipo, canal y puntuación mínima; el PDF muestra también estos datos.
Las metas específicas se registran en **Metas de satisfacción**, sin sustituir
los objetivos de la calidad.

Al actualizar la base de datos, cada nombre antiguo distinto y no vacío crea
un cliente y sus encuestas quedan vinculadas a él, con tipo Otra y canal Otro.
No se atribuye una autoría a esos clientes históricos. Los nombres vacíos deben
corregirse antes de migrar; no se inventa un cliente ni se descarta una encuesta.
La migración inversa recupera los nombres, pero elimina los datos de los nuevos
registros; se rechaza si un nombre usado supera los 100 caracteres del campo
antiguo, para evitar truncarlo. Haga una copia de seguridad antes de migrar.

### Metas de satisfacción (9.1.2)

En **Evaluación del desempeño → Metas de satisfacción** (`/metas-satisfaccion/`), todos los roles
pueden consultar, crear, editar y retirar metas. Pulse **+ Nueva meta** e indique:

- **Inicio del periodo** y **Fin del periodo**, ambas fechas incluidas. Se admite
  un solo día; un fin anterior se rechaza: **El fin del periodo no puede ser anterior al inicio.**
- **Indicador**: **Puntuación media de encuestas**, **Número de reclamaciones**
  o **Plazo medio de respuesta a reclamaciones**.
- **Valor objetivo**: puntuación entre 1 y 10, número de reclamaciones entero no
  negativo o plazo no negativo en días. Se admiten números finitos con hasta ocho
  cifras enteras, redondeados a cuatro decimales.
- **Sentido**: **Mínimo** exige valor real ≥ objetivo; **Máximo**, valor real ≤
  objetivo. La igualdad cumple en ambos sentidos.
- **Responsable** opcional, persona activa al elegirla. Se conserva si después
  se desactiva; una persona citada no se elimina. **Notas** es opcional.

La lista filtra por indicador, estado y responsable, ignorando valores desconocidos;
por defecto incluye vigentes y retiradas. **Editar** permite marcar **Retirada**.
No hay eliminación: una retirada conserva datos, autoría y auditoría y deja de
compararse. Las metas siguen siendo editables; no se crea historial inmutable
de resultados. Guardar sin cambios no añade auditoría y un rechazo no modifica nada.

### Análisis de satisfacción (9.1.2)

**Evaluación del desempeño → Análisis de satisfacción** (`/analisis-satisfaccion/`), también
accesible desde **Reclamaciones**, permite a todos los roles elegir inicio y fin
y pulsar **Analizar**. Por defecto abarca el año natural hasta hoy. Un periodo
invertido o una fecha inválida muestra un aviso sin calcular resultados.

Las cifras se calculan al consultar, sin modificar los registros de origen.
Solo la revisión por la dirección conserva una instantánea al celebrarse:

| Métrica | Definición |
|---|---|
| Número y puntuación media de encuestas | Encuestas cuya `fecha_encuesta` cae en el periodo inclusivo; media aritmética de `puntuacion`, escala 1–10 |
| Reclamaciones recibidas | Reclamaciones cuya `fecha_recepcion` cae en el periodo, incluidas las canceladas |
| Abiertas actualmente | Entre las recibidas en el periodo, estado actual `recibida` o `respondida` |
| Cerradas actualmente | Entre las recibidas en el periodo, estado actual `cerrada` |
| Canceladas actualmente | Entre las recibidas en el periodo, estado actual `cancelada`; no cuentan como abiertas ni cerradas |
| Respuestas del periodo y plazo medio de respuesta | Reclamaciones con `fecha_respuesta` dentro del periodo, aunque se recibieran antes; media de días naturales de `fecha_recepcion` a `fecha_respuesta`, no hasta `fecha_cierre` |

El desglose por cliente repite las métricas e incluye clientes con encuestas,
recepciones o respuestas en el periodo. Los estados son los actuales, no una
reconstrucción histórica al final del periodo. El plazo puede incluir reclamaciones
no contadas como recibidas; una respuesta el día de recepción tiene plazo cero.

Solo se comparan metas no retiradas cuyo periodo coincide con el analizado o lo
contiene por completo. Cada una muestra objetivo, valor real y **cumplida**,
**no cumplida** o **sin datos**. Las medias se comparan antes de redondear para
presentarlas. Sin encuestas o respuestas, la media es **Sin datos**. Si no hay
reclamaciones recibidas, el recuento es cero, pero la meta de número de reclamaciones
se muestra **sin datos**, nunca cumplida por ausencia de observaciones.
Las pantallas y PDF de encuestas existentes, la media anterior de la revisión y
el gráfico mensual conservan sus cálculos. El mismo análisis se añade a las
[entradas de la revisión](#entradas-932) y al [informe mensual](#informe-mensual-de-calidad),
para sus respectivos periodos.

## Mejoras

**Mejoras**, en el menú **Mejora** (`/mejoras/`), registra las mejoras del
apartado 10.1 (mejora continua). Todos los roles las consultan, crean y editan; solo los
administradores las eliminan. La lista conserva el orden de alta, muestra diez
registros por página y permite filtrar por estado, origen y responsable.

1. Pulsa **Nueva mejora** e introduce **Descripción** y **Fecha de
   identificación** (obligatorias; la fecha no puede ser futura).
2. Elige el **Responsable**, si procede, y el **Origen**. Si cambias el origen,
   pulsa **Actualizar origen** para mostrar su selector: no conformidad,
   hallazgo de auditoría, acción de revisión por la dirección, oportunidad u
   objetivo de calidad. El vínculo es opcional y solo admite registros del
   origen elegido; **Otro** no lleva vínculo. Añade el **Beneficio esperado**.
3. Guarda y abre la ficha desde la descripción para registrar el tratamiento.

| Acción en la ficha | Estado necesario | Resultado y evidencia |
|---|---|---|
| **Aprobar** | Propuesta | Aprobada; persona vinculada a tu usuario y fecha de aprobación |
| **Registrar implantación** | Aprobada | Implantada; fecha real, no futura ni anterior a la aprobación |
| **Revisar eficacia** | Implantada | Eficacia revisada; resultado, fecha y persona revisora distinta de la responsable |
| **Cancelar mejora** | Propuesta o Aprobada | Cancelada; motivo obligatorio y fecha; conserva la aprobación si existía |

Estas acciones están disponibles para todos los roles, exclusivamente desde
la web. Para aprobar o revisar la eficacia, tu usuario debe estar vinculado a
una persona. La revisión no puede ser anterior a la implantación ni futura;
**No eficaz** exige un comentario. La fecha de implantación queda vacía hasta
que se registra la implantación real: solo esas mejoras alimentan la entrada
de la revisión por la dirección correspondiente a su periodo.

**Proponer mejora.** En la página de una no conformidad, un hallazgo de
auditoría, una acción de la revisión por la dirección, una oportunidad o un
objetivo, el botón **Proponer mejora** crea en un paso la mejora vinculada,
con la descripción del registro, su origen, la fecha de hoy y, si el usuario
está vinculado a una persona activa, esa persona como responsable, y la abre
para editarla. No se ofrece sobre registros cancelados o descartados.

**Tendencia de la eficacia.** Bajo la lista, una tabla por trimestre y año con
las mejoras implantadas, las eficaces, las no eficaces, las pendientes de
revisión y la tasa de eficacia (eficaces entre las revisadas); también figura
entre las entradas de la revisión por la dirección.

MCP y la API JSON permiten crear y editar los datos ordinarios, nunca cambiar
el estado ni las evidencias del ciclo. Las personas citadas no pueden
eliminarse; deben desactivarse si dejan de participar.

## Otros registros

Estos registros son anteriores a los módulos descritos más arriba. Todos
tienen pantallas, y el servidor MCP (véanse
[Agentes y tokens de API](#agentes-y-tokens-de-api) y [`mcp.md`](mcp.md)) los
consulta y los escribe con las mismas reglas de rol.

| Registro | Apartado | Dónde | Campos |
|---|---|---|---|
| **Capacitaciones** | 7.2 | Menú **Apoyo** | **Tema**, **Fecha**, **Personal** y **Persona**, **Duración en Horas**, **Evaluación Final** |
| **Satisfacción** | 9.1.2 | Menú **Evaluación del desempeño** | **Cliente** (selector), **Tipo de encuesta**, **Canal**, **Fecha de Encuesta**, **Puntuación (1-10)**, **Comentarios** |

Notas:

- Los indicadores de auditoría, las capacitaciones y las mejoras alimentan
  las entradas de la revisión por la dirección.
- **Capacitaciones** se filtra por **Tema**, **Fecha** y **Personal**, y cada
  sesión tiene un **PDF** (**Registro de capacitación**). Una competencia
  acreditada puede citar una sesión como evidencia.
- La **evaluación final** de una capacitación registra el resultado (Eficaz,
  No eficaz o Pendiente), la fecha (no posterior a hoy ni anterior a la
  capacitación), el evaluador y un comentario. Un resultado distinto de
  «Pendiente» necesita fecha y evaluador. El texto libre anterior se muestra
  como «Evaluación final (texto heredado)» y ya no se edita.
- **Satisfacción** se filtra por **Cliente**, **Tipo de encuesta**, **Canal** y
  **Puntuación mínima**, y cada
  encuesta tiene un **PDF** (**Encuesta de satisfacción**).
- Todos los roles registran capacitaciones, mejoras y encuestas; solo los
  administradores las eliminan.

### Recursos de capacitación

**Recursos de capacitación** (`/recursos-formacion/`), en el menú **Apoyo**,
registra los recursos necesarios (apartado 7.1). Cada recurso
tiene **Recurso necesario** (obligatorio), **Requiere capacitación del
personal** y **Descripción y documentación**. La lista los ordena por recurso,
y la página de cada uno muestra sus campos. Todos los roles los consultan; los
administradores y los auditores los crean y los editan; solo los
administradores los eliminan, desde la página del recurso.

Cada recurso de capacitación tiene un **tipo** (material, curso, plataforma,
instalación u otro; opcional), un **responsable** (una persona activa) y un
**estado** (activo o retirado). El listado se filtra por tipo y estado. Los
recursos anteriores quedan activos y sin tipo ni responsable.

### Indicadores de auditoría

**Indicadores de auditoría** (`/indicadores-auditoria/`), en el menú
**Evaluación del desempeño**, es un registro heredado de resultados de auditoría y de
indicadores de desempeño (apartado 9.1). Cada indicador tiene **Área
auditada** (obligatoria, hasta 50 caracteres), **Fecha de la auditoría**
(obligatoria; un indicador nuevo empieza con la fecha de hoy), **Resultado**,
**Acción correctiva** e **Indicador de desempeño**.

- La lista muestra primero los más recientes y recuerda que es un registro
  heredado: los indicadores nuevos de los procesos se registran como
  [objetivos de la calidad](#objetivos-de-la-calidad), con su meta y sus
  mediciones.
- Es un histórico de solo lectura: ya no se crean ni se editan indicadores
  aquí (ni por la web, ni por la API JSON, ni por MCP). Los indicadores nuevos
  se registran como objetivos de calidad. Los administradores aún pueden
  eliminar una entrada, con un motivo.
- Todos los roles los consultan.

## Informes y notificaciones por correo electrónico

### Informe mensual de calidad

El **Informe mensual de calidad** (apartado 9.1) es un PDF que se envía por
correo electrónico a los administradores el día 1 de cada mes. Abarca el mes
natural que acaba de terminar y no está disponible desde las pantallas web.

La cabecera indica el periodo del informe (por ejemplo, **Periodo: septiembre
de 2026**) y, en **Generado el**, el día en que se generó: el día 1 en que se
envía, no el último día del mes.

Cada cifra cuenta:

| Cifra | Qué cuenta |
|---|---|
| **Auditorías** | Las auditorías con fecha en el mes, en cualquier estado |
| **No conformidades** | Las no conformidades detectadas en el mes |
| **Satisfacción media** | La puntuación media de las encuestas con fecha en el mes, sobre 10 (0 si no hay encuestas) |
| **Capacitaciones** | Las sesiones de capacitación con fecha en el mes |
| **No conformidades por estado** | Las no conformidades del mes, según su estado en el momento de generar el informe |
| **Acciones correctivas verificadas** | Las acciones correctivas cuya fecha de verificación cae en el mes, separadas en **Eficaces** y **No eficaces** |
| **Auditorías completadas** | Las auditorías con fecha en el mes que están **Completada** |
| **Hallazgos de auditoría por tipo** | Los hallazgos de las auditorías con fecha en el mes, por tipo |
| **Mediciones registradas** | Las mediciones de objetivos de la calidad con fecha en el mes |
| **Objetivos activos** | Los objetivos que están **Activo** al generar el informe y que empezaron, como tarde, el último día del mes |
| **Objetivos activos que cumplen la meta** | De ellos, los que cumplen su meta con las mediciones hasta el último día del mes |
| **Objetivos activos con medición vencida** | De ellos, los que tienen una medición vencida el último día del mes |

El apartado **Conformidad de productos y servicios** añade los totales del mes
natural y las tablas por proceso y por cliente con las
[definiciones de la entrada de conformidad](#conformidad-de-productos-y-servicios-913-a).
Sigue el patrón de cifras de acciones correctivas y objetivos de calidad;
el informe mensual no tiene un apartado de proveedores.

El **Análisis de satisfacción del cliente** añade, para ese mismo mes natural,
los totales, **Satisfacción por cliente** y **Metas de satisfacción**, según las
[definiciones del análisis](#análisis-de-satisfacción-912). Incluye todas las filas,
sin el límite de diez de la revisión. Los estados de las reclamaciones y las
metas son los del momento de generar el informe; no reconstruye estados
históricos. Sin observaciones muestra **sin datos** en medias y comparaciones;
el indicador anterior **Satisfacción media** conserva su cero sin encuestas.
Este apartado está incluido en el PDF enviado por correo.

Un objetivo cerrado después de terminar el mes ya no cuenta como activo,
porque el sistema no guarda la fecha de los cambios de estado.

### Notificaciones por correo electrónico

El servidor envía cuatro correos programados, a las horas indicadas abajo en
la zona horaria de la organización. Se envían a los usuarios activos con
dirección de correo electrónico; los demás se omiten. Los correos de
auditorías y de documentos no se envían cuando no hay nada que enumerar.
La parte del servidor (Redis y Celery) se describe en la
[guía de operaciones](operaciones.md#redis-y-celery).

| Asunto | Destinatarios | Cuándo | Contenido |
|---|---|---|---|
| **Recordatorio de Auditorías Próximas** | Usuarios con el rol **Auditor** | Todos los días a las 07:00 | Las auditorías **Pendiente** o **En Proceso** con fecha desde hoy hasta 7 días después, con área y fecha |
| **Reporte de Auditorías Pendientes** | Usuarios con el rol **Administrador** | Los lunes a las 08:00 | Todas las auditorías en estado **Pendiente**, sea cual sea su fecha, con número, área y fecha |
| **Reporte Mensual del Sistema de Gestión de Calidad** | Usuarios con el rol **Administrador** | El día 1 de cada mes a las 08:00 | El [informe mensual](#informe-mensual-de-calidad) del mes terminado, adjunto como `reporte-calidad-YYYY-MM.pdf` |
| **Revisiones periódicas de documentos pendientes** | Los administradores y los propietarios de documentos | Los lunes a las 08:00 | Los documentos en uso cuya fecha de próxima revisión ha llegado, con código, título y fecha de revisión |

El correo de revisión de documentos se prepara para cada destinatario:

- Los administradores reciben la lista completa, con el propietario de cada
  documento.
- Cada propietario recibe sus propios documentos a través de la cuenta de
  usuario vinculada a su persona (un usuario con rol Operativo, solo los
  documentos vigentes).
- Los propietarios sin usuario vinculado no reciben nada.

Los correos de restablecimiento de contraseña no son programados: se envían
cuando alguien solicita un enlace o cuando un administrador lo envía (véase
[Inicio de sesión y cuenta](#inicio-de-sesión-y-cuenta)).

## Términos

| Término | Significado |
|---|---|
| Acta | El PDF que recoge una revisión por la dirección |
| Administrador, Auditor, Operativo | Los tres roles de usuario; deciden qué puede hacer cada cuenta |
| Alcance del SGC | Los límites y la aplicabilidad del SGC (4.3), guardados por versiones: borrador, vigente y obsoleta |
| Auditor jefe | La persona que dirige una auditoría: **Auditor (persona)** |
| Cambio en el SGC | Un cambio planificado en el sistema de gestión de la calidad (6.3), con su plan, sus tareas, su aprobación, su implantación y la revisión de su eficacia |
| Capacitación | Una sesión de formación registrada; puede servir como evidencia de competencia |
| Celebrada | Una revisión por la dirección ya realizada; sus entradas quedan congeladas |
| Competencia acreditada | La evidencia de que una persona cumple un requisito de competencia |
| Competencia requerida | Lo que exige un rol del SGC: educación, formación, habilidad o experiencia |
| Cuestión del contexto | Un factor externo o interno que puede afectar a los resultados previstos del SGC (4.1) |
| De baja | Un documento retirado; no se elimina y queda de solo lectura |
| Fecha de corte | La fecha hasta la que cuentan los datos de una revisión por la dirección |
| Fuera de plazo | Un cambio en el SGC aprobado cuya fecha prevista de implantación ya ha pasado |
| Línea de reporte | Los roles por encima de un rol, desde el que lo dirige directamente hasta la cúspide |
| Medición vencida | Un objetivo activo cuya siguiente medición debía haberse registrado ya |
| Nivel, nivel residual | La gravedad de un riesgo según su probabilidad por su impacto, antes y después de sus acciones |
| Obsoleto | Una revisión de un documento sustituida o retirada; se conserva como evidencia |
| Persona | Quien trabaja bajo el SGC; no es lo mismo que una cuenta de usuario |
| Pertinente | Una cuestión del contexto o una parte interesada que influye en el SGC; una cuestión no pertinente justifica por qué |
| Prioridad | La importancia de una oportunidad según su beneficio por su viabilidad |
| Proceso relacionado | Un proceso con el que interactúa otro; la relación vale en ambos sentidos |
| Propietario | La persona responsable de un documento y de su revisión periódica |
| Revisión (de un documento) | Cada versión numerada de su texto; distinta de la revisión periódica y de la revisión por la dirección |
| Revisión vencida | Un riesgo o una oportunidad abiertos, una cuestión del contexto vigente o una parte interesada cuya próxima revisión ya ha pasado |
| SGC | Sistema de gestión de la calidad |
| Sin valorar | Un riesgo o una oportunidad que aún no tiene valoración |
| Superada | Una cuestión del contexto que ya no aplica; se conserva como evidencia |
| Token de API | La credencial con la que un agente de IA actúa en nombre de un usuario |
| Vigente | La revisión de un documento que está en vigor; la única que ve el rol Operativo |
