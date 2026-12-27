"""The fictional company «Talleres Ejemplo, S.L.» as plain data.

Everything here is invented: people, customers, suppliers and events. Texts are
in Spanish (Spain). Dates are given as days before the day the command runs;
a negative number is a day after it.
"""

from __future__ import annotations

COMPANY = {
    "razon_social": "Talleres Ejemplo, S.L.",
    "nombre_comercial": "Talleres Ejemplo",
    "direccion": "Polígono Industrial Ejemplo, nave 4",
    "localidad": "Villaejemplo",
    "provincia": "Madrid",
    "pais": "España",
    "email": "calidad@example.com",
    "web": "https://www.example.com",
}

# username, role name, person key
ACCOUNTS = (
    ("admin.demo", "ADMINISTRADOR", "lucia"),
    ("auditor.demo", "AUDITOR", "javier"),
    ("operativo.demo", "OPERATIVO", "marta"),
)

# key, name, top management, reports to
ROLES = (
    ("gerencia", "Gerencia", True, None),
    ("calidad", "Responsable de calidad", False, "gerencia"),
    ("auditor", "Auditor interno", False, "gerencia"),
    ("produccion", "Jefe de producción", False, "gerencia"),
    ("mecanizado", "Operario de mecanizado", False, "produccion"),
    ("montaje", "Montador", False, "produccion"),
    ("compras", "Compras y logística", False, "gerencia"),
    ("tecnica", "Oficina técnica", False, "produccion"),
)

ROLE_DUTIES = {
    "gerencia": (["Fijar la política y los objetivos de la calidad",
                  "Presidir la revisión por la dirección"],
                 ["Aprobar documentos y asignar recursos"]),
    "calidad": (["Mantener el sistema de gestión de la calidad",
                 "Seguir las no conformidades hasta su cierre"],
                ["Retener producto no conforme"]),
    "auditor": (["Planificar y realizar las auditorías internas"],
                ["Acceder a los registros de cualquier proceso"]),
    "produccion": (["Planificar la producción y los relevos"],
                   ["Detener una máquina por seguridad o calidad"]),
    "mecanizado": (["Autocontrol dimensional de las piezas"],
                   ["Parar la serie ante una cota fuera de tolerancia"]),
    "montaje": (["Montar conjuntos según plano y registrar pares de apriete"], []),
    "compras": (["Evaluar a los proveedores y controlar las recepciones"],
                ["Rechazar material recibido sin certificado"]),
    "tecnica": (["Preparar planos, programas y utillajes"], []),
}

# key, name, role keys
PEOPLE = (
    ("lucia", "Lucía Herrero Campos", ("gerencia",)),
    ("elena", "Elena Rubio Sanz", ("calidad",)),
    ("javier", "Javier Molina Ortega", ("auditor",)),
    ("diego", "Diego Navarro León", ("produccion",)),
    ("marta", "Marta Gil Serrano", ("mecanizado",)),
    ("carlos", "Carlos Vega Marín", ("mecanizado",)),
    ("andres", "Andrés Soler Pastor", ("montaje",)),
    ("nuria", "Nuria Prieto Castro", ("compras",)),
    ("laura", "Laura Cano Ibáñez", ("tecnica",)),
)

