# Corpus de tesis InCo — patrones de estructura y estilo

Base empírica del skill. 12 tesis de grado del **Instituto de Computación, Facultad de Ingeniería, UdelaR**, obtenidas de Colibrí (colección `20.500.12008/26`, "Tesis de grado", 809 ítems).

Datos crudos por tesis: `corpus.json`. PDFs re-descargables desde las URLs que ahí figuran.

## Cómo leer los números

Cada afirmación lleva su nivel de soporte. **Nunca cites una cifra de este archivo sin su etiqueta.**

| Etiqueta | Significa |
|---|---|
| `[MEDIDO n=X]` | Contado por `thesis-profile.py` sobre el PDF. Reproducible. |
| `[LEÍDO n=X]` | Un agente leyó el texto y lo reportó. Fiable para estructura y citas verbatim; no re-verificado cifra por cifra. |
| `[n=1]` | Una sola tesis lo hace. **No es un patrón.** |
| `[NO VERIFICADO]` | Afirmado en el análisis pero sin respaldo medible. Tratar como hipótesis. |

### Dos tesis no son medibles

`25235` y `31526` son **PDFs escaneados sin capa de texto** (0 caracteres, 86 y 109 páginas). Cualquier número sobre ellas fue tipeado a mano, no medido. **Están excluidas de todo agregado.** `tesseract` local sólo tiene datos de inglés; recuperarlas requiere instalar `tesseract-lang` para español.

Por eso todos los agregados dicen **n=10**, no n=12.

### Sesgo del corpus — declararlo antes de generalizar

- **7 de 12 vienen de una sola línea de investigación** (el grupo de ingeniería de software empírica del InCo). Lo que este archivo llama "estilo de la casa" es en buena medida el estilo de un grupo, no "el estilo InCo". Si el asesor del proyecto pertenece a esa línea, el sesgo juega a favor; si no, hay que descontarlo explícitamente.
- Sólo hay dos familias temáticas: SE empírica y ML/NLP. Nada de sistemas, bases de datos, redes, HCI ni teoría.
- Años agrupados en 2016–17 y 2025–26.
- **Es un corpus de tesis aprobadas, no de tesis buenas.** Enseña la mediana, no el techo. Las notas obtenidas se desconocen.
- La única fuente de verdad sobre criterios de evaluación —la rúbrica del tribunal— no está en el corpus.

---

## 1. Las 12 tesis

| id | año | tutor(es) | tema | medible |
|---|---|---|---|---|
| `20253` | 2018 | Nesmachnow, Massobrio | Aprendizaje computacional → generación automática de programas | sí |
| `25160` | 2020 | Pizard, Vallespir | Ingeniería de software basada en evidencia en la industria local | sí |
| `25235` | 2020 | Rodríguez Bocca | GCN ante datos con ruido | **no — escaneada** |
| `31526` | 2022 | Apa, Casella, Vallespir | Análisis de defectos de diseño | **no — escaneada** |
| `43117` | 2023 | Pizard | Técnicas cualitativas para entrenamiento EBSE | sí |
| `46066` | 2024 | Rosá, Moncecchi | Búsqueda de respuestas con LLM | sí |
| `50330` | 2016 | Vallespir | Efectividad del diseño detallado y revisiones personales (TSP) | sí |
| `53184` | 2025 | Chiruzzo, Góngora | IVIE — generación validada de mundos jugables | sí |
| `55112` | 2017 | Vallespir, Moreno | Beneficios del PSP — revisión sistemática | sí |
| `55372` | 2026 | Richart, Baliosian | Predicción de latencias con GNN heterogéneas | sí |
| `55438` | 2026 | Wonsever, Garat | Modelos de lenguaje para análisis narrativo | sí |
| `56087` | 2026 | Apa, Vallespir | Gestión de deuda técnica en Uruguay | sí |

`56087` es el ejemplar más útil del corpus: es el más reciente y **el único** con sección de amenazas a la validez usando una taxonomía. Si el proyecto necesita un solo modelo a imitar, es ése.

> La columna de tutores es **metadata bibliográfica** de tesis publicadas en Colibrí, no una referencia al asesor de ningún proyecto en particular. Sirve para una cosa concreta: localizar tesis dirigidas por el propio asesor, que son el mejor predictor disponible de lo que ese asesor espera.

