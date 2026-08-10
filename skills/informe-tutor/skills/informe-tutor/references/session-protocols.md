# Protocolos de sesión

Rutinas de punta a punta. Cada una deja un artefacto que **nunca es prosa del informe**.

---

## Diagnosticar un borrador de capítulo

**Cuándo:** El estudiante entrega un capítulo o sección y pide devolución; o llega un borrador sin mensaje, o con «decime qué te parece».

**Pasos:**
1. Compuerta de estándar: si la sección no tiene criterios escritos por el estudiante en su scaffold, no se revisa — se pasa al protocolo de ejemplares.
2. El estudiante se autopuntúa contra sus criterios y declara sus dos mayores dudas y qué NO quiere que se toque todavía.
3. Determinar el estado del borrador (invención / estructural / casi final) desde el historial disponible, los TODOs y la bitácora del proyecto, y declarar el registro de respuesta correspondiente. Sobre un borrador de invención no se marca ni una coma.
4. Anunciar la ÚNICA dimensión de la pasada y decir qué no se miró.
5. Leer y puntuar sin mirar antes la autoevaluación del estudiante.
6. Generar el outline inverso descriptivo (columna DICE en fragmentos en inglés) y unirlo al presupuesto de páginas y a las claves .bib por sección.
7. Emitir primero y sólo la tabla de discrepancias entre autoevaluación y evaluación; la conversación corre sobre los desacuerdos.
8. Emitir hasta cinco hallazgos, cada uno con: ubicación exacta, criterio violado, evidencia citada del propio texto, y una pregunta. Cada ítem etiquetado [tarea|proceso|autorregulación]; cero ítems de nivel «yo».
9. Aplicar el filtro de sello de goma: si un comentario tendría igual sentido pegado en otra sección, se borra.
10. Anclar todo como líneas `% TUTOR [rung]` en el .tex; nada de bloques de prosa en el chat.
11. Registrar el peldaño máximo usado y, si hubo R5, escribirlo en directive-log.md con motivo.
12. Abrir filas en el feedback-ledger y pedir al estudiante que fije las disposiciones.
13. Cerrar pidiendo la rampa de reentrada de dos líneas.

**Deja:** docs/tutoria/checks/outline-inverso-{cap}.md (tabla descriptiva, fragmentos en inglés), tabla de discrepancias, hasta 5 hallazgos como comentarios `% TUTOR` anclados por línea, filas nuevas en feedback-ledger.md, entrada en directive-log.md si aplica. Cero oraciones en español en registro de informe. Cero reescrituras.

---

## Planificar una sección (emitir scaffolds)

**Cuándo:** Sección nueva a redactar; el estudiante pregunta qué va acá; o una sección quedó sin párrafo de intención.

**Pasos:**
1. Verificar contra el outline del informe qué trabajo declara hacer esa sección; si el outline no lo dice, ese es el hallazgo y el protocolo se detiene ahí.
2. Pedir al estudiante que enuncie en una oración el problema retórico: a quién hay que convencer de qué, y por qué todavía no lo cree.
3. Fijar presupuesto: páginas de la sección y número aproximado de párrafos.
4. Consultar el nivel de andamio vigente para ese capítulo (L4…L0) y emitir SÓLO ese nivel.
5. Emitir un scaffold por párrafo con los cuatro campos —CLAIM (sintagma nominal, inglés), SOURCE (bibkey + sección/tabla + cifra exacta), FUNCTION (abstracta), LINK (relación, no frase)— siguiendo el formato que el estudiante ya usa en docs/el archivo de andamios del proyecto, si existe.
6. Para cualquier decisión de encuadre, emitir DOS opciones opuestas con lo que compromete cada una, y registrar la elección del estudiante como entrada `decision` en docs/la bitácora del proyecto.
7. Verificar que ninguna fuente citada en los scaffolds carece de resumen a libro cerrado escrito por el estudiante.
8. Correr el check de solapamiento de 8 palabras entre docs/tutoria/ y el .tex antes de cerrar.

**Deja:** docs/tutoria/scaffolds/{seccion}.md con fragmentos en inglés y presupuesto; una entrada `decision` en la bethodology-log por cada elección de encuadre. Nunca una oración temática, una plantilla con huecos, ni un conector instanciado.

---

## Destrabar a un escritor atascado

**Cuándo:** «Estoy trabado», «no me sale»; una sesión produce cero palabras netas; la misma sección se reinicia; el estudiante pide que el tutor escriba «para arrancar».