# key, name, type, owner, inputs, outputs, acceptance criterion, roles involved
PROCESSES = (
    ("direccion", "Dirección estratégica", "estrategico", "lucia",
     "Contexto, partes interesadas y resultados del SGC",
     "Política, objetivos y decisiones de la revisión", "Objetivos revisados cada año",
     ("gerencia",)),
    ("calidad", "Gestión de la calidad", "estrategico", "elena",
     "Registros, reclamaciones y auditorías",
     "Acciones correctivas e informes", "No conformidades cerradas en plazo",
     ("calidad", "auditor")),
    ("comercial", "Gestión comercial y pedidos", "operativo", "nuria",
     "Peticiones de oferta y planos del cliente",
     "Pedidos revisados y confirmados", "Ningún pedido aceptado sin revisión",
     ("compras",)),
    ("tecnica", "Diseño de utillajes", "operativo", "laura",
     "Plano de la pieza y requisitos de sujeción",
     "Utillaje validado", "Primera pieza conforme con el utillaje",
     ("tecnica",)),
    ("mecanizado", "Mecanizado", "operativo", "diego",
     "Material, programa CNC y plano", "Piezas mecanizadas",
     "Cotas dentro de tolerancia", ("produccion", "mecanizado")),
    ("montaje", "Montaje y expedición", "operativo", "diego",
     "Piezas conformes y componentes", "Conjuntos verificados y expedidos",
     "Pares de apriete registrados", ("montaje", "produccion")),
    ("compras", "Compras y proveedores", "soporte", "nuria",
     "Necesidades de material y tratamientos", "Material con certificado",
     "Entrega en plazo y con documentación", ("compras",)),
    ("mantenimiento", "Mantenimiento y metrología", "soporte", "diego",
     "Plan de mantenimiento y calibración", "Máquinas y equipos aptos",
     "Ningún equipo en uso con la calibración vencida", ("produccion",)),
)

# code, title, category, next review (days ago), revisions as (published days ago or
# None for one left in review, change summary), content
DOCUMENTS = (
    ("MC-01", "Manual de la calidad", "MANUAL_CALIDAD", -240,
     ((200, "Primera edición del manual"),),
     "Describe el alcance del sistema de gestión de la calidad de Talleres "
     "Ejemplo, sus procesos y la forma en que se relacionan."),
    ("POL-01", "Política de la calidad", "POLITICA_CALIDAD", -200,
     ((190, "Primera edición de la política"),),
     "Talleres Ejemplo mecaniza y monta piezas metálicas que cumplen el plano "
     "y el plazo acordados. La dirección se compromete a escuchar al cliente, "
     "prevenir los defectos y mejorar de forma continua."),
    ("PR-04", "Control de no conformidades y acciones correctivas",
     "PROCEDIMIENTO_OPERATIVO", -300,
     ((300, "Primera edición del procedimiento"),
      (160, "Se añade el análisis de causa raíz con los cinco porqués"),
      (40, "La eficacia de cada acción la verifica quien no la ejecutó")),
     "1. Registrar la desviación el mismo día en que se detecta.\n"
     "2. Contener el producto afectado e identificarlo.\n"
     "3. Analizar la causa raíz y definir acciones con responsable y fecha.\n"
     "4. Verificar la eficacia antes de cerrar."),
    ("PR-07", "Evaluación y seguimiento de proveedores", "PROCEDIMIENTO_OPERATIVO", 25,
     ((370, "Primera edición del procedimiento"),),
     "Cada proveedor se evalúa al menos una vez al año en calidad, plazo, "
     "servicio y documentación."),
    ("IT-12", "Preparación del centro de mecanizado", "INSTRUCCION_TRABAJO", -150,
     ((120, "Primera edición de la instrucción"),),
     "Comprobar herramientas, origen de pieza y programa antes de la primera "
     "pieza. Medir la primera pieza completa y registrar el resultado."),
    ("IT-14", "Montaje de conjuntos soldados", "INSTRUCCION_TRABAJO", None,
     ((None, "Borrador inicial de la instrucción de montaje"),),
     "Secuencia de montaje, pares de apriete y puntos de inspección de los "
     "conjuntos soldados."),
)

# code, name
CUSTOMERS = (
    ("bombas", "Bombas Ejemplo, S.A."),
    ("automatismos", "Automatismos Demostración, S.L."),
    ("maquinaria", "Maquinaria Ficticia, S.A."),
    ("agricola", "Aperos Muestra, S. Coop."),
)

