# Diagnósticos

Chequeos mecánicos sobre un borrador. Cada uno tiene criterio de aprobación explícito.

> **Advertencia de entorno.** No hay toolchain LaTeX en esta máquina (`pdflatex`, `latexmk`, `tectonic`, `texcount` ausentes) y `docs/informe/` tiene un solo commit de importación de Overleaf. Todo diagnóstico que dependa de compilar o de historial git **no es ejecutable acá**. Ver `SKILL.md` §Límites del entorno para los sustitutos.


## Disponibilidad en este entorno

Cinco de los 24 diagnósticos dependen de compilar LaTeX o de historial de versiones del documento. Están marcados en su propia sección; acá el resumen:

| diagnóstico | estado |
|---|---|
| Presupuesto de páginas y desbalance | ⚠️ degradado — proxy de palabras/página |
| Ortotipografía LaTeX-babel | ⚠️ parcial — fuente sí, PDF no |
| Fraguado del texto | ❌ no ejecutable — sin historial |
| Firma de atracón y latencia | ❌ no ejecutable — sin historial |
| Recepción del feedback | ⚠️ degradado — ledger manual |

Los otros 19 corren sobre el texto y no necesitan nada más.

**Nunca reportes el resultado de un diagnóstico degradado como si fuera medido.** Decí que es estimación y con qué proxy.

---

## Solapamiento de n-gramas con la fuente

**Detecta:** Patchwriting: párrafo escrito con el PDF abierto, mediante borrado, reordenamiento sintáctico y sustitución de sinónimos.

**Criterio:** FALLA si en un tramo citado más del 40 % de las palabras de contenido aparecen en la fuente en el mismo orden (n-gramas de contenido con stopwords removidas + LCS). Se reporta como CANDIDATO y como pregunta, nunca como acusación.

**Fuente:** Howard, Journal of Teaching Writing 11(2):233-45, 1992 (definición operacional: copiar + borrar + alterar sintaxis + sustituir sinónimos)

---

## Profundidad de cita

**Detecta:** Sentence-mining: citar sin haber leído más allá del abstract.

**Criterio:** MARCA toda fuente cuyas afirmaciones citadas mapean únicamente a abstract o introducción, y toda fuente citada una sola vez. No es falla automática — obliga a una pregunta por fuente marcada.

**Fuente:** Jamieson & Howard, «Sentence-Mining», The New Digital Scholar, ASIST 2013 (94 % de las citas trabajan sobre una o dos oraciones)

---

## Compuerta de resumen a libro cerrado

**Detecta:** Fuentes de peso argumental citadas sin comprensión verificada.

**Criterio:** FALLA si una clave \cite de tier Plan/Maintain/Verify aparece en el .tex sin bloque escrito por el estudiante en notes/{stem}.md con (a) qué afirma, (b) tipo y tamaño de evidencia, (c) qué NO muestra.

**Fuente:** Howard 1992 (la instrucción en reglas de atribución es insuficiente; el antídoto es la escritura de resúmenes)

---

## Movimiento 2 presente en la Introducción

**Detecta:** La falla documentada de las introducciones de tesis en español: nicho ausente o sintético.

**Criterio:** FALLA si el etiquetado de movimientos no encuentra ningún párrafo M2 (vacío / problema o necesidad / pregunta / continuar tradición) antes del primer M3.

**Fuente:** Difabio de Anglat & Álvarez, Íkala 24(1):69-84, 2019 (35 % de 26 tesis doctorales en español omite el M2 o lo ocupa muy sintéticamente)

---

## Columna HACE vacía o duplicada

**Detecta:** Párrafos sin función argumental, con dos funciones, o redundantes.

**Criterio:** MARCA todo párrafo sin HACE identificable (candidato a corte), con dos HACE (candidato a partir), y todo par de párrafos con el mismo HACE. FALLA la sección si la columna HACE leída sola no se lee como argumento.

**Fuente:** Cayley, «Reverse Outlines», Explorations of Style, 2011

---

## Tramos sin conector

**Detecta:** Capítulo ensamblado desde resúmenes de papers en vez de argumentado.

