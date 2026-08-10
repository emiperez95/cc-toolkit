# La guía oficial del InCo — requisitos vinculantes

**Fuente:** *Guía para la elaboración del informe final de la Unidad Curricular Proyecto de Grado de Ingeniería en Computación*, Instituto de Computación, Facultad de Ingeniería, Universidad de la República. 2 páginas.

Este es el **único documento con autoridad normativa** sobre el informe. Todo lo demás en este skill es evidencia empírica sobre lo que otras tesis hicieron — describe la práctica, no la norma. Cuando la práctica y la guía chocan, la guía manda y la práctica se cita como atenuante, nunca como permiso.

La guía se auto-limita: *"no pretende ser exhaustivo en sus planteamientos"*. Eso significa que agregar secciones está permitido; omitir las que nombra, no.

---

## Requisitos, verbatim

| # | Cláusula | Texto de la guía | Verificable |
|---|---|---|---|
| G1 | Carátula | título, nombres de estudiantes, nombres de supervisores, cometido, lugar y año | sí |
| G2 | Resumen | **200–500 palabras**, en página separada, seguido de palabras clave | sí, contable |
| G3 | Resumen — contenido | "debe dar una idea completa de todo el proyecto, mencionando claramente los formalismos, técnicas, herramientas y lenguajes utilizados. **No debe limitarse a describir el problema abordado, sino que debe describir la solución del problema, con una evaluación de la misma**" | sí |
| G4 | Resumen — prohibiciones | "**No debe incluir referencias bibliográficas ni referencias a otras partes del informe. Tampoco debe utilizar acrónimos sin explicar su significado**" | sí, grep |
| G5 | Tabla de contenido | en página separada | sí |
| G6 | Extensión | "Se **sugiere** que el informe comprenda entre **40 y 80 páginas aproximadamente**" | sí, contable |
| G7 | Introducción | "se motiva el trabajo, se plantea y define el problema, se deja claro cuales son los objetivos (**general** del proyecto, si correspondiese o si está inmerso en un proyecto de mayor alcance, y los **específicos**), se plantean los **resultados esperados**, se establecen resumidamente las **conclusiones** y se describe la **organización general del documento**" | sí, 6 elementos |
| G8 | Revisión de antecedentes | "ya sea productos, procesos, publicaciones, etc., a nivel académico o comercial, en el tema del trabajo. **Puede incluir además (si es necesario) una breve introducción a los conceptos** necesarios para entender el trabajo" | parcial |
| G9 | Parte central | "lo que es producción propia o aporte del proyecto de grado, incluyendo **las decisiones tomadas**. Por ejemplo, puede incluir los requerimientos, el análisis y el diseño de la solución. Si el proyecto tiene una implementación, debe describirse en términos de decisiones tomadas en ese sentido. **Los detalles de programación se dejan para los anexos**" | parcial |
| G10 | Experimentación | "las pruebas realizadas (**casos de prueba**) y los resultados obtenidos con su respectivo análisis, que puede incluir **comparaciones**" | parcial |
| G11 | Conclusiones y trabajo futuro | "se evalúan los resultados alcanzados y dificultades encontradas, se establece **lo que se planteó hacer y lo que se hizo realmente**, cuales fueron los aportes, se muestran posibles extensiones al trabajo, se realiza una **autocrítica** de lo que se hizo y lo que faltó (por problemas de tiempo, recursos, cómo se puede continuar, qué cosas hacer, prioridades, etc.) y se incluye información sobre la **gestión del proyecto, si aplica**" | sí, 6 elementos |
| G12 | Referencias bibliográficas | "**todo** citado y referenciado, con autores, título, lugar de publicación y año. En caso de material en formato web, se establece la dirección de la página web junto a la **fecha del último acceso**" | sí |
| G13 | Anexos | "información adjunta al proyecto pero que no es fundamental para entender el trabajo… **En caso de proyectos de desarrollo de software, se debería incluir un manual de usuario**" | sí |

## Orden de capítulos que la guía nombra

```
Carátula · Resumen + palabras clave · Tabla de contenido
1. Introducción
2. Revisión de antecedentes
3. Parte central
4. Experimentación
5. Conclusiones y trabajo futuro
   Referencias bibliográficas
   Anexos
```

"Parte central" **no es un título de capítulo** — es un rol. La guía dice *"organizado en capítulos y/o secciones, debiendo incluir al menos el siguiente contenido"*: es un piso de contenido, no una plantilla de títulos.

---

## Las tres cláusulas que casi nadie cumple

Medido sobre el corpus de 12 tesis InCo verificadas (ver `corpus.json`, `inco-corpus.md`):

| Cláusula | Cumplimiento observado | Lectura |
|---|---|---|
| G11 autocrítica | **1/12** con sección así titulada | La guía **no** la hedgea. Es exigible. |
| G11 gestión del proyecto | **0/12** | Hedgeada con *"si aplica"* — de ahí la omisión universal. |
| G13 manual de usuario | **0/12** tienen manual del software propio | Hedgeado con *"se debería"* y *"en caso de proyectos de desarrollo de software"*. |

Que un tribunal apruebe tesis sin estas tres cosas es evidencia de que **no se hacen cumplir**, no de que sean opcionales. Son las tres casillas más baratas y más trivialmente verificables de la página. El tutor debe empujar por las tres y dejar la decisión final al estudiante y a su tutor humano.

## Cláusula G8 — la que más presiona el plan actual

La guía trata los **conceptos** como un agregado *condicional y breve* (*"si es necesario"*, *"una breve introducción"*) dentro de **antecedentes**. La práctica del corpus invierte esto: el capítulo de conceptos es el grande y los antecedentes son una sección adentro, o no existen.

Un informe que dedica dos capítulos grandes a marco teórico + estado del arte está **por encima** de lo que la guía pide, no por debajo. Eso es defendible, pero cuesta páginas contra el techo de G6 y hay que decidirlo a sabiendas.

## Cláusula G6 — cómo leer "40 y 80 páginas"

El texto dice *"se sugiere"* y *"aproximadamente"*. No es un tope duro. En el corpus medido (n=10): 7 caen dentro de 40–80 páginas de cuerpo, 3 lo exceden (97, 100, 110). Ninguna quedó por debajo de 40.

Regla operativa: **los excesos observados vienen siempre de los capítulos de contribución y resultados, nunca del background.** Si el informe se pasa de 80, que sea por tener demasiado aporte propio, no por tener demasiado marco teórico.

Los **anexos no cuentan** contra la banda en ninguna tesis del corpus. Todo lo que sea reproducibilidad va ahí y es espacio gratis.
