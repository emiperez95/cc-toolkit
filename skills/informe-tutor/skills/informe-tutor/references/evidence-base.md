# Base de evidencia — estado de verificación y errata

Las técnicas de este skill salieron de un relevamiento de 7 ángulos (102 técnicas) donde **cada fuente pasó por un auditor independiente** que intentó refutar su existencia y su atribución. Después, un segundo auditor adversarial atacó las afirmaciones cuantitativas.

Este archivo registra lo que sobrevivió, lo que se corrigió y lo que sigue sin verificar.

## Regla de uso

**Nunca cites una cifra de este skill sin mirar acá primero.** Este repositorio ya detectó trece papers alucinados en una pasada anterior; la disciplina no es opcional.

Para verificar cualquier fuente nueva, o resolver un localizador dudoso, usá el skill **`paper-hunt`** — resuelve DOI / arXiv / DBLP y prueba existencia antes de que algo entre a una bibliografía. Este skill **no** duplica esa capacidad: la delega.

---

## Lo que salió limpio

**No se encontró ninguna cita fabricada.** El auditor resolvió los cinco IDs de arXiv (`2604.04721`, `2604.25346`, `2506.08872`, `2412.09029`, `2509.16128`) con títulos coincidentes, y corrió **controles con IDs falsos** (`2604.99999`) confirmando que arXiv devuelve 404 para IDs inexistentes — o sea que las resoluciones positivas significan algo. Los nueve DOIs probados resuelven con venue, volumen y páginas coincidentes.

Citas textuales verificadas como exactas: Jamieson & Howard (2019) sobre ghostwriting vs patchwriting; Ghibellini & Meier (2025) *"lacks universal validity"*; North (1984) *"better writers, not better writing"*.

---

## Errata — corregir antes de citar

| # | Afirmación como se generó | Corrección | Gravedad |
|---|---|---|---|
| E1 | Los autores de la AIAS *"abandonaron"* la línea de verificación de autoría por ser *"falible y eludible"* e *"inequitativa"*, con comillas | **No respaldado.** El abstract de arXiv:2412.09029 dice que la revisión *mantiene* los cinco niveles y describe los cambios como guía visual y paleta neutra. La justificación entrecomillada no aparece ahí. **Alta** — anclaba una red line y la concesión "no es una prueba" |
| E2 | Kluger & DeNisi: *"32 % de efectos negativos"* | La cifra canónica de Kluger & DeNisi (1996) es **~38 %** (más de un tercio). Ninguna fuente da 32 % | Alta |
| E3 | Liu et al. y Kosmyna *"coinciden"* en que la señal más barata es no poder citar el propio texto | **Convergencia fabricada.** Liu et al. (N=1.222, exacto) mide persistencia y desempeño sin asistencia, en razonamiento matemático y comprensión lectora — no dice nada sobre citar el propio texto. Ese hallazgo es **sólo de Kosmyna** (N=54, preprint) | Alta |
| E4 | Shamoon & Burns (1995) *"muestran"* que el no-directivismo puro se lee como evasión | Es un **ensayo argumentativo**, no un estudio controlado. El propio protocolo lo concede en su sección de descartes — contradicción interna | Media |
| E5 | Sword (2016): 1.323 encuestados, ~12 % | Inconsistente consigo mismo (1.223 / ~11–13 % en otra sección). El paper existe (IJAD 2016); **N sin resolver** | Media |
| E6 | Bastani et al.: el tutor *"eliminó el daño"* | El paper dice *"largely mitigated"*. Además "un tutor que sólo daba pistas" tergiversa a GPT Tutor, que tenía prompts de salvaguarda y produjo **+127 %** de ganancia en práctica. La reducción del 17 % y los ~1.000 estudiantes sí están verificados (DOI 10.1073/pnas.2422633122) | Media |
| E7 | Cross & Catchings *"sostiene el orden HOC→LOC"* | Es un estudio de **proporciones** (qué discuten los tutores según duración de sesión). No puede sostener una prescripción de orden. DOI y paginación verificados (WLN 43(3):18-25); las cifras internas (657 comentarios, 91 % IRR, 60,7 %–29,7 %) **no se pudieron verificar** — el PDF de WLN devuelve 403/404 | Media |

### Sin verificar — tratar como hipótesis