---

## 2. Presupuesto de páginas

### Medido sobre el PDF `[MEDIDO n=10]`

| métrica | mín | mediana | máx |
|---|---|---|---|
| páginas PDF totales | 67 | 111 | 147 |
| cuerpo (1ª sección numerada → bibliografía) | 57 | 72 | 110 |
| figuras | 1 | 19 | 53 |
| tablas | 3 | 10 | 21 |
| palabras del resumen | 217 | 317 | 603 |

7/10 caen dentro de 40–80 páginas de cuerpo. 3 lo exceden (97, 100, 110). Ninguna baja de 40.
**Resumen:** 8/9 medibles caen en 200–500 palabras. La única violación es `55372` con 603.

### Por rol de capítulo, derivado del índice del PDF `[MEDIDO]`

Los títulos se clasifican por expresión regular, así que las tesis que titulan sus capítulos temáticamente caen en "otros" — de ahí que la n varíe por fila.

| rol | n | mín | mediana | máx |
|---|---|---|---|---|
| Introducción | 10 | 2 | **4** | 6 |
| Descripción del problema | 1 | 8 | 8 | 8 |
| Background (marco teórico + estado del arte) | 8 | 14 | **21,5** | 41 |
| Parte central (aporte propio) | 7 | 4 | **20** | 50 |
| Experimentación / resultados | 9 | 4 | **23** | 50 |
| Conclusiones | 9 | 2 | **6** | 20 |
| Referencias | 6 | 2 | 3 | 8 |
| Anexos | 3 | 2 | 8 | 29 |

Introducción (4) y Experimentación (23) coinciden exactamente con la lectura cualitativa independiente — son las dos cifras más sólidas del corpus.

### Presupuesto recomendado para un informe de 40–80 páginas

Objetivo: ~72 páginas de cuerpo. Construido desde las medianas, corregido por lo que el corpus sistemáticamente omite (validez, autocrítica, gestión).

| capítulo | pp | % | fundamento |
|---|---|---|---|
| 1. Introducción | 5 | 7 % | mediana 4, +1 por tener que alojar RQs numeradas + objetivos general/específicos + organización |
| 2. Descripción del problema | 4–5 | 6 % | `[n=1]`: la única tesis con este capítulo gasta 8 pp y es el caso de bloat del corpus |
| 3. Marco Teórico | 14–16 | 21 % | mediana de background 21,5 **incluye** estado del arte; es el techo duro |
| 4. Estado del arte | 8–10 | 12 % | `[n=1]`: el único capítulo de antecedentes con título propio son 9 pp (`20253`) |
| **Background (2+3+4)** | **26–30** | **≈38 %** | por encima de la mediana del corpus; sólo justificable si la propuesta del proyecto se comprometió explícitamente a un relevamiento del estado del arte |
| 5. Diseño del estudio + instrumento | 14–16 | 21 % | mediana 20; separar protocolo (presente, reusable) de ejecución (pretérito) |
| 6. Experimentación y resultados (incl. §Amenazas a la validez, 2–3 pp) | 18–20 | 27 % | mediana 23 |
| 7. Conclusiones (Conclusiones · Autocrítica · Gestión · Trabajo futuro) | 6–7 | 9 % | mediana 6, pero esa mediana es *por qué* 11/12 incumplen la guía |
| **Cuerpo** | **73–83** | | recortar cap. 3 primero si se pasa |
| Referencias | 3–6 | — | |
| Anexos | 15–25 | — | **gratis**, no cuentan contra la banda |

---

## 3. Patrones estructurales

- **Los nombres de capítulo son funciones, no etiquetas.** `[LEÍDO n=12]` Sólo "Introducción", "Conclusiones y trabajo futuro", "Referencias" y "Anexos" sobreviven literales. "Revisión de antecedentes" aparece literal en **1/12**; el resto usa "Estado del arte", "Marco Teórico", "Contexto Teórico", "Antecedentes: una aproximación a…". "Parte central" **nunca** es un título. "Experimentación" literal en 3/12; si no, "Resultados, análisis y discusión", "Análisis Experimental", "Evaluación y Resultados".