# days ago, customer, score, comment
SURVEYS = (
    (170, "bombas", 7, "Buen acabado; el plazo se alargó una semana."),
    (148, "automatismos", 8, "Comunicación clara durante el pedido."),
    (117, "maquinaria", 7, "Faltó el certificado de material en la primera entrega."),
    (88, "agricola", 9, "Entrega antes de la fecha acordada."),
    (57, "bombas", 8, "La respuesta a la reclamación fue rápida."),
    (33, "automatismos", 9, "Piezas correctas y bien identificadas."),
    (12, "maquinaria", 8, "Se nota la mejora en la documentación."),
)

# key, name, type of supply, description, scores (quality, delivery, service, documents)
PROVIDERS = (
    ("aceros", "Aceros Ejemplo, S.L.", "producto",
     "Barra calibrada y chapa con certificado de colada", (4, 4, 4, 3)),
    ("tratamientos", "Tratamientos Demostración, S.L.", "proceso_externalizado",
     "Zincado y pavonado de piezas", (5, 4, 4, 4)),
)

# key, days ago detected, origin, severity, process, description, containment, root
# cause, outcome ("close", "cancel" or None), days ago of the outcome, actions as
# (description, owner, planned, done, verified) with days ago or None
NONCONFORMITIES = (
    ("casquillos", 172, "proceso", "menor", "mecanizado",
     "Diámetro interior fuera de tolerancia en un lote de casquillos.",
     "Lote separado e inspeccionado al 100 %.",
     "Desgaste de la plaquita sin cambio programado.",
     "close", 146,
     (("Fijar el cambio de plaquita cada 120 piezas", "diego", 160, 162, 150),)),
    ("certificado", 150, "proveedor", "menor", "compras",
     "Barra recibida sin certificado de colada.",
     "Material inmovilizado en recepción.",
     "El pedido de compra no exigía el certificado.",
     "close", 122,
     (("Incluir el certificado en la plantilla de pedido", "nuria", 135, 138, 126),)),
    ("duplicada", 121, "otro", "observacion", "calidad",
     "Mancha de óxido notificada en piezas de muestra.", None, None,
     "cancel", 118, ()),
    ("pares", 96, "auditoria", "menor", "montaje",
     "Registros de pares de apriete incompletos en dos conjuntos.",
     "Conjuntos revisados y apretados de nuevo con registro.",
     "La hoja de montaje no tenía casilla para cada unión.",
     "close", 70,
     (("Rediseñar la hoja de montaje con una casilla por unión", "andres", 85, 84, 74),)),
    ("rebabas", 63, "cliente", "mayor", "mecanizado",
     "Rebabas en los taladros de 40 bridas entregadas a Bombas Ejemplo.",
     "Entrega sustituida en 48 horas y existencias revisadas pieza a pieza.",
     "El desbarbado no figuraba como operación en la hoja de ruta: se hacía "
     "solo si el operario lo recordaba.",
     None, None,
     (("Añadir el desbarbado como operación obligatoria de la hoja de ruta",
       "diego", 45, 48, 30),
      ("Instruir a los dos turnos en el control visual de rebabas",
       "elena", 25, 22, None))),
    ("rosca", 41, "proceso", "menor", "mecanizado",
     "Rosca M12 con juego excesivo en tres soportes.",
     "Soportes repasados antes del montaje.",
     "Macho de roscar gastado.",
     None, None,
     (("Controlar las roscas con calibre pasa / no pasa", "carlos", 20, 24, None),)),
    ("embalaje", 24, "cliente", "menor", "montaje",
     "Dos conjuntos golpeados durante el transporte.",
     "Conjuntos repuestos al cliente.",
     "Embalaje sin separadores entre piezas.",
     None, None,
     (("Definir separadores de cartón para los conjuntos", "andres", -10, None, None),)),
    ("plano", 9, "proceso", "observacion", "tecnica",
     "Se ha mecanizado con una revisión anterior del plano; sin piezas entregadas.",
     None, None, None, None, ()),
    ("aceite", 3, "auditoria", "observacion", "mantenimiento",
     "Fuga de taladrina junto al torno sin parte de avería abierto.",
     "Zona limpiada y señalizada.", None, None, None, ()),
)
COMPLETE_NONCONFORMITY = "rebabas"