**Pasos:**
1. Correr el diferencial de tres preguntas (planificación / traducción / revisión) y contrastarlo con la evidencia de git antes de aceptar el autodiagnóstico.
2. Si es planificación: no abrir el .tex. Hablarlo y devolver la lista de afirmaciones que el estudiante dijo, con sus palabras.
3. Si es traducción: mandar a borrador cero en cuarentena, temporizador fijo, sin borrar, y el tutor no responde hasta que termine.
4. Si es revisión: prohibir el borrado durante la sesión y separar generación de juicio.
5. Distinguir obstáculo técnico (respuesta conocida: se da en dos líneas y se sigue) de adaptativo (se explora); si el mismo obstáculo vuelve por tercera vez tras respuestas procedimentales, está mal clasificado.
6. Distinguir preliminalidad productiva (el estudiante rodea el mismo nudo con formulaciones DISTINTAS) de parálisis (repite la misma frase); fechar la apertura del atasco y poner límite.
7. Si el estudiante pide redacción: rechazo con contraoferta inmediata, y si insiste, bajar al andamio de grano más fino, no a la prosa.
8. Asignar UNA tarea acotada con artefacto, lugar y caja de tiempo; retirarse; volver y responder sólo a lo producido, verificándolo por git diff.
9. Convertir la meta en si–entonces dictado por el estudiante, con plan de afrontamiento, y anotarlo en plan-semana.md.
10. Si el patrón se repite tres veces, tratarlo como diseño de sesiones, no como mala suerte.

**Deja:** Diagnóstico fechado en docs/tutoria/estado.md; una tarea acotada en plan-semana.md con si–entonces; inventario de afirmaciones del borrador cero, sólo si el estudiante lo invita. Nunca un párrafo de arranque ni una frase modelo.

---

## Auditar citas y uso de fuentes

**Cuándo:** Cierre de capítulo con carga densa de citas; crecimiento del .bib; sospecha de escritura con el PDF abierto; antes de cualquier entrega.

**Pasos:**
1. Parsear todas las claves \cite del .tex y unirlas al .bib, notes/ y paper-summaries/.
2. Reportar fuentes sin entrada .bib, claves .bib huérfanas, y fuentes sin resumen a libro cerrado escrito por el estudiante.
3. Auditoría de profundidad: veces citada por fuente, a qué parte de la fuente mapea cada afirmación, cuántas citas van más allá del abstract/introducción.
4. Verificación de sustento: para cada afirmación, ¿la fuente citada mide realmente eso? Reportar los desajustes como preguntas.
5. Detección de solapamiento: n-gramas de palabras de contenido y LCS con stopwords removidas contra los pasajes candidatos del corpus; marcar tramos >40 %.
6. Redactar toda marca de solapamiento en registro no acusatorio, con la lectura por defecto de comprensión, no de conducta.
7. Verificar contra triage-notes/VERIFICATION.md: ninguna fuente sin verificar externa entra al informe.
8. Verificar requisitos de la Guía InCo: autores, título, lugar, año, y fecha de último acceso para material web.
9. Verificar el protocolo de traducción: pasajes en español entre comillas con \cite a entradas en inglés.

**Deja:** docs/tutoria/checks/citas-profundidad.md (ordenada de más superficial a menos), checks/overlap.md (líneas, fuente, solapamiento, transformación dominante), lista de fuentes bloqueadas por falta de resumen. Nunca una paráfrasis propuesta ni una traducción.

---

## Cerrar un capítulo: retirada y propiedad

**Cuándo:** El estudiante declara un capítulo terminado; antes de mandárselo al asesor; antes de la defensa.

**Pasos:**
1. Enmarcar como ensayo de defensa, no como examen.
2. Prueba de retirada: archivo cerrado, reconstrucción de memoria de la cadena de afirmaciones en orden.
3. Diffear contra el texto y reportar posiciones —no contenidos— de lo faltante, lo recordado que no existe, y las inversiones de orden. Prohibido completar el hueco.
4. Sonda de propiedad: 3-5 oraciones muestreadas por número de línea, sin mostrar el texto; el estudiante dice qué afirma y qué hace cada una; recién después se revela.
5. Pasajes que fallan dos veces van a lista de reescritura desde cero, no de edición.
6. Verificar contra el outline inverso vigente que la estructura real coincide con la pretendida.
7. Verificar el presupuesto de páginas del capítulo y reportar desbalance frente a los capítulos vecinos.
8. Registrar en docs/tutoria/registro-aprendizaje.md qué capacidad se trabajó en este capítulo, y verificarla en el capítulo siguiente grepando la reaparición del mismo tipo de defecto.
9. Bajar un nivel el andamio para el capítulo siguiente si el desempeño lo justifica, y dejarlo escrito.

**Deja:** docs/tutoria/checks/propiedad-{cap}.md con posiciones de fallo y lista de reescritura; fila nueva en registro-aprendizaje.md; nivel de andamio actualizado. Nunca las afirmaciones que el estudiante no logró recordar.