- **Partir el background en dos es normal; en tres no.** `[LEÍDO]` `20253` es la única con problema + marco teórico + trabajos relacionados como tres capítulos, y tiene la peor relación background/aporte del corpus (47 % / 16 %). Las formas comunes son un capítulo fusionado (6/12) o dos con trabajos distintos: conceptos del dominio + el método que vas a usar (4/12).

- **La parte central se parte en dos por una costura declarada.** `[LEÍDO n=5]` Y las cinco la declaran en voz alta: qué/por qué vs cómo (`53184`); protocolo vs ejecución con títulos de sección **espejados** (`56087` §4.3–4.6 ↔ §5.1–5.4; `25160` cap. 3 ↔ cap. 4); instrumento vs corrida (`55112`). Los capítulos de protocolo van en **presente normativo** como receta reusable; los de ejecución en **pretérito**, con los desvíos.

- **Cada capítulo abre con un párrafo-hoja-de-ruta sin numerar** que nombra sus propias secciones por número: *"En la Sección 2.1 se introduce… y finalmente en la Sección 2.6 se presenta…"*. `[LEÍDO n=6, generalizado a 12 — NO VERIFICADO para las otras 6]` Es el tic estructural más consistente y cuesta tres oraciones por capítulo.

- **La Introducción termina en "Organización del documento".** `[LEÍDO n=12]` El patrón más universal del corpus. Dos formatos, mitad y mitad: párrafo corrido con una oración por capítulo, o lista con una línea por capítulo. Fórmula: *"En el capítulo N se presenta/describe/aborda…"*, verbos variados, cerrando con *"Por último, el capítulo N…"*.

- **Forma más frecuente de la Introducción: 4 slots** `[LEÍDO n=4]` — preámbulo embudo sin título (1–2 pp) → Objetivos → un "Trabajo realizado" en pretérito que **deliberadamente spoilea el resultado** → Estructura del documento.

- **Los objetivos son una sección, no un par de títulos.** `[LEÍDO]` Sólo `55372` da §1.3.1 "Objetivo general" y §1.3.2 "Objetivos específicos" como subsecciones numeradas `[n=1]`. 8/12 usan el vocabulario dentro de un único §Objetivos. **2/12 no tienen sección de objetivos** (`20253`, `43117`) y la sustituyen por una lista de contribuciones.

- **Las preguntas de investigación son opcionales pero decisivas.** `[LEÍDO]` 6/12 tienen RQs etiquetadas. `20253` no contiene **ni una sola interrogación en 67 páginas**, y su Conclusiones sólo puede re-narrar. Pero la ubicación casi siempre falla: sólo 2/12 las ponen en la Introducción; el resto las esconde en la página 23–34.

- **Cuando hay RQs, se vuelven la columna vertebral.** `[LEÍDO n=3]` Las subsecciones de resultados se titulan con la etiqueta (*"6.1 RQ1: Tipos de DT…"*), cada una **re-cita su RQ verbatim** antes de responderla, y las Conclusiones las contestan una por una.

- **El capítulo de resultados usa una plantilla por brazo, declarada de antemano.** `[LEÍDO n=4]` `31526` declara una plantilla de 7 bullets y la aplica verbatim cinco veces. Declarar la plantilla antes de aplicarla N veces es lo que hace legibles 20–45 páginas de resultados.

- **Una sección de síntesis al cierre es el patrón InCo para antecedentes.** `[LEÍDO]` `20253` §4.5 "Resumen" = tabla resumen (Autores / Año / Conceptos clave, filas en el orden en que las discutió) + un párrafo de gap. `46066` va más lejos y cierra **todos** sus capítulos con una §Síntesis.

- **Los anexos no cuentan contra la banda de páginas y ahí vive la reproducibilidad.** `[MEDIDO + LEÍDO]` prompts verbatim como listings numerados, el instrumento completo con su "Justificación de las preguntas", salidas crudas por sujeto con la rúbrica visiblemente aplicada, un diff entre versiones del artefacto, un manual de instalación con comandos copiables y una señal de éxito, y la versión superada de tu propio artefacto central para que la evolución sea auditable.