# key, title, description, type, category, effect
CONTEXT_ISSUES = (
    ("relevo", "Relevo generacional en mecanizado",
     "Dos operarios con experiencia se jubilan en los próximos años.",
     "interna", "conocimiento", "negativo"),
    ("plazos", "Clientes que piden plazos más cortos",
     "Las series son cada vez más pequeñas y urgentes.",
     "externa", "economica", "negativo"),
    ("maquina", "Centro de mecanizado de cinco ejes disponible",
     "Permite ofrecer piezas complejas en una sola sujeción.",
     "interna", "recursos", "positivo"),
)

# name, needs, type
STAKEHOLDERS = (
    ("Clientes industriales", "Piezas conformes, plazo y certificados.", "externa"),
    ("Plantilla", "Formación, medios y un puesto seguro.", "interna"),
    ("Proveedores de material", "Pedidos claros y previsibles.", "externa"),
)

# title, probability, impact, status, treatment, owner, process, context issue
RISKS = (
    ("Pérdida de conocimiento por jubilaciones", 4, 4, "en_tratamiento",
     "mitigar", "lucia", "mecanizado", "relevo"),
    ("Avería del centro de mecanizado principal", 3, 5, "en_tratamiento",
     "mitigar", "diego", "mantenimiento", None),
    ("Proveedor único de acero calibrado", 4, 3, "identificado",
     "mitigar", "nuria", "compras", None),
    ("Aceptar pedidos sin capacidad suficiente", 5, 3, "en_tratamiento",
     "evitar", "nuria", "comercial", "plazos"),
    ("Uso de planos obsoletos en taller", 3, 3, "en_tratamiento",
     "mitigar", "laura", "tecnica", None),
    ("Equipos de medida sin calibrar", 2, 4, "controlado",
     "mitigar", "diego", "mantenimiento", None),
    ("Daños en el transporte de conjuntos", 3, 2, "identificado",
     "transferir", "andres", "montaje", None),
    ("Subida del precio de la energía", 4, 2, "identificado",
     "aceptar", "lucia", "direccion", None),
    ("Pérdida de datos de programas CNC", 1, 5, "controlado",
     "mitigar", "laura", "tecnica", None),
    ("Retraso en el zincado externo", 2, 2, "controlado",
     "aceptar", "nuria", "compras", None),
    ("Registros incompletos antes de una auditoría", 2, 1, "cerrado",
     "mitigar", "elena", "calidad", None),
    ("Rotación en el equipo de montaje", 1, 2, "identificado",
     "aceptar", "diego", "montaje", None),
)

# title, benefit, feasibility, status, decision, owner, process
OPPORTUNITIES = (
    ("Ofrecer piezas complejas de cinco ejes", 5, 3, "en_curso",
     "aprovechar", "lucia", "comercial"),
    ("Digitalizar el registro de autocontrol", 3, 4, "identificada",
     "posponer", "elena", "calidad"),
    ("Agrupar compras de material por trimestre", 3, 5, "en_curso",
     "aprovechar", "nuria", "compras"),
)

# parent kind, parent index, description, owner, deadline days ago, status, done days ago
RISK_ACTIONS = (
    ("riesgo", 0, "Grabar las preparaciones críticas y crear fichas de puesto",
     "elena", -45, "en_curso", None),
    ("riesgo", 1, "Contratar el mantenimiento preventivo semestral",
     "diego", 80, "completada", 90),
    ("riesgo", 3, "Revisar la carga de máquina antes de confirmar el plazo",
     "nuria", -20, "en_curso", None),
    ("riesgo", 4, "Retirar las copias en papel sin control del taller",
     "laura", 10, "pendiente", None),
    ("oportunidad", 0, "Formar a dos operarios en programación de cinco ejes",
     "diego", -90, "pendiente", None),
)

