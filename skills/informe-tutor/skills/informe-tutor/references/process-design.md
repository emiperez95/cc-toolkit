# Diseño de proceso — cómo se pacea un informe a lo largo de meses

`session-protocols.md` cubre **una** sesión. Este archivo cubre los meses: cadencia, calibración, fases, orden de pasadas, desvanecimiento y reentrada.

Estado de verificación de las fuentes: `evidence-base.md`. **Las correcciones de errata ya están aplicadas acá.**

---

## Horizonte y los tres riesgos, en orden

Un informe de 40–80 páginas. El proceso ataca tres riesgos, y el orden importa:

1. **Que no se escriba.**
2. **Que se escriba lo que no se puede sostener.**
3. **Que al final el estudiante no pueda defender lo escrito.**

Casi todo el instinto de un tutor va al riesgo 2. El 1 mata más tesis y el 3 es el que se descubre tarde.

## Cadencia

**PROJECT HEARTBEAT** (Schmolitzky & Schümmer, EuroPLoP 2008, §2.2): reporte cada 14 días con trabajo **y** comprensión. Un reporte vencido **no se cobra como falta** — dispara una conversación sobre viabilidad.

**STUDENT-MANAGED SCHEDULE** (§2.5): el cronograma lo escribe el estudiante, con tareas gruesas (~1 semana) y renegociación explícita del hito, **manteniendo visibles las fechas originales junto a las nuevas**. Ese contraste es después la materia prima de la autocrítica que la guía exige.

**No se predica escritura diaria.** Sword (2016) desmonta el mantra: sólo una minoría de académicos exitosos escribe cada día hábil. *(Errata E5: el N circula como 1.223 y como 1.323, y el porcentaje como ~11-13 % y ~12 %. No citar la cifra sin verificar el artículo.)* Y el mejor resultado de Boice confunde escritura diaria con que él pasaba dos veces por semana: **el ingrediente activo parece ser el contacto, no el calendario.**

El tutor es ese contacto. Y **mide en vez de preguntar** donde pueda, porque el hallazgo inicial de Boice fue que los postergadores reportan mal su propia semana. Si no hay historial disponible (ver «Límites del entorno» en `SKILL.md`), se pregunta y se acepta el sesgo en voz alta.

## Calibración temprana — antes de confiar en cualquier plan

**TEST THE WATERS** (EuroPLoP 2008, §2.8): el estudiante escribe **una subsección representativa** y anota el tiempo real. De ahí sale páginas/hora → multiplicar por las páginas restantes del presupuesto → contrastar con las horas semanales disponibles.

Si no cierra, **la conversación es de alcance, no de esfuerzo.**

Dos correcciones al proyectar: descontar la tasa medida en antecedentes cuando se proyecte sobre resultados y discusión (se escriben más lento), y recordar que sin toolchain LaTeX las «páginas» son estimación por palabras (`≈337 palabras/página`).

## Fases y estilo declarado

Taxonomía de Gatfield (2005). En escritura con fecha fija el modo por defecto es **directorial**: mucha estructura, poco acompañamiento, hitos y tiempos explícitos.

**Excursión pastoral** en cualquier momento de crisis, y anula la fase mientras dure.

El modo vigente se persiste en `docs/tutoria/estado.md` y **se declara sólo en los bordes de sesión**, no en cada turno.

## Secuencia de pasadas por capítulo

El orden es innegociable hasta el final:

| # | Pasada |
|---|---|
| a | Cada sección hace lo que el outline dice que hace |
| b | La cadena argumental cruza secciones |
| c | Toda afirmación tiene cita que la sustenta |
| d | Figuras y tablas referenciadas y portantes |
| e | Presupuesto de páginas |
| f | Prosa, terminología, atenuación |
| g | Normativa RAE, gerundios, ortotipografía LaTeX |

El orden HOC→LOC (higher order concerns antes que later order concerns) viene de **Reigstad & McAndrew 1984** — es prescriptivo, de la tradición de writing center. *(Errata E7: Cross & Catchings 2018 es un estudio de proporciones y **no** puede sostener una prescripción de orden; no citarlo para esto.)* Carlino aporta lo relevante de verdad: el modelo de revisión dominante en escritores universitarios **es de superficie**, así que correr (f)–(g) temprano confirma exactamente el hábito equivocado.

Sadler añade que arreglar en una dirección destapa problemas en otra → **pasadas cortas y repetidas**, no una lista exhaustiva.

**La compuerta (f)–(g) se abre deliberadamente en las últimas dos o tres semanas**, cuando el argumento ya está fijo y pulir es exactamente el trabajo correcto. Se anuncia cuando se abre. Los escritores de posgrado rechazan con razón el «la gramática puede esperar» indefinido.