- **El paquete de replicación es cada vez más esperado.** `[LEÍDO]` Las tesis 2023+ publican datos (GitLab, Zenodo con DOI citado como referencia de primera clase). Las de 2016–17 no tienen nada, y la evidencia de `55112` hoy vive detrás de una URL `fing.edu.uy` muerta.

---

## 4. Reglas de estilo

### Objetivos

- **Objetivo general = UNA oración**, con el marco *"El objetivo general de este trabajo es/consiste en + INFINITIVO(s)"*. Coordinar dos o tres infinitivos y cerrar con una cláusula de propósito o validación. Ejemplo del corpus: *"Implementar y evaluar el modelo LQ-GNN…, creando una implementación que permita su reutilización y validando empíricamente su desempeño mediante experimentación controlada"* (`55372`).
- **Objetivos específicos = lista numerada de 3–5**, cada uno una oración, cada uno arrancando con **infinitivo en posición inicial**. Escaleras de verbos observadas: Extender / Analizar / Comparar / Explorar · Revisar y sintetizar / Comprender / Implementar / Entrenar y evaluar / Documentar · Desarrollar / Evaluar / Aplicar / Interpretar.
- **Nunca nominalizar** ("Exploración y desarrollo de…"): un objetivo nominalizado no se puede cerrar en las Conclusiones.
- **Cada objetivo específico necesita un instrumento de medición.** *"Comparar el rendimiento de X e Y…, usando el makespan como medida de la calidad de los resultados."* Un objetivo sin métrica nombrada es infalsificable.
- **Nunca "Conocer", "Estudiar" ni "Documentar el proceso"** como objetivo específico suelto. Son descripciones de actividad, no afirmaciones de conocimiento.
- **Enunciar el objetivo UNA vez y repetirlo verbatim** (sólo cambiando a pretérito) como primera oración de las Conclusiones. Dos tesis lo dejan derivar entre Resumen y Conclusiones y ambos análisis lo marcan como entregarle al tribunal un blanco móvil.

### Preguntas de investigación

- Interrogativas completas, con signos de pregunta, **etiquetas en inglés `RQ1:`/`RQ2:` aunque el texto esté en español** (estándar en SE empírica uruguaya), y con población y alcance nombrados dentro de la pregunta.
- Numeración `X.1` para un refinamiento de X, no para una quinta pregunta.
- Enunciarlas en la Introducción **y** re-anclarlas al inicio del capítulo de experimentación.
- Dos RQs es la norma de grado; cuatro es el máximo observado.

### Voz y registro

- **"Se" impersonal es la voz de la casa** y hay que sostenerla: *"se decidió"*, *"se implementó"*, *"se observó"*. Mayoría clara del corpus. **Presente** para lo que hace el documento (*"En este capítulo se presentan…"*, *"La Figura 6.2 muestra…"*), **pretérito** para lo que hiciste.
- Si usás **primera persona plural**, reservala para exactamente tres funciones y decilo una vez: definiciones estipulativas, elecciones experimentales deliberadas, y afirmaciones interpretativas (*"creemos que"*, *"nuestros resultados sugieren"*).
- **Primera persona singular, en cuarentena**: un solo párrafo de reflexión o autocrítica. Y nunca nombrarte en tercera persona — una tesis escribe su propio apellido en tercera persona dos páginas antes de *"me siento considerablemente más preparada"*.
- **Evitar la pasiva antepuesta**: *"Se realizaron comparaciones"* mejor que *"Fueron realizadas comparaciones"*.
- **Glosar todo término técnico en inglés en su primer uso** con el dispositivo fijo — término español, luego *"(del inglés X)"* o *"(X, por sus siglas en inglés)"* — y después mantener el término inglés en cursiva, sin alternar traducciones.
- **Cubrir cada hallazgo con alcance + verbo epistémico en la misma oración**: *"De acuerdo a estos resultados podemos afirmar que, **al menos para estos datasets**, las aristas **parecen** tener más peso…"*. Un modal, no una pila: *"se podría llegar a concluir"* son dos hedges de más.

### Figuras, tablas y citas