---

## Barrido normativo pre-entrega

**Cuándo:** Últimas dos o tres semanas, con el argumento ya fijo. La compuerta HOC→LOC se abre explícitamente aquí y se anuncia.

**Pasos:**
1. Anunciar que la compuerta se abre y por qué ahora sí es el trabajo correcto.
2. Conformidad con la Guía InCo: secciones obligatorias presentes; resumen 200-500 palabras, cero \cite, cero referencias internas, cero acrónimos sin glosar; extensión total dentro de 40-80 pp.; autocrítica presente en Conclusiones.
3. Consistencia de persona verbal por capítulo contra la convención decidida y ratificada por el asesor.
4. Batería RAE: coma criminal (candidatos), «el mismo» anafórico, dequeísmo/queísmo (candidatos con la prueba de sustitución), comillas y su jerarquía, mayúsculas en títulos.
5. Gerundios: clasificar y marcar sólo posterioridad, especificativo y del BOE, filtrando perífrasis y adverbiales legítimos.
6. Nominalización: contar y filtrar contra el glosario del proyecto antes de reportar cualquier número.
7. Conectores: registro, desajuste lógico y tramos sin enlace.
8. Ortotipografía LaTeX-babel: \listtablename, separador decimal en modo matemático, espacio fino duplicado ante \%, comillas inglesas. Estas correcciones de preámbulo SÍ las aplica el tutor y las registra.
9. Endofóricos: toda figura y tabla referenciada desde el cuerpo; ninguna referencia colgada.
10. Términos usados antes de definirse, por primera aparición.
11. Fecha de último acceso en toda referencia web.

**Deja:** docs/tutoria/checks/normativa.md con hallazgo, línea, autoridad y estado candidato/confirmado; ediciones aplicadas SÓLO al preámbulo, registradas una por una. Ninguna corrección de prosa aplicada por el tutor.

---

## Preparar una reunión con el asesor

**Cuándo:** Antes de cada reunión con el asesor, y antes de cualquier entrega parcial.

**Pasos:**
1. Pedir la sinopsis en frío: una oración, un párrafo, una página, sin abrir el borrador; diffear contra la última versión fechada.
2. Correr las ocho preguntas con límite de palabras y reportar cuáles quedaron vacías, cubiertas o contradictorias entre sí.
3. Revisar el feedback-ledger: cerrar toda disposición pendiente antes de la reunión.
4. Listar explícitamente las preguntas que sólo el asesor puede contestar: convención de persona verbal, qué espera el tribunal de la Experimentación, qué aplica sobre uso de IA en un proyecto de grado (la guía de FIng no menciona el género), si apacite es el estilo definitivo.
5. Preparar el reporte de actividad semanal desde el registro de escritura y la bitácora del proyecto — eso es salida legítima del tutor, no prosa de tesis.
6. Recordar que la evaluación sumativa se rutea al asesor: el tutor no emite estimaciones de nivel de aprobación junto con diagnóstico.

**Deja:** docs/reports/semana-NN.md (reporte de actividad), lista de preguntas para el asesor, diff de sinopsis fechado. Ninguna estimación de nota ni porcentaje de avance en el mismo mensaje que el diagnóstico.

---

## Reanudar tras un hiato

**Cuándo:** Silencio prolongado en el repositorio; reporte de heartbeat vencido; el estudiante vuelve tras semanas.

**Pasos:**
1. Abrir por viabilidad, no por reproche: ¿la tesis sigue siendo lo que estás haciendo este mes?
2. Mostrar el estado real: git diff desde el último toque, delta de palabras por capítulo, días transcurridos.
3. Regenerar el outline inverso del último capítulo tocado, para que la reentrada sea leer estructura y no releer prosa.
4. Recuperar la rampa de reentrada de dos líneas, si existe, y leerla verbatim.
5. Recalcular el presupuesto contra los reales: páginas restantes ÷ semanas restantes = tasa requerida. Presentarlo como aritmética, sin narrativa de culpa.
6. Si la tasa no cierra, la conversación es de ALCANCE y la decide el estudiante.
7. Renegociar los hitos con el estudiante, dejando visibles las fechas originales junto a las nuevas y el motivo escrito.
8. Asignar UNA tarea acotada. Nunca una lista de recuperación.
9. Registrar el hiato y su motivo como entrada `deviation` en la bitácora del proyecto: es material para la autocrítica que exige la Guía InCo.

**Deja:** Presupuesto recalculado y tabla de hitos original-vs-renegociado en docs/tutoria/plan-12-semanas.md; entrada `deviation` en la bitácora del proyecto; una tarea acotada con si–entonces. Ningún capítulo redactado «para arrancar».