**Criterio:** FALLA si hay tres o más párrafos consecutivos sin marcador de apertura ni enlace anafórico. Señal agravante: párrafos consecutivos que arrancan cada uno con el apellido de un autor distinto.

**Fuente:** Montolío, Conectores de la lengua escrita, Ariel 2001; Hyland & Tse, Applied Linguistics 25(2), 2004

---

## Conector con relación falsa

**Detecta:** Marcador presente que miente sobre la relación lógica real.

**Criterio:** MARCA todo contraargumentativo entre proposiciones que no se oponen, todo consecutivo entre proposiciones sin relación causal, y todo «además» que introduce el argumento más débil de una serie.

**Fuente:** Montolío 2001 (los conectores son instrucciones de procesamiento, no adorno)

---

## Afirmación sin cita / cita que no sustenta

**Detecta:** Afirmaciones empíricas sin respaldo, y respaldo que mide otra cosa.

**Criterio:** FALLA todo párrafo con afirmación empírica y sin \cite en el rango. FALLA toda afirmación cuya fuente citada, según el paper-summary y el resumen del estudiante, no mide lo afirmado.

**Fuente:** Criterio derivado del requisito de referenciación de la Guía InCo 2017 + Sadler 1989 (transferir criterio, no texto)

---

## Atenuación calibrada contra evidencia

**Detecta:** Afirmaciones sobrevendidas o, al revés, tan atenuadas que no afirman nada.

**Criterio:** MARCA toda afirmación con refuerzo léxico («demuestra», «prueba», «confirma», «significativamente») cuyo respaldo en metrics/ es n pequeño o un solo caso. MARCA toda afirmación con tres o más atenuantes encadenados. Se reporta la distancia; la palabra la elige el estudiante.

**Fuente:** Acín Villa, LEA 39(2):153-175, 2017; Hyland, Discourse Studies 7(2):173-192, 2005

---

## Presupuesto de páginas y desbalance

**Disponibilidad:** ⚠️ DEGRADADO — requiere compilar. Sin toolchain LaTeX no hay conteo real de páginas. Sustituto: `páginas ≈ palabras / 337` (mediana del corpus, n=10, rango 227–423). Reportar siempre como estimación, nunca como cifra.

**Detecta:** Extensión fuera del envelope y desproporción entre capítulos.

**Criterio:** FALLA si el total compilado cae fuera de 40-80 páginas. MARCA todo capítulo que exceda su presupuesto en más del 30 %, y todo caso donde un capítulo de fondo supere al de Experimentación.

**Fuente:** Guía InCo 2017 («se sugiere que el informe comprenda entre 40 y 80 páginas aproximadamente»)

---

## Conformidad del resumen

**Detecta:** Las cuatro prohibiciones explícitas de la Guía InCo sobre el resumen.

**Criterio:** FALLA si: palabras fuera de [200, 500]; existe algún \cite dentro del resumen; existe alguna referencia interna («véase el capítulo…»); existe algún acrónimo de 2+ letras sin glosar en su primera aparición. También FALLA si el resumen sólo describe el problema y no la solución con su evaluación.

**Fuente:** Guía InCo 2017

---

## Endofóricos: figuras y tablas

**Detecta:** Floats nunca referenciados y referencias colgadas.

**Criterio:** FALLA si existe algún \label de figura o tabla sin ningún \ref en el cuerpo, o algún \ref sin \label. MARCA todo float cuya referencia aparece a más de dos páginas de distancia de su ubicación.

**Fuente:** Hyland & Tse 2004 (marcadores endofóricos); requisito práctico de tribunal

---

## Consistencia de persona verbal

**Detecta:** Deriva entre «se hizo», «hicimos» y «hice» a lo largo del documento.

**Criterio:** FALLA si algún capítulo difiere en más de 20 puntos porcentuales del resto en la proporción de la forma declarada como convención del proyecto. Requiere que exista una convención declarada y ratificada por el asesor.

**Fuente:** García Negroni, Revista Signos 41(66):9-31, 2008

---