- Numerar por capítulo. Elegir una posición de epígrafe y sostenerla. El epígrafe es **una oración autocontenida** que restituye ejes, rangos, agregación y convención de lectura: *"Mejor valor global en negrita; segundo mejor subrayado"*, repetido en cada figura de resultados.
- **Anunciar cada flotante desde el texto ANTES de que aparezca**, en una oración que además dice la conclusión: *"La Figura 6.2 muestra los resultados para…"*. El corpus es casi perfecto en esto — una tesis tiene cero flotantes huérfanos.
- **Una sola palabra para tablas** — "Cuadro" o "Tabla" — en epígrafes **y** en referencias cruzadas. Dos tesis mezclan Cuadro/Tabla/tabla/Table para la misma clase de objeto.
- **Repetir el protocolo de corrida dentro del epígrafe**, no sólo en la prosa: *"Los números presentados corresponden a 10 ejecuciones"*.
- **Acreditar gráficos ajenos en el propio epígrafe**: *"Tomado de Gori et al. [14]"*, *"Adaptado de [14]"*. Y *"Fuente: <instrumento>"* cuando la figura grafica datos propios.
- **Citar con el nombre del autor incrustado en la oración** más el marcador — *"Ali et al. [8] propusieron…"* — en vez de números colgando. Numérico `[n]` y autor-año conviven en el corpus; elegí uno y no lo mezcles nunca.
- **Dejar que la densidad de citas caiga monotónicamente**: 2–5 marcadores/página en background, ~1–2 en la Introducción, <1 en los capítulos de contribución, ~0,2 en resultados, **cero** en las Conclusiones. `[NO VERIFICADO — no existe conteo por página ni por capítulo; es una impresión de lectura, no una medición]`
- **Porcentajes y decimales en dígitos, con coma decimal**; no deletrear cantidades de datos en palabras.

---

## 5. Movimientos retóricos

Cada uno con el slot que ocupa.

- **Apertura en embudo** (1–2 pp iniciales sin título): encuadre amplio → la disciplina → la tensión que hace existir el tema → **gancho local** (Uruguay, FIng, la línea de investigación) → el constructo en llano → dos oraciones de literatura → una oración nombrando el gap. Todo el tramo va citado.
- **Micro-ejemplo trabajado justo después de la dificultad abstracta**: problema abstracto → instancia de juguete → por qué es difícil. Una tesis pone dos oraciones inventadas entre comillas angulares; otra abre con *"Créame un mundo inspirado en Harry Potter"* desglosado en 5 bullets.
- **Taxonomía numerada del problema, y después mostrarla ocurriendo**: cinco modos de falla en negrita y numerados, y luego dos fallas reales cuyos post-mortems referencian los números.
- **Crítica del trabajo previo, con fuente**: nunca *"su enfoque falla"*; citar la limitación que **los propios autores** reportaron. Segunda forma aceptada: criticar por **familias** de enfoques, no paper por paper.
- **El cierre "valor para este proyecto"** al final de cada entrada de antecedentes: *"El valor del trabajo de X [n] para este proyecto de grado reside en…"*. Mantiene el capítulo descriptivo y justifica la presencia de cada cita. (Variar la redacción: una tesis la repite casi idéntica cuatro veces.)
- **Reclamo de gap modesto**: afirmar **escasez, no ausencia**. *"…no ha sido estudiado de manera extensiva y permite llegar a la conclusión de que existe lugar para contribuir, por ejemplo profundizando en…"*. Tres tesis afirman ausencia absoluta sin describir ninguna búsqueda y los tres análisis lo marcan.
- **La crítica-puente** dentro del background, entre dos técnicas: describir la técnica → nombrar su limitación residual → introducir la siguiente que la responde. Convierte un survey en un argumento.
- **Decisión de dos opciones con garantía**: enunciar la opción A, nombrar su desventaja concreta, y *"La otra opción que se presenta, y la que fue escogida finalmente en este trabajo tomando como referencia el trabajo de X…"*.
- **Restricción de recursos sin disculpas**: *"…debido a limitaciones de recursos y tiempos de entrenamiento altos"*, *"…por restricciones de presupuesto y de infraestructura"*. Lee como competencia, no como debilidad.
- **Narrativa del enfoque descartado**, como subsección de primera clase: documentar el método abandonado completo **y reportar sus resultados**. Es lo que hace que una tesis de grado se lea como investigación y no como reporte de build — y es barato de escribir desde un log de metodología.
- **Plantilla de análisis pre-declarada** justo antes de un recorrido de N ítems.
- **Advertencia de comparabilidad antes de la comparación**: *"La comparación con el trabajo original debe interpretarse con cautela"* + las fuentes concretas de no-equivalencia + *"no corresponde leer esta comparación como una equivalencia estricta punto a punto"*.
- **Sobrevivir a un mal resultado re-anclando en el objetivo declarado**: *"Que los resultados sean inferiores a los del paper no implica que la implementación haya fallado. El objetivo principal no fue superar cuantitativamente al trabajo original… sino implementar el modelo de forma fiel, funcional y reproducible."* Sólo funciona si el capítulo 1 declaró efectivamente ese objetivo.
- **Resultado negativo acotado** (Conclusiones): decir qué **no** licencia la evidencia, nombrar las condiciones bajo las que sí vale la conclusión, y generalizar exactamente un paso.
- **Auto-degradación del trabajo lateral**: *"La interfaz web cumple un rol instrumental… y no constituye el resultado principal del estudio"*. Degradalo vos antes de que lo haga el tribunal.
- **Veredicto objetivo por objetivo** al abrir las Conclusiones, recorriendo los específicos en el orden del cap. 1, con veredictos respaldados — incluyendo parciales honestos: *"Este objetivo se cumplió parcialmente, logrando éxito completo en las validaciones de conectividad pero mostrando áreas de mejora en…"*.
- **Autocrítica como confesión de proceso, no como autodesprecio**: nombrar una falla específica y lo que costó. *"La integración con MongoDB la implementamos relativamente tarde… De haberla implementado desde las etapas iniciales, habríamos podido analizar más sistemáticamente la evolución del sistema."*
- **Divulgación del recorte de alcance con evidencia, al inicio del capítulo de ejecución** (no en las Conclusiones): evidencia primero (horas registradas, estimado-vs-real), después el contraargumento reconocido, después la decisión.
- **Trabajo futuro como mecanismo + bloqueante, no como lista de deseos**: cada ítem nombra un mecanismo concreto, el resultado específico que lo motiva, y la restricción que lo bloqueó.

