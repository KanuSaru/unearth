# Unearth

[![tests](https://github.com/KanuSaru/unearth/actions/workflows/tests.yml/badge.svg)](https://github.com/KanuSaru/unearth/actions/workflows/tests.yml)

*Leer en [inglés](README.md).*

Unearth descompone palabras del español y del inglés en sus partes etimológicas (prefijos, raíces, sufijos, terminaciones) y explica qué significaba cada parte, para que cualquier persona entienda una palabra a partir de su origen. El nombre es su propio primer ejemplo, dibujado en la portada: *unearth* («desenterrar», en inglés) = *un-* («deshacer, sacar de») + *earth* («tierra»), literalmente «sacar de la tierra». Escribe una palabra o una oración completa en la barra de búsqueda; cada palabra con contenido recibe una tarjeta con:

- la palabra dibujada como un árbol: cada parte de color, marcada con un corchete y unida a su forma original, su lengua de origen y su significado, y todas ellas al sentido literal de la palabra (*presidente*: «el que se sienta delante») y a su significado actual. Cuando la palabra se formó por pasos, las formas intermedias aparecen en medio, cada una unida a las partes que junta (*biodegradable* = *bio-* + *degradable*, y *degradable* = *de-* + *grad* + *-able*). Con ratón o trackpad, cuando las partes caben en una fila, las piezas se pueden arrastrar y las líneas las siguen (doble clic para devolver una a su sitio);
- cómo el sentido literal llevó al significado actual;
- la cadena de formas desde la más antigua documentada hasta la palabra de hoy;
- enlaces a las entradas de Wiktionary en que se basa, y un aviso cuando parte del análisis no está respaldado por ellas.

Las palabras mal escritas se corrigen antes del análisis y la tarjeta lo indica («Resultados para *acción* · escribiste ~~accion~~»): una tilde o eñe que falta o sobra (*accion*, *nino*), una página que Wiktionary marca como error ortográfico (*unbeleivable*) u otro desliz de una o dos letras (*presidnete*). Una palabra correcta en el otro idioma se analiza tal cual, con un enlace a la palabra más probable (*arbol* con Detectar y la interfaz en español: «¿Buscabas *árbol*?»). Una tarjeta corregida enlaza también a la palabra tal como se escribió (`/w/<palabra>?exact=1`), para un neologismo o una palabra de jerga que quede a una letra de una palabra real.

También entran las palabras coloquiales: las de jerga, regionales o de internet (*guay*, *chido*, *rizz*) llevan la etiqueta «Coloquial», su significado informal y dónde y desde cuándo se usan. Una palabra que nadie usa pero que está hecha de partes reales (*desenamorable*, «de quien uno puede desenamorarse») se descompone igual, dibujada con recuadros rayados y marcada «No está en uso»: sus partes son morfemas reales con su origen real, y la tarjeta dice qué significaría, sin historia y con confianza baja. Una secuencia sin partes reales (*asdfgh*) solo se marca como no palabra.

Está pensado para clases y trabajos académicos: las respuestas citan sus fuentes, indican su nivel de confianza, se pueden copiar (como texto, o con títulos y listas al pegarlas en Docs, Word o Notion) y se pueden descargar como imagen de la tarjeta.

También funciona sin Claude: con una clave gratuita de la API de Gemini, Gemini (de Google) escribe el mismo análisis; sin ninguna de las dos, se lee directamente de las plantillas de etimología de Wiktionary (ver [Sin Claude](#sin-claude)). Un modelo añade el sentido literal en prosa y la explicación de cómo cambió el significado.

## Enlaces y lanzadores

Cada búsqueda tiene su propia dirección, `/w/<palabras>`, que se puede compartir o generar desde un lanzador:

```
https://unearth.erickdonado.com/w/{query}
```

Úsala como *Quicklink* de Raycast, *Web Search* de Alfred o *Web search engine* de ueli, o como búsqueda por palabra clave del navegador. Los espacios pueden llegar como `%20` o `+`; añade `?lang=es` o `?lang=en` para no detectar el idioma, y pon `/es` delante (`/es/w/{query}`) para la página en español; un navegador que eligió el inglés, o cuyo idioma es el inglés, pasa a la página en inglés. Los enlaces antiguos del tipo `/?q=<palabras>` siguen funcionando. Los navegadores compatibles con OpenSearch ofrecen añadir el sitio como buscador.

## Buscadores y asistentes de IA

Los rastreadores, sobre todo los de IA, leen el HTML tal como llega y no ejecutan scripts, así que el servidor escribe la página completa:

- **Páginas de palabras para rastreadores**: `/w/<palabras>` llega con un resumen en texto de cada palabra (definición, partes con su origen, sentido literal, historia y fuentes), sacado de la caché o solo de Wiktionary, nunca de un modelo. La página lo espera 3 segundos como mucho y sale sin él (y sin caché) si se acaba ese tiempo o ya se están preparando otras dos; en cualquier caso el script lo sustituye por las tarjetas interactivas. Una página que no encuentra ninguna palabra se marca `noindex`.
- **Cabecera**: título y descripción propios de cada página (*filosofía: etimología y significado*, *filosofía = filo + sofía…*), dirección canónica, alternativas `hreflang` (`/…` es la página en inglés y la `x-default`, `/es/…` la página en español: `/w/árbol` y `/es/w/árbol`; las antiguas direcciones con `?ui=es` y `?ui=en` redirigen ahí de forma permanente, y al llegar el script lleva a cada lector a su idioma: el que eligió antes, si no el primero entre español e inglés de su navegador, y si no inglés; los rastreadores se quedan en la dirección), tarjetas de Open Graph y Twitter: una página de palabra comparte una imagen de esa palabra dividida en sus partes, con el tipo y la forma de origen de cada una y sus formas intermedias, dibujada en el servidor con Pillow (`/og/<palabras>`, con la tarjeta guardada o Wiktionary, nunca un modelo); las demás usan la misma imagen de *biodegradable*, `/static/og.png` (`og-en.png` en las páginas en inglés), y JSON-LD: `WebSite` con `SearchAction` y `WebApplication` en la portada, un `DefinedTerm` por palabra en las páginas de palabras.
- **Descargar imagen**: el botón de cada tarjeta muestra antes de guardarla una imagen más completa de `/card/<palabras>`: el árbol de la tarjeta, cómo llegó a significarlo y su historia, dibujada del mismo modo. Mide 1920x1080, o 1080x1920 con `?shape=portrait` para historias de Instagram, WhatsApp y TikTok, sin tocar las barras que ponen arriba y abajo.
- **Archivos para rastreadores**: `robots.txt` (los rastreadores de IA nombrados y admitidos, `/api/` cerrado), `sitemap.xml` (la portada y algunas palabras de muestra, con sus alternativas de idioma), [`llms.txt`](https://llmstxt.org) (qué es el sitio, cómo enlazar una palabra, la API), `opensearch.xml` y un manifiesto de app web.

`PUBLIC_URL` fija la dirección que usan estos archivos.

## Cómo funciona

```
navegador ──POST /api/analyze──▶ FastAPI
                                   ├─ divide el texto y omite palabras funcionales (el, the, of…)
                                   ├─ Wiktionary (API de MediaWiki, wikitexto, ≤50 páginas por petición)
                                   │    Wiktionary en inglés para cada palabra; las formas flexionadas llevan a su lema
                                   │    también Wiktionary en español para las palabras en español
                                   ├─ corrige las palabras mal escritas (app/spelling.py)
                                   └─ Claude o, si no, Gemini (una llamada por consulta, dos si Claude falla; salida JSON estructurada)
                                        lee las plantillas de etimología y escribe el análisis
                                      o, sin Claude: las plantillas analizadas en Python
                                        (app/wikitemplates.py, app/wiktionary_analysis.py)
```

1. **Palabras.** El texto se divide en palabras; artículos, preposiciones y demás palabras funcionales se muestran pero no se analizan. Con *Detectar*, el idioma se deduce de letras propias del español y de las palabras funcionales o, para una palabra sola, de qué idioma tiene entrada en Wiktionary (si ambos, gana el idioma de la interfaz).
2. **Fuentes.** La app pide las páginas como wikitexto, hasta 50 por petición, así que una oración cuesta como mucho tres peticiones, y el análisis sin Claude hasta dos más para las páginas de las partes de las palabras. Conserva las líneas de etimología y definición del idioma correcto y descarta pronunciación, citas y traducciones. Una forma como *corriendo* remite a su lema *correr*, cuya página se pide en su lugar.
3. **Ortografía.** Una palabra sin entrada propia (o cuya única entrada dice «grafía obsoleta» o «misspelling of») se sustituye por la palabra que se quiso escribir (`app/spelling.py`): la que indica su página; si no, la misma palabra con una tilde o eñe añadida o movida, con todas las variantes comprobadas en una sola petición; si no, la búsqueda aproximada de títulos de Wiktionary, quedándose solo con resultados a una letra de distancia (dos en palabras de ocho letras o más; dos letras intercambiadas cuentan como una). Con *Detectar*, una palabra que solo existe en el otro idioma prueba también las tildes del idioma de la interfaz, pero solo como sugerencia: a quien escribe *arbol* en español se le ofrece *árbol* (y no un chile mexicano en inglés), mientras que *television* se queda como está. Las palabras con mayúscula en mitad de la frase se toman por nombres y no se buscan grafías parecidas, así que *Pedro* no se convierte en *perro*. Las palabras que se encuentran a la primera no cuestan ninguna petición; las demás cuestan una o dos peticiones agrupadas para las tildes, una búsqueda por cada palabra que siga sin aparecer (como mucho tres), una o dos para comprobar los resultados y luego las peticiones habituales para las páginas de las palabras corregidas.
4. **Análisis.** Claude (o Gemini, `app/gemini.py`, con el mismo prompt y el mismo esquema) recibe todas las palabras con sus extractos en una sola petición y responde con JSON validado contra un esquema de Pydantic (`app/etymology.py`). El prompt le pide basarse en los extractos y marcar lo que añada de conocimiento general (`sourced: false`, menor confianza). Una palabra cuyas partes no la forman se descarta de la respuesta y, en modo `auto`, se rellena con Wiktionary (los modelos ligeros como `gemini-3.5-flash-lite` a veces dividen *incomprensible* en *in* + *comprender* + *ible*). Sin ninguno de los dos, el mismo esquema se rellena a partir de las plantillas (siguiente sección).
   La página pide la respuesta como líneas JSON (`"stream": true`): cuando se va a consultar un modelo, primero llegan las tarjetas leídas solo de Wiktionary, en uno o dos segundos, y las del modelo las sustituyen cuando responde (el plan gratuito de Gemini tarda decenas de segundos en una oración). La llamada al modelo termina aunque el lector se vaya, así que su respuesta queda en caché.
5. **Caché.** Las páginas de Wiktionary y los análisis de los modelos se guardan en memoria una semana, así que repetir una palabra no cuesta nada. Un análisis hecho mientras Wiktionary fallaba no se guarda, y tampoco los de solo Wiktionary, que se rehacen a partir de las páginas en caché para que un modelo tome el relevo en cuanto responda. Con `DATABASE_URL`, las tarjetas de los modelos se guardan también en Postgres (basta una base gratuita de [Neon](https://neon.tech)) durante `STORE_TTL_DAYS`, así que sobreviven a los reinicios: el plan gratuito de Render se duerme tras 15 minutos sin uso y despierta con la memoria vacía. Primero responde la memoria y después la base, en una sola consulta para lo que falte; si la base falla, es solo un fallo de caché, nunca un error, y se deja de consultar durante un minuto tras una lectura fallida. Las tarjetas caducadas se borran al arrancar.

### Sin Claude

`ANALYZER` elige quién escribe el análisis:

- `auto` (por defecto): Claude cuando responde; si no, Gemini si hay `GEMINI_API_KEY`; si no, solo Wiktionary. Un modelo sin credenciales o créditos, o caído, se salta durante `CLAUDE_RETRY_SECONDS`; uno con el límite de peticiones alcanzado, durante la espera que pida su API (un minuto si no la indica); Gemini saturado (el 500 o el 503 «high demand» de Google) se vuelve a consultar una vez a los 2 segundos y después se salta durante 30; alcanzado el tope diario, las respuestas salen solo de Wiktionary.
- `gemini`: solo Gemini; sus errores se muestran al usuario.
- `claude`: solo Claude; sus errores se muestran al usuario.
- `wiktionary`: nunca llama a un modelo. No necesita ninguna cuenta ni cuesta nada.

**Gemini gratis.** Crea una clave en [Google AI Studio](https://aistudio.google.com) (*Get API key*) y ponla en `GEMINI_API_KEY`; el modelo por defecto es `gemini-3.8-flash`, que tiene plan gratuito. El plan gratuito tiene límites por minuto y por día (consulta los de tu proyecto en AI Studio); cuando se agotan, Gemini responde 429, la app lo salta un rato y mientras tanto responde solo con Wiktionary. En el plan gratuito Google puede usar los prompts para mejorar sus productos: aquí solo son las palabras buscadas y texto público de Wiktionary.

Sin ningún modelo, `app/wiktionary_analysis.py` lee las plantillas de cada entrada:

- **partes** de `{{af}}`, `{{suffix}}`, `{{prefix}}`, `{{confix}}`, la compacta `{{ety|es|...|:af|presidir|-ente}}` o la `{{etimología|prefijo|anti|constitucional}}` del Wiktionary en español, cortadas para que formen la palabra (*presidir* + *-ente* → *presid* + *ente*; *corriendo* → *corr* + *iendo*, a partir de su lema *correr*). El origen y el significado de cada parte salen de su propia página: *bio-* → griego antiguo *βίος*, «vida»;
- **historia** a partir de la cadena de `{{inh}}`, `{{der}}`, `{{bor}}`, `{{lbor}}`… y de los modificadores `<ety:...>`, de la forma más antigua a la actual. Las alternativas que la entrada solo sugiere («probably…», «also could have originated from…») se dejan fuera;
- **definición y etimología** como texto, del Wiktionary en español para una palabra española leída en español; si no, del Wiktionary en inglés.

Lo que no puede hacer: redactar el sentido literal en prosa (une las glosas de las partes: «contrario + constitucional»), explicar cómo cambió el significado, ni dividir una palabra cuya entrada no da sus partes (*inmortalidad* se muestra como una sola raíz latina, con una nota). Las tarjetas dicen «Solo Wiktionary» en lugar de un nivel de confianza.

## Ejecutarlo en local

Python 3.11 o superior.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
ant auth login            # opcional: o pon ANTHROPIC_API_KEY en .env (ver .env.example)
uvicorn app.main:app --reload
```

Abre http://localhost:8000. La API está documentada en `/api/docs`. Sin credenciales responde solo con Wiktionary; `ANALYZER=wiktionary uvicorn app.main:app` prescinde de Claude por completo.

Los tests corren sin red ni Claude (Wiktionary se simula con respx y Claude con un cliente falso):

```bash
pytest
```

## Medir los motores

`evals/words.json` tiene 55 palabras (27 en español, 28 en inglés) con las divisiones que cuentan como correctas: prefijos, sufijos, formas combinantes, formas flexionadas, compuestos, tildes y algunas palabras sin estructura interna. Se acepta tanto el primer corte (*anti* + *constitucional*) como los más profundos (*anti* + *constitu* + *cion* + *al*); las partes deben formar la palabra tal como se escribe, así que *tele* + *fono* es incorrecto para *teléfono*.

```bash
python -m evals.run wiktionary                              # sin clave
python -m evals.run gemini --model gemini-3.5-flash-lite    # GEMINI_API_KEY del entorno o de .env
python -m evals.run gemini --model gemini-3.8-flash --thinking low
python -m evals.run claude                                  # ANTHROPIC_API_KEY; cuesta dinero
```

Cada palabra se envía sola con los extractos de Wiktionary que mandaría la app, guardados en `evals/cache/` (en el repositorio, para que todos los motores y todas las copias lean las mismas fuentes; `--refresh` los vuelve a descargar). La ejecución muestra, palabra por palabra, lo que llegó, y al final el porcentaje de aciertos, el F1 de cortes (crédito parcial por los cortes que coinciden), las respuestas cuyas partes no forman la palabra, los fallos y los tiempos. Los resultados quedan en `evals/results/`. Si la cuota diaria gratuita se acaba a mitad de la ejecución, las palabras hechas se guardan en un archivo que termina en `-partial`; las ejecuciones con `--only` terminan en `-subset`.

## Configuración

Cada ajuste es una variable de entorno (o una línea en `.env`); ver `app/config.py`.

| Variable | Valor por defecto | Significado |
|---|---|---|
| `ANALYZER` | `auto` | `auto` (Claude; si no, Gemini; si no, solo Wiktionary), `claude`, `gemini` o `wiktionary` (ver [Sin Claude](#sin-claude)) |
| `CLAUDE_RETRY_SECONDS` | `600` | `auto`: cuánto tiempo saltarse un modelo (Claude o Gemini) tras un fallo |
| `ANTHROPIC_API_KEY` | – | Credenciales de Claude (o un perfil de `ant auth login`); opcional |
| `CLAUDE_MODEL` | `claude-opus-5-5` | Modelo usado para el análisis |
| `CLAUDE_EFFORT` | `medium` | Esfuerzo de razonamiento: `low` es más rápido y barato, `high` más minucioso |
| `CLAUDE_FALLBACKS` | `true` | Reintentar las peticiones rechazadas con el modelo de respaldo recomendado por Anthropic |
| `GEMINI_API_KEY` | – | Clave de Google AI Studio; sin ella, no se usa Gemini |
| `GEMINI_MODEL` | `gemini-3.8-flash` | Modelo de Gemini usado para el análisis |
| `GEMINI_THINKING_LEVEL` | `low` | `low`, `medium`, `high` o `default` para el del propio modelo |
| `PUBLIC_URL` | `https://unearth.erickdonado.com` | Dirección pública, para las direcciones canónicas, el sitemap, `llms.txt` y las tarjetas para redes |
| `WIKTIONARY_USER_AGENT` | `unearth/0.1 (educational etymology tool)` | **Añade una URL o un correo de contacto al desplegar**: Wikimedia permite 200 peticiones por minuto a clientes identificados y 10 al resto |
| `MAX_WORDS` | `8` | Palabras con contenido analizadas por consulta |
| `MAX_INPUT_CHARS` | `200` | Longitud máxima del texto |
| `RATE_LIMIT_REQUESTS` / `RATE_LIMIT_WINDOW_SECONDS` | `20` / `600` | Análisis por IP en cada ventana |
| `DAILY_REQUESTS_PER_IP` | `100` | Análisis por IP en 24 horas |
| `DAILY_LLM_CALLS` | `500` | Consultas enviadas a un modelo (Claude y, si falla, Gemini) por día (UTC) para todo el servidor (0 = sin tope) |
| `TRUSTED_PROXY_HOPS` | `1` en producción, si no `0` | Proxies delante de la app, para leer la IP del cliente |
| `DATABASE_URL` | – | Cadena de conexión de Postgres para guardar las tarjetas; sin ella, viven solo en memoria. La tabla se crea al arrancar |
| `STORE_TTL_DAYS` | `180` | Antigüedad a partir de la cual una tarjeta guardada se vuelve a analizar |

## Despliegue

`render.yaml` es un Blueprint de Render para la imagen Docker en el plan gratuito. Pide `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `DATABASE_URL` y `WIKTIONARY_USER_AGENT` en el primer despliegue (a un servicio creado antes hay que añadirle `DATABASE_URL` a mano); deja una clave vacía para prescindir de ese modelo, o las dos para funcionar solo con Wiktionary. Los límites y la primera capa de caché viven en memoria, lo que basta para la única instancia que corre; añade `DATABASE_URL` para conservar las tarjetas entre reinicios.

La dirección pública, https://unearth.erickdonado.com, pasa por [render-proxy](https://github.com/KanuSaru/render-proxy), un Cloudflare Worker que pone la IP del visitante en `X-Forwarded-For`; Render añade después la del propio Worker. Por eso `render.yaml` fija `TRUSTED_PROXY_HOPS=2`: con 1, todos los visitantes compartirían el límite del Worker. La primera dirección del proyecto, etymon.erickdonado.com, redirige allí.

## Límites

- El análisis vale lo que valgan la entrada de Wiktionary y la lectura que el modelo (o el analizador) hace de ella. Las tarjetas avisan cuando van más allá de las fuentes; para citas académicas, consulta un diccionario etimológico (para el español, el DLE y Corominas; para el inglés, el OED o Etymonline).
- Wiktionary cubre bien las palabras comunes; las raras, técnicas o muy recientes pueden no tener entrada, y entonces la tarjeta se marca como no respaldada, salvo que una palabra común a una o dos letras de distancia se tome por la que se quiso escribir (la tarjeta dice entonces «escribiste …»).
- Los límites entre morfemas siguen la ortografía moderna; cambios como el latín *in-* + *mortalis* → *immortalis* se explican en una nota.

## Créditos y licencia

Las etimologías y definiciones vienen de [Wiktionary](https://www.wiktionary.org/), disponible bajo [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.es); cada tarjeta enlaza a sus páginas. El código está bajo licencia MIT (ver `LICENSE`). Las fuentes, servidas desde `app/static/fonts/`, son [Piazzolla](https://fonts.google.com/specimen/Piazzolla), [Azeret Mono](https://fonts.google.com/specimen/Azeret+Mono) y [Mynerve](https://fonts.google.com/specimen/Mynerve), bajo la [SIL Open Font License 1.1](https://openfontlicense.org); sus licencias están junto a ellas. Unas instancias fijas de ellas en `app/fonts/` dibujan las imágenes para compartir, con un subconjunto de [Noto Serif](https://fonts.google.com/noto/specimen/Noto+Serif) (misma licencia) para las letras que les faltan, como la ȝ del inglés medio.