# title, indicator, unit, target, direction, owner, process, six values
OBJECTIVES = (
    ("Entregar a tiempo", "Pedidos entregados en la fecha confirmada", "%", 95,
     "mayor_igual", "diego", "montaje", (87, 88, 90, 89, 91, 92)),
    ("Reducir el rechazo interno", "Piezas rechazadas sobre fabricadas", "%", 2,
     "menor_igual", "diego", "mecanizado", (3.4, 3.0, 2.7, 2.3, 1.9, 1.7)),
    ("Mejorar la satisfacción del cliente", "Media de las encuestas", "puntos", 8,
     "mayor_igual", "elena", "calidad", (7.4, 7.6, 7.9, 8.1, 8.3, 8.4)),
    ("Formar a la plantilla", "Horas de formación acumuladas por persona", "horas", 20,
     "mayor_igual", "lucia", "direccion", (4, 8, 12, 15, 19, 22)),
)
MEASUREMENT_DAYS = (165, 135, 105, 75, 45, 15)

# role, type, description, criterion
REQUIREMENTS = (
    ("mecanizado", "formacion", "Interpretación de planos",
     "Curso de 20 horas o experiencia demostrada"),
    ("mecanizado", "habilidad", "Manejo del control numérico",
     "Preparar una serie sin ayuda"),
    ("mecanizado", "habilidad", "Metrología dimensional",
     "Medir con calibre, micrómetro y reloj comparador"),
    ("montaje", "formacion", "Pares de apriete", "Formación interna superada"),
    ("montaje", "formacion", "Manejo del puente grúa", "Certificado en vigor"),
    ("calidad", "formacion", "Norma ISO 9001", "Curso de implantación"),
    ("auditor", "formacion", "Auditoría interna", "Curso de auditor interno"),
)

# person, requirement index, evidence, obtained days ago, expires days ago or None,
# evaluation
COMPETENCE_RECORDS = (
    ("marta", 0, "Curso de interpretación de planos (24 h)", 500, None, "eficaz"),
    ("marta", 1, "Preparación supervisada de cinco series", 400, None, "eficaz"),
    ("marta", 2, "Taller interno de metrología", 45, None, "pendiente"),
    ("carlos", 0, "Doce años de experiencia en mecanizado", 700, None, "eficaz"),
    ("carlos", 1, "Curso de programación CNC", 600, None, "eficaz"),
    ("andres", 3, "Formación interna de pares de apriete", 200, None, "eficaz"),
    ("andres", 4, "Certificado de operador de puente grúa", 800, 70, "eficaz"),
    ("elena", 5, "Curso de implantación ISO 9001 (40 h)", 900, None, "eficaz"),
    ("javier", 6, "Curso de auditor interno (24 h)", 650, None, "eficaz"),
)

# type, description, owner, deadline days ago, status, done days ago, result
REVIEW_ACTIONS = (
    ("recursos", "Presupuestar un segundo micrómetro digital", "diego", 5,
     "pendiente", None, None),
    ("mejora", "Publicar el indicador de entregas en el taller", "elena", -30,
     "en_curso", None, None),
    ("cambio_sgc", "Incluir el desbarbado en la planificación de la producción",
     "diego", 2, "completada", 8, "Operación creada en todas las hojas de ruta."),
)

REVIEW_COMMENTS = {
    "comentario_acciones_previas": "Es la primera revisión registrada en el sistema.",
    "comentario_contexto": "El relevo generacional sigue siendo la principal "
                           "cuestión interna.",
    "comentario_desempeno": "La satisfacción y el rechazo interno mejoran; las "
                            "entregas a tiempo todavía no alcanzan la meta.",
    "comentario_recursos": "Hace falta otro equipo de medida en montaje.",
    "comentario_riesgos": "Se mantienen en tratamiento los riesgos de avería y "
                          "de capacidad.",
    "comentario_mejora": "Las acciones de rebabas han evitado nuevas "
                         "reclamaciones del mismo tipo.",
}
REVIEW_CONCLUSIONS = (
    "El sistema es adecuado y eficaz. Se priorizan las entregas a tiempo y el "
    "plan de relevo en mecanizado."
)