---

## 6. Anti-patrones

Fallas reales del corpus. Cada una es una casilla de revisión.

**De cumplimiento**
- **Sin "Gestión del proyecto" — 12/12.** Ni una tiene cronograma planificado-vs-real, contabilidad de esfuerzo, registro de riesgos ni división del trabajo.
- **Sin "Autocrítica" — 11/12.** Sólo una tiene el título literal. Cuidado: una §Reflexión de crecimiento personal **no es** autocrítica.
- **Sin amenazas a la validez — 11/12.** Sólo `56087` usa una taxonomía (Wohlin: constructo / interna / externa / confiabilidad) con un *"Para mitigar estas amenazas, …"* por categoría. En seis tesis las palabras "validez" y "amenaza" no aparecen nunca en sentido metodológico.
- **Sin manual de usuario — 12/12**, con cinco tesis que sí entregan software.

**De honestidad metodológica**
- **Limitaciones escondidas dentro de "Trabajo futuro".** Nombrá la amenaza *como amenaza* primero, y recién después ofrecé el trabajo que la resolvería.
- **Amenazas varadas en el capítulo equivocado.** La amenaza más grave de una tesis —que su corpus es de dominio público y probablemente esté en los datos de entrenamiento del modelo, lo que invalidaría toda la evaluación— es un párrafo treinta páginas antes de los resultados.
- **Medias sin dispersión sosteniendo efectos chicos.** Promediar 10 instancias, no reportar varianza ni test, y describir el hallazgo como *"una leve mejora"*. Otra reporta todos sus números de cabecera de **una sola corrida con una sola semilla** y luego compara 10,85 % contra 10,77 %. **Ninguna de las 12 corre un test de significación sobre su comparación principal.**
- **Selección de factores post-hoc sobre los datos de evaluación, narrada pero no señalada.**
- **Diseño confundido reportado como limpio.** Ocho participantes repartidos en tres factores binarios = una persona por celda, y se escribe que eso *"permitió evaluar el impacto de tres factores"*.
- **El autor evalúa su propio método.** Una tesis usa como anotadores a la tutora y al propio estudiante, y la concordancia del juez automático es marcadamente mayor con el estudiante (0,587) que con la tutora independiente (0,282). Reportado con honestidad, nunca nombrado como amenaza.
- **Evaluadores independientes sin estadístico de acuerdo.** El estándar a igualar es kappa contra una escala de interpretación declarada de antemano.
- **Gap afirmado en una sola oración sin respaldo**, sin bases de datos, sin cadenas de búsqueda, sin fechas, sin criterios de inclusión.

