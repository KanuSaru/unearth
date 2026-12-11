# Etymon

[![tests](https://github.com/KanuSaru/etymon/actions/workflows/tests.yml/badge.svg)](https://github.com/KanuSaru/etymon/actions/workflows/tests.yml)

*Leer en [inglés](README.md).*

Etymon descompone palabras del español y del inglés en sus partes etimológicas (prefijos, raíces, sufijos, terminaciones) y explica qué significaba cada parte, para que cualquier persona entienda una palabra a partir de su origen. Escribe una palabra o una oración completa en la barra de búsqueda; cada palabra con contenido recibe una tarjeta con:

- la palabra dividida en partes de colores, cada una con su lengua de origen, su forma original y su significado;
- el sentido literal de las partes leídas juntas (*presidente*: «el que se sienta delante»);
- el significado actual y cómo el sentido literal llevó a él;
- la cadena de formas desde la más antigua documentada hasta la palabra de hoy;
- enlaces a las entradas de Wiktionary en que se basa, y un aviso cuando parte del análisis no está respaldado por ellas.

Está pensado para clases y trabajos académicos: las respuestas citan sus fuentes, indican su nivel de confianza y se pueden copiar como texto.

## Cómo funciona

```
navegador ──POST /api/analyze──▶ FastAPI
                                   ├─ divide el texto y omite palabras funcionales (el, the, of…)
                                   ├─ Wiktionary (API de MediaWiki, wikitexto, ≤50 páginas por petición)
                                   │    Wiktionary en inglés para cada palabra; las formas flexionadas llevan a su lema
                                   │    también Wiktionary en español para las palabras en español
                                   └─ Claude (una llamada por consulta, salida JSON estructurada)
                                        lee las plantillas de etimología y escribe el análisis
```

1. **Palabras.** El texto se divide en palabras; artículos, preposiciones y demás palabras funcionales se muestran pero no se analizan. Con *Detectar*, el idioma se deduce de letras propias del español y de las palabras funcionales o, para una palabra sola, de qué idioma tiene entrada en Wiktionary (si ambos, gana el idioma de la interfaz).
2. **Fuentes.** La app pide las páginas como wikitexto, hasta 50 por petición, así que una oración cuesta como mucho tres peticiones. Conserva las líneas de etimología y definición del idioma correcto y descarta pronunciación, citas y traducciones. Una forma como *corriendo* remite a su lema *correr*, cuya página se pide en su lugar.
3. **Análisis.** Claude recibe todas las palabras con sus extractos en una sola petición y responde con JSON validado contra un esquema de Pydantic (`app/etymology.py`). El prompt le pide basarse en los extractos y marcar lo que añada de conocimiento general (`sourced: false`, menor confianza).
4. **Caché.** Las páginas de Wiktionary y los análisis terminados se guardan en memoria una semana, así que repetir una palabra no cuesta nada. Un análisis hecho mientras Wiktionary fallaba no se guarda.

## Ejecutarlo en local

Python 3.11 o superior.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
ant auth login            # o pon ANTHROPIC_API_KEY en .env (ver .env.example)
uvicorn app.main:app --reload
```

Abre http://localhost:8000. La API está documentada en `/api/docs`.

Los tests corren sin red ni Claude (Wiktionary se simula con respx y Claude con un cliente falso):

```bash
pytest
```

## Configuración

Cada ajuste es una variable de entorno (o una línea en `.env`); ver `app/config.py`.

| Variable | Valor por defecto | Significado |
|---|---|---|
| `ANTHROPIC_API_KEY` | – | Credenciales de Claude (o un perfil de `ant auth login`) |
| `CLAUDE_MODEL` | `claude-opus-5-5` | Modelo usado para el análisis |
| `CLAUDE_EFFORT` | `medium` | Esfuerzo de razonamiento: `low` es más rápido y barato, `high` más minucioso |
| `CLAUDE_FALLBACKS` | `true` | Reintentar las peticiones rechazadas con el modelo de respaldo recomendado por Anthropic |
| `WIKTIONARY_USER_AGENT` | `etymon/0.1 (educational etymology tool)` | **Añade una URL o un correo de contacto al desplegar**: Wikimedia permite 200 peticiones por minuto a clientes identificados y 10 al resto |
| `MAX_WORDS` | `8` | Palabras con contenido analizadas por consulta |
| `MAX_INPUT_CHARS` | `200` | Longitud máxima del texto |
| `RATE_LIMIT_REQUESTS` / `RATE_LIMIT_WINDOW_SECONDS` | `20` / `600` | Análisis por IP en cada ventana |
| `DAILY_REQUESTS_PER_IP` | `100` | Análisis por IP en 24 horas |
| `DAILY_LLM_CALLS` | `500` | Llamadas a Claude por día (UTC) para todo el servidor (0 = sin tope) |
| `TRUSTED_PROXY_HOPS` | `1` en producción, si no `0` | Proxies delante de la app, para leer la IP del cliente |

## Despliegue

`render.yaml` es un Blueprint de Render para la imagen Docker en el plan gratuito. Pide `ANTHROPIC_API_KEY` y `WIKTIONARY_USER_AGENT` en el primer despliegue. Los límites y las cachés viven en memoria, lo que basta para la única instancia que corre.

## Límites

- El análisis vale lo que valgan la entrada de Wiktionary y la lectura que el modelo hace de ella. Las tarjetas avisan cuando van más allá de las fuentes; para citas académicas, consulta un diccionario etimológico (para el español, el DLE y Corominas; para el inglés, el OED o Etymonline).
- Wiktionary cubre bien las palabras comunes; las raras, técnicas o muy recientes pueden no tener entrada, y entonces la tarjeta se marca como no respaldada.
- Los límites entre morfemas siguen la ortografía moderna; cambios como el latín *in-* + *mortalis* → *immortalis* se explican en una nota.

## Créditos y licencia

Las etimologías y definiciones vienen de [Wiktionary](https://www.wiktionary.org/), disponible bajo [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.es); cada tarjeta enlaza a sus páginas. El código está bajo licencia MIT (ver `LICENSE`).