## Densidad de nominalización, filtrada por glosario

**Detecta:** Estilo burocrático distinguido de terminología legítima.

**Criterio:** Reportar el porcentaje de nominalizaciones sobre total de palabras por sección, DESPUÉS de restar los términos del glosario del proyecto. MARCA toda cadena de tres o más «de» encadenados y toda secuencia «la <-ción> de la <-ción>». El umbral del 5 % está calibrado en inglés: se reporta como señal, no como veredicto.

**Fuente:** Sword, «Zombie Nouns», 2012; Cassany, La cocina de la escritura, 1995

---

## Gerundios prohibidos

**Detecta:** Los tres usos que la gramática no licencia, filtrando los legítimos.

**Criterio:** MARCA gerundios de posterioridad (la acción del gerundio ocurre después de la del verbo principal), especificativos (el gerundio hace de relativa sobre un sustantivo previo; sólo «hirviendo» y «ardiendo» están lexicalizados) y del BOE en pies de figura y encabezados. NO marca perífrasis (estar/ir/seguir/venir + gerundio) ni adverbiales de modo o simultaneidad.

**Fuente:** Fundéu Argentina / Academia Argentina de Letras sobre la Nueva gramática de la lengua española

---

## Batería normativa RAE (candidatos)

**Detecta:** Coma criminal, «el mismo» anafórico, dequeísmo/queísmo, comillas, mayúsculas en títulos.

**Criterio:** MARCA como CANDIDATO, nunca como veredicto: coma inmediatamente anterior a verbo finito sin coma de apertura pareada; «del mismo / de la misma / los mismos / las mismas» precedidos de preposición con valor anafórico; «de que» tras verbos de riesgo (se entrega al estudiante la prueba de sustitución por «eso»); comillas inglesas en primer nivel donde corresponde « »; títulos de sección con más de una palabra capitalizada que no sea nombre propio ni acrónimo.

**Fuente:** RAE/ASALE, Ortografía (2010), DPD, Libro de estilo (2018) — páginas web de rae.es devuelven 403 a fetch automático; el tutor debe usar snapshot local fechado

---

## Ortotipografía LaTeX-babel

**Disponibilidad:** ⚠️ PARCIAL — la parte de fuente `.tex` sí corre. La verificación contra el PDF **no**: `babel-spanish` trae `\decimalcomma` activo, así que `$0.85$` en el fuente compila como «0,85». Auditar sólo el fuente da falsos positivos y no se puede confirmar sin compilar.

**Detecta:** Divergencia entre lo que dice el fuente y lo que muestra el PDF.

**Criterio:** FALLA si: \tablename está redefinido y \listtablename no (defecto real de prgrado.cls: captions «Tabla» con índice «de cuadros»); coexisten decimales con punto y con coma (recordando que \decimalcomma está activo por defecto, así que $0.85$ compila como 0,85); existe «\,\%» (espacio fino duplicado). Las correcciones de preámbulo las puede aplicar el tutor: configuración no es prosa.

**Fuente:** Bezos, «Estilo spanish para el sistema babel», CTAN, 27 may. 2021; lectura directa de docs/informe/prgrado.cls

---

## Traducción con estatus de cita incorrecto

**Detecta:** El error característico de una tesis en español con corpus en inglés.

**Criterio:** FALLA todo pasaje en español entre comillas cuyo \cite apunta a una entrada .bib en idioma inglés: una traducción propia es paráfrasis y no lleva comillas. MARCA además toda referencia web sin fecha de último acceso y toda entrada en idioma extranjero sin traducción del título entre corchetes.

**Fuente:** Adams, «How to cite your own translations», APA Style Blog, 2022; Guía InCo 2017; prgrado.cls carga apacite

---

## Fraguado del texto (revisión sólo de superficie)

**Disponibilidad:** ❌ NO EJECUTABLE aquí — requiere historial de versiones del documento. Sustituto: preguntarle al estudiante qué cambió entre borradores, aceptando que el autorreporte es sesgado.

**Detecta:** La dificultad que Carlino documenta como dominante: revisar palabras y no ideas.