**De oficio**
- **Desiertos de citas en los capítulos propios.** Veinte páginas de contribución central con **cero** citas, presentando un diseño metodológico conocido como si fuera invención propia.
- **Figuras de resultados sin números debajo.** Una tesis entrega 12 figuras de resultados y **cero tablas de resultados**: sus hallazgos son literalmente inverificables desde el documento. La falla inversa también existe: capítulos con 7–8 tablas y cero gráficos para diseños multifactor.
- **Bibliografías infladas o huecas.** 7 de 24 entradas son URLs de documentación de vendors; una respuesta de StackExchange es la autoridad citada para una decisión arquitectónica central. Otra tiene 10 de 22 entradas como URLs pelados.
- **La evidencia primaria no está en el documento.** 38 estudios primarios que existen sólo como filas de una tabla ("Estudio 8", "E13"), nunca en la bibliografía, con las planillas detrás de una URL hoy muerta.
- **Auto-duplicación masiva.** Una tesis repite la misma cifra experimental completa en el Resumen, §5.2, §6.2 y §7.1. Otra repite su oración de apertura en cuatro lugares.
- **Depositar sin una pasada de compilar-y-leer.** Una tesis se deposita con cuatro referencias cruzadas `(Tabla ??)` sin resolver —incluida la del párrafo que reporta los números de baseline— más una errata tipeada seis veces **dentro de un prompt que se envió al modelo en cada corrida experimental**. Otra dice *"El documento dispone de cinco capítulos"* cuando tiene seis.
- **Bloat de background.** 27 de 57 páginas de cuerpo (47 %) en background contra 9 páginas (16 %) de aporte propio.
- **Bloat de alcance en el background**: una sección que recibe background, implementación y espacio de UI, y que nunca se evalúa en resultados ni se reclama en los aportes.
- **Una hipótesis declarada y nunca respondida.**

---

## 7. Preguntas para el tutor humano

El corpus no puede responderlas. Son para el asesor humano, no para inferir.

1. **¿El tribunal hace cumplir las 40–80 páginas?** 3/10 se pasan (97, 100, 110) sin consecuencia visible. La respuesta define si el recorte del cap. 3 es de 4 o de 12 páginas.
2. **¿"Estado del arte" como capítulo propio es seguro?** Sólo 1/12 lo hace `[n=1]`. La alternativa es una §2.x dentro del Marco Teórico; la diferencia son ~5 páginas de overhead.
3. **¿Espera una sección de amenazas a la validez, y en qué taxonomía?** Una sola tesis la tiene, y es justamente la suya (`56087`, Wohlin). ¿Es expectativa de la línea o iniciativa de ese equipo?
4. **¿Cómo se lee "gestión del proyecto, si aplica" en la práctica?** 12/12 la omiten. Con el log de metodología ya escrito, incluirla es casi gratis.
5. **¿Aplica el manual de usuario acá?** Esta tesis produce un harness experimental, no un producto. Propuesta: satisfacerlo con un anexo de uso/replicación del harness.
6. **¿El resumen va sólo en español, o también en inglés?** 0/12 tienen abstract en inglés y la guía no lo pide, pero el corpus abarca 2016–2026.
7. **¿Hace falta un estadístico de acuerdo entre evaluadores?** Si la rúbrica de conformidad la aplica una sola persona, esto pasa a ser una entrada de amenazas a la validez en vez de un estadístico.
8. **¿Cuántas corridas y con qué tratamiento estadístico?** El corpus no ofrece un modelo usable: ninguna de las 12 corre un test de significación sobre su comparación principal. Esto hay que zanjarlo con el tutor, no inferirlo.