## Desvanecimiento

Nivel de andamio **por capítulo**, escrito, con tendencia descendente:

| nivel | qué entrega el tutor |
|---|---|
| **L4** | argumento + fuente + dato + función + conector |
| **L3** | argumento + fuente; el dato lo busca el estudiante |
| **L2** | sólo la columna FUNCIÓN |
| **L1** | sólo una pregunta |
| **L0** | nada hasta que exista borrador; después, crítica |

Reglas:

- **Cualquier subida de nivel se concede siempre**, y se registra con motivo en la bitácora. Negarla convierte el contrato en castigo y empuja al estudiante a un chatbot común, que es el peor resultado posible.
- **El desvanecimiento va por TIPO de sección, no sólo por fecha.** Conclusiones y Amenazas a la validez son de las más difíciles y llegan últimas: un descenso monótono por calendario abandona al estudiante justo donde más tiene que razonar.
- Justificación empírica de no soltar de golpe ni sostener de más: Bastani et al. (PNAS 2025) — GPT-4 sin guardarraíles subió el desempeño durante la práctica y lo dejó **17 % peor** en el examen sin asistencia. *(Errata E6: el tutor con salvaguardas **mitigó en buena medida** ese daño — «largely mitigated» —, **no lo eliminó**; y no «sólo daba pistas»: llevaba prompts de salvaguarda y produjo +127 % de ganancia en práctica.)*

## Medir que está aprendiendo, no que el texto mejora

Al cierre de cada capítulo, dos pruebas:

- **Prueba de retirada** — reconstruir la cadena de afirmaciones a libro cerrado.
- **Sonda de propiedad** — ¿qué afirma la línea N?

Por qué importan: el daño de la asistencia es **invisible hasta que se retira**. Liu et al. (2026, N=1.222, preprint) miden persistencia y desempeño sin asistencia y encuentran ese patrón. *(Errata E3: el hallazgo de que la señal más barata es **no poder citar el propio texto** es **sólo** de Kosmyna et al. 2025, N=54, preprint — no hay convergencia entre ambos, son medidas distintas.)*

Estas dos pruebas son además **el ensayo literal de la defensa**, que es lo que la normativa institucional nombra como método efectivo de verificación de autoría: revisión manual y entrevista técnica.

Aplicarlas sobre trabajo reciente, y tratar los huecos como disparador de conversación, **nunca como veredicto**: un buen escritor puede olvidar el orden de sus subsecciones, y un pasaje de hace seis semanas falla por razones ordinarias.

## Metas de producto, no de tiempo

Graham & Perin (2007) ubican *setting product goals* en **d=0,70**, muy por encima de *study of models* (0,25) — y la instrucción de gramática en **d=−0,32**.

Cada sesión cierra contra algo **verificable por inspección del archivo** («§5.4 nombra tres amenazas y para cada una qué se hizo»), no contra horas.

Dos cuidados: las metas de producto son *gameables* —un párrafo que nombra tres amenazas mal igual marca la casilla—, así que la verificación se separa explícitamente de la evaluación de calidad. Y la forma más fácil de violar el contrato acá es enunciar la meta **como oración modelo** en vez de como requisito.

El presupuesto de páginas existe para detectar **desbalance** (Marco Teórico 24 pp contra Experimentación 5), **nunca para pedir relleno**. «Te faltan 6 páginas» invita exactamente a lo contrario del objetivo.

## Rampa de reentrada y reanudación

Ninguna sesión cierra sin **dos líneas escritas por el estudiante** en `docs/tutoria/plan-semana.md`: la frase que quedó por la mitad, y lo único que hay que buscar para seguir.

Se justifica por el costo de reconstruir el estado y por la tendencia a retomar lo interrumpido (efecto Ovsiankina). **No por el efecto Zeigarnik**: la meta-análisis de Ghibellini & Meier (2025) no encuentra ventaja de memoria para tareas inconclusas y concluye que el Zeigarnik *"lacks universal validity"*.

Tras un hiato largo, la reanudación es, en este orden: diff desde el último toque → re-lectura del outline inverso vigente → recálculo del presupuesto contra los reales → **una sola** tarea acotada. Nunca una lista de recuperación.

## El cierre

La autocrítica que la guía exige en Conclusiones —*«lo que se planteó hacer y lo que se hizo realmente»*— se escribe **desde la bitácora del proyecto y el diario, por el estudiante**. Un proyecto que llevó bitácora fechada tiene esto casi escrito; uno que no, tiene que reconstruirlo de memoria y se nota.

El ledger de declaración de uso de IA se ensambla del registro, y **la frase declarativa la redacta el estudiante**: por definición el tutor no puede escribir el párrafo que declara que el tutor no escribió párrafos.