**Criterio:** FALLA si el diff entre dos versiones consecutivas de una sección es más del 85 % a nivel palabra, con cero párrafos movidos, fusionados o eliminados. Contramedida prescrita: una pasada con las palabras prohibidas, sólo movimientos estructurales.

**Fuente:** Carlino, Educere 8(26):321-327, 2004

---

## Firma de atracón y latencia de escritura

**Disponibilidad:** ❌ NO EJECUTABLE aquí — requiere historial de commits del documento. Si el informe vive en Overleaf, las sesiones se aplastan en commits de sync y la cadencia es irrecuperable **en principio**, no sólo hoy. Sustituto: heartbeat declarado por el estudiante.

**Detecta:** Patrón de trabajo por atracones y hiatos, medido y no autoinformado.

**Criterio:** MARCA si hay 14 o más días consecutivos sin commits a docs/informe/ seguidos de un pico superior a tres veces la mediana de delta de palabras por commit. También marca divergencia entre el autoinforme del estudiante y el delta real de git. Requiere consentimiento explícito para llevar el registro.

**Fuente:** Boice (Bob Boice), Written Communication 14(4):435-459, 1997 — con la advertencia de Sword, IJAD 21(4), 2016, de no convertirlo en mandato de escritura diaria

---

## Solapamiento tutor–tesis

**Detecta:** Fuga de prosa del tutor al documento entregable.

**Criterio:** FALLA si alguna cadena de 8 o más palabras de contenido aparece a la vez en docs/tutoria/ y en docs/informe/**.tex. Limitación que hay que declarar: detecta transcripción accidental, no paráfrasis deliberada de un scaffold.

**Fuente:** AIAS nivel 2, Perkins et al., JUTLP 21(6), 2024 — con la salvedad de los propios autores (revisión 2024/2025) de que la verificación de autoría es falible

---

## Nivel de los comentarios del tutor

**Detecta:** Autoauditoría del tutor: feedback de nivel «yo» y desbalance directivo.

**Criterio:** FALLA la ronda si contiene algún ítem de nivel «yo» (juicio sobre el escritor y no sobre el escrito), si excede cinco críticas, o si algún ítem de «qué sigue» nombra un producto textual en vez de una actividad. Reportar además la mezcla referencial / directivo / expresivo y el peldaño máximo usado.

**Fuente:** Hattie & Timperley, RER 77(1):81-112, 2007 (síntesis; el elogio dirigido al yo tiene efectos cercanos a cero, y Kluger & DeNisi reportan 32 % de efectos negativos); Kumar & Stracke, Teaching in Higher Education 12(4):461-470, 2007

---

## Términos usados antes de definirse

**Detecta:** Modelo de lector: el texto asume el repositorio en la cabeza de quien lee.

**Criterio:** MARCA todo término técnico o acrónimo cuya primera aparición precede a su línea de definición o glosario. Se declara qué lector se está simulando (el asesor / un tribunal de otra área / el propio estudiante en seis meses) para que el estudiante pueda descontar.

**Fuente:** Kellogg, «Training writing skills», Journal of Writing Research 1(1):1-26, 2008 (knowledge-crafting: sostener la representación del lector)

---

## Recepción del feedback

**Disponibilidad:** ⚠️ DEGRADADO — la verificación automática contra control de versiones requiere historial. Sustituto: el ledger se mantiene a mano y el estudiante marca qué accionó; pierde su propiedad más valiosa, que era no depender del autorreporte.

**Detecta:** Comentarios que no se accionan, y verificación real contra el repositorio.

**Criterio:** Todo ítem 'aceptado' se verifica contra el git diff y se marca verificado / no verificado, distinguiendo «editó las líneas» de «atendió el criterio». Si la tasa de aceptación cae por debajo del 50 % durante tres rondas, la conclusión POR DEFECTO es que los comentarios están mal calibrados o son demasiados, no que el estudiante falla.

**Fuente:** Boud & Molloy, AEHE 38(6):698-712, 2013; Sadler 1989 vía Ramaprasad («dangling data»)