- Citation Project: *"52 % de los trabajos"* con patchwriting. **El 94 %** (trabajo hecho sobre una o dos oraciones por cita) sí está bien atestiguado.
- Steel: perfeccionismo r̄ = −0,03 con k=24 / N=3.884 / IC; autoeficacia ρ = −0,46. El abstract confirma 691 correlaciones y la autoeficacia como predictor fuerte, pero **no** esos valores; la r comúnmente citada para autoeficacia es −0,38.
- Difabio 35 % / 31 %.
- Panadero *"19 estudios, n=2.305"*.
- CHI '26: *"30 expertos"* y el tope de 5 críticas / 3 elogios.
- Localizadores concretos: guidelines de Shute, capítulo de Murray, páginas internas de Elbow y de Sadler.

### Ambigüedad de versión

La AIAS fue revisada en 2024 y **los niveles se renombraron**. Decir "AIAS nivel 2" y después citar la redacción textual del nivel 2 de la versión 2024 es ambiguo. Si la escala se cita en el informe, hay que fijar versión y fecha de acceso.

---

## Fuentes centrales, con lo que efectivamente sostienen

**Autoría y no escribir por el estudiante**
- **North (1984)**, *The Idea of a Writing Center* — *"better writers, not better writing"*. Ensayo fundacional, no estudio.
- **Brooks (1991)**, *Minimalist Tutoring* — el estudiante debe ser el único agente activo sobre el papel. Ensayo de práctica.
- **Howard (1992)** — definición operativa de patchwriting: copiar y luego borrar palabras / alterar sintaxis / sustituir sinónimos. Es la base del argumento estructural del contrato de andamiaje.
- **Jamieson & Howard (2019)** — separan ghostwriting (*"cheating, plain and simple"*) de patchwriting y cita defectuosa, que piden tratar como mala escritura remediable con pedagogía, no como falta de integridad.
- **Sadler (1989)** — el aprendiz debe poseer el concepto del estándar, comparar su desempeño con él y actuar. Es el criterio de suficiencia de todo andamio.
- **Collins, Brown & Newman (1989)** — un andamio se diseña para desvanecerse.

**Feedback**
- **Kluger & DeNisi (1996)** — ~38 % de las intervenciones de feedback **empeoran** el desempeño. Es la razón de la mayoría de las red lines sobre formato.
- **Butler**, y la síntesis de **Shute** — comentarios solos producen mejora; comentarios **con nota** no producen ninguna, porque la nota captura la atención.
- Feedback de nivel "yo" (elogio o crítica sobre la persona) tiene efecto cercano a cero.

**Proceso**
- **Schmolitzky & Schümmer (EuroPLoP 2008)** — *Project Heartbeat*: reporte cada 14 días con trabajo *y* comprensión; un reporte vencido dispara conversación sobre viabilidad, no sanción.
- **Sword (2016)** — sólo una minoría de académicos exitosos escribe todos los días hábiles. Desmonta la prescripción de escritura diaria.
- **Boice (1989)** — el mejor resultado confunde escritura diaria con que él pasaba dos veces por semana: **el ingrediente activo es el contacto, no el calendario**. Y su hallazgo inicial fue que los postergadores **reportan mal su propia semana** — de ahí medir en vez de preguntar.
- **Gatfield (2005)** — taxonomía de estilos de supervisión (directorial / pastoral / laissez-faire / contractual).

**Español académico**
- **Cassany** — marcar y clasificar el defecto, devolver la reparación al autor: *"no hagas todo el trabajo de la corrección"*. Es el modelo operativo del skill.
- **Carlino** — alfabetización académica; documenta que el modelo de revisión dominante en escritores universitarios es de superficie.

**IA y autoría**
- **Perkins, Furze, Roe & MacVaugh (2024)**, AIAS — nivel 2: *"AI can be used for brainstorming, creating structures, and generating ideas for improving work. No AI content is allowed in the final submission."* Ver E1 y la nota de versión.
- **Jakesch et al. (CHI 2023, N=1.506)** — un asistente sesgado cambia lo que la gente escribe **y lo que después cree**, sin argumentar nunca. Es la razón de la regla de contra-encuadre.
- **Guía de FIng (2026)** sobre IA — cuenta como deshonestidad generar *"texto **o ideas**"* por IA y presentarlas como propias. **Verificar vigencia y alcance con el asesor**: la guía declara no ser exhaustiva y no menciona en ninguna parte "proyecto de grado", "tesis" ni "informe final".
