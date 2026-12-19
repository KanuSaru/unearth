# Unearth

[![tests](https://github.com/KanuSaru/unearth/actions/workflows/tests.yml/badge.svg)](https://github.com/KanuSaru/unearth/actions/workflows/tests.yml)

*Read in [Spanish](README.es.md).*

Unearth breaks English and Spanish words into their etymological parts (prefixes, roots, suffixes, inflectional endings) and explains what each part meant, so that anyone can understand a word through its origin. The name is its own first example, drawn on the home page: *unearth* = *un-* ("undo, take out of") + *earth*, literally "take out of the earth". Type a word or a whole sentence in the search bar; every content word gets a card with:

- the word drawn as a tree: each coloured part bracketed and wired to its original form, source language and meaning, and all of them to the word's literal sense (*presidente*: "the one who sits in front") and current meaning. When the word was built in steps, the intermediate forms sit in between, each wired from the parts it joins (*biodegradable* = *bio-* + *degradable*, and *degradable* = *de-* + *grad* + *-able*). With a mouse or trackpad, when the parts fit in one row, the pieces can be dragged around and the wires follow (double-click puts one back);
- how the literal sense led to the current meaning;
- the chain of forms from the oldest attested one to today's word;
- links to the Wiktionary entries it is based on, and a warning when part of the analysis is not backed by them.

Misspelt words are corrected before the analysis, and the card says so ("Showing results for *acción* · you typed ~~accion~~"): a missing or misplaced accent or ñ (*accion*, *nino*), a page Wiktionary marks as a misspelling (*unbeleivable*), or another slip of one or two letters (*presidnete*). A word that is right in the other language is analysed as typed, with a link to the likelier word (*arbol* with Detect and the Spanish interface: "Did you mean *árbol*?"). A corrected card also links to the word as typed (`/w/<word>?exact=1`), for a coinage or a slang word that happens to sit one letter from a real one.

Colloquial words count too: slang, regional and internet words (*guay*, *chido*, *rizz*) get a "Colloquial" tag, their informal meaning, and where and since when they are used. A word nobody uses but that is built from real parts (*desenamorable*, "that one can fall out of love with") is still broken down, drawn with striped boxes and marked "Not in use": its parts are real morphemes with their real origins, and the card says what it would mean, with no history and low confidence. A string with no real parts (*asdfgh*) is only marked as not a word.

It is meant for classrooms and academic work: answers cite their sources, say how confident they are, can be copied (as plain text, or with headings and lists when pasted into Docs, Word or Notion), and can be downloaded as a picture of the card.

It works without Claude too: with a free Gemini API key, Google's Gemini writes the same breakdown; with neither, it is read straight from Wiktionary's etymology templates (see [Without Claude](#without-claude)). A model adds the literal reading in prose and the explanation of how the meaning changed.

## Links and launchers

Every search has its own address, `/w/<words>`, which can be shared or built by a launcher:

```
https://unearth.erickdonado.com/w/{query}
```

Use it as a Raycast *Quicklink*, an Alfred *Web Search* or a ueli *Web search engine*, or as a browser keyword search. Spaces may be sent as `%20` or `+`; add `?lang=es` or `?lang=en` to skip language detection, and put `/es` in front (`/es/w/{query}`) for the Spanish page; a browser that picked English, or whose language is English, is taken to the English one. Links in the older `/?q=<words>` form still work. Browsers that support OpenSearch offer to add the site as a search engine.

## Search engines and AI assistants

Crawlers, AI ones especially, read the HTML as served and run no script, so the server writes the page in full:

- **Word pages for crawlers**: `/w/<words>` comes with a plain summary of each word (definition, parts with their origin, literal sense, history and sources), read from the cache or from Wiktionary alone, never from a model. The page waits for it 3 seconds at most, and goes without it (uncached) when that runs out or two pages are already being built; the script swaps it for the interactive cards either way. A page that finds no word is marked `noindex`.
- **Head**: per-page title and description (*philosophy: etymology and meaning*, *philosophy = philo + sophy…*), a canonical address, `hreflang` alternates (`/…` is the English page and the `x-default`, `/es/…` the Spanish one: `/w/árbol` and `/es/w/árbol`; the older `?ui=es` and `?ui=en` addresses redirect there for good, and on arrival the script takes a reader to their language: the one they picked before, else their browser's first of Spanish and English, else English; crawlers keep the address), Open Graph and Twitter cards: a word page shares a picture of its word cut into its parts, with each part's kind and origin form and its intermediate forms, drawn on the server with Pillow (`/og/<words>`, from the stored card or Wiktionary, never a model); other pages use the same picture of *biodegradable*, `/static/og.png` (`og-en.png` on English pages), and JSON-LD: `WebSite` with a `SearchAction` and `WebApplication` on the home page, a `DefinedTerm` per word on word pages.
- **Download image**: each card's button previews a fuller picture from `/card/<words>` before saving it: the card's tree, how it came to mean it, and its history, drawn the same way. It is 1920x1080, or 1080x1920 with `?shape=portrait` for Instagram, WhatsApp and TikTok stories, kept clear of the bars they lay over the top and bottom.
- **Crawler files**: `robots.txt` (AI crawlers named and allowed, `/api/` closed), `sitemap.xml` (the home page and some sample words, with language alternates), [`llms.txt`](https://llmstxt.org) (what the site is, how to link a word, the API), `opensearch.xml` and a web app manifest.

`PUBLIC_URL` sets the address these files use.

## How it works

```
browser ──POST /api/analyze──▶ FastAPI
                                 ├─ split the text, drop function words (el, the, of…)
                                 ├─ Wiktionary (MediaWiki Action API, wikitext, ≤50 pages per request)
                                 │    English Wiktionary for every word; inflected forms followed to their lemma
                                 │    Spanish Wiktionary as well for Spanish words
                                 ├─ misspelt words corrected (app/spelling.py)
                                 └─ Claude, else Gemini (one call per request, two if Claude fails; structured JSON output)
                                      reads the etymology templates and writes the breakdown
                                    or, without Claude: the templates parsed in Python
                                      (app/wikitemplates.py, app/wiktionary_analysis.py)
```

1. **Words.** The text is split into words; articles, prepositions and other function words are shown but not analysed. With *Detect*, the language comes from Spanish-only letters and function words, or, for a lone word, from which language has a Wiktionary entry (both: the interface language wins).
2. **Sources.** The app fetches the words' pages as wikitext, up to 50 per request, so a sentence costs at most three requests, and the analysis without Claude up to two more for the pages of the words' parts. It keeps the etymology and definition lines of the right language and drops pronunciation, quotations and translations. A form such as *corriendo* points to its lemma *correr*, whose page is fetched instead.
3. **Spelling.** A word with no entry of its own (or whose only entry says "misspelling of" or "obsolete spelling of") is replaced by the word meant (`app/spelling.py`): the word its page points to; else the same word with one accent or ñ added or moved, every variant checked in one batched request; else Wiktionary's fuzzy title search, keeping only results one letter away (two in words of eight letters or more, a swap of two letters counting as one). With *Detect*, a word that only exists in the other language also tries the accents of the interface language, but only as a suggestion: a Spanish reader typing *arbol* is offered *árbol* (not an English name for a chili pepper), while *television* stays as typed. Capitalised words in mid-sentence are taken for names and never searched for near spellings, so *Pedro* doesn't become *perro*. Words found on the first try cost no request; the others cost one or two batched requests for the accents, one search each for the words still unknown (three at most), one or two to check the results, and then the usual requests for the corrected words' pages.
4. **Analysis.** Claude (or Gemini, `app/gemini.py`, with the same prompt and schema) receives every word with its excerpts in one request and answers with JSON validated against a Pydantic schema (`app/etymology.py`). The prompt asks it to base the analysis on the excerpts and to flag anything it adds from general knowledge (`sourced: false`, lower confidence). A word whose segments don't spell it is dropped from the answer and, in `auto` mode, filled from Wiktionary instead (lighter models such as `gemini-3.5-flash-lite` sometimes cut *incomprensible* as *in* + *comprender* + *ible*). Without either, the same schema is filled from the templates (next section).
   The page asks for the answer as JSON lines (`"stream": true`): when a model will be asked, the cards read from Wiktionary alone arrive first, in a second or two, and the model's replace them when it answers (Gemini's free tier takes tens of seconds for a sentence). The model's call runs to the end even if the reader leaves, so its answer is cached.
5. **Cache.** Wiktionary pages and the models' analyses are kept in memory for a week, so a repeated word costs nothing. An analysis made while Wiktionary was failing is not cached, and neither are Wiktionary-only ones, which are rebuilt from the cached pages so that a model takes over as soon as one answers. With `DATABASE_URL` set, the models' cards are also kept in Postgres (a free [Neon](https://neon.tech) database will do) for `STORE_TTL_DAYS`, so they survive restarts: Render's free plan sleeps after 15 idle minutes and wakes with empty memory. Memory answers first, then the database in one query for whatever memory lacks; a database that fails is only a miss, never an error, and is skipped for a minute after a failed read. Expired cards are deleted on start.

### Without Claude

`ANALYZER` picks who writes the breakdown:

- `auto` (default): Claude when it answers, else Gemini when `GEMINI_API_KEY` is set, else Wiktionary alone. A model with no credentials or credits, or one that is down, is skipped for `CLAUDE_RETRY_SECONDS`; one that is rate limited, for the wait its API asks for (a minute when it doesn't say); Gemini overloaded (Google's 500 or 503 "high demand") is asked once more after 2 seconds, then skipped for 30; once the daily cap is reached, answers come from Wiktionary alone.
- `gemini`: Gemini only; its errors are shown to the user.
- `claude`: Claude only; its errors are shown to the user.
- `wiktionary`: never call a model. Needs no account and costs nothing.

**Gemini for free.** Create a key at [Google AI Studio](https://aistudio.google.com) (*Get API key*) and set `GEMINI_API_KEY`; the default model is `gemini-3.8-flash`, which has a free tier. The free tier has per-minute and per-day limits (see your project's limits in AI Studio); when they run out, Gemini answers 429, the app skips it for a while and answers from Wiktionary meanwhile. On the free tier Google may use the prompts to improve its products: here they are only the words searched and public Wiktionary text.

With no model, `app/wiktionary_analysis.py` reads the templates of each entry:

- **parts** from `{{af}}`, `{{suffix}}`, `{{prefix}}`, `{{confix}}`, the compact `{{ety|es|...|:af|presidir|-ente}}` or Spanish Wiktionary's `{{etimología|prefijo|anti|constitucional}}`, cut so that they spell the word (*presidir* + *-ente* → *presid* + *ente*; *corriendo* → *corr* + *iendo*, from its lemma *correr*). Each part's origin and meaning come from its own page: *bio-* → Ancient Greek *βίος*, "life";
- **history** from the chain of `{{inh}}`, `{{der}}`, `{{bor}}`, `{{lbor}}`… and `<ety:...>` modifiers, oldest first. Alternatives the entry only suggests ("probably…", "also could have originated from…") are left out;
- **definition and etymology** as plain text, from Spanish Wiktionary for a Spanish word read in Spanish, else from English Wiktionary.

What it can't do: write the literal sense in prose (it joins the parts' glosses: "against + constitutional"), explain how the meaning changed, or split a word whose entry gives no parts (*inmortalidad* is shown as one Latin root, with a note). Cards say "Wiktionary only" instead of a confidence level.

## Run it locally

Python 3.11 or later.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
ant auth login            # optional: or put ANTHROPIC_API_KEY in .env (see .env.example)
uvicorn app.main:app --reload
```

Open http://localhost:8000. The API is documented at `/api/docs`. Without credentials it answers from Wiktionary alone; `ANALYZER=wiktionary uvicorn app.main:app` skips Claude altogether.

Tests run without network access or Claude (Wiktionary is mocked with respx, Claude with a fake client):

```bash
pytest
```

## Measuring the engines

`evals/words.json` holds 55 words (27 Spanish, 28 English) with the breakdowns counted as right: prefixes, suffixes, combining forms, inflected forms, compounds, accents, and a few words with no internal structure. Both the first-layer cut (*anti* + *constitucional*) and deeper ones (*anti* + *constitu* + *cion* + *al*) are accepted; segments must spell the word as written, so *tele* + *fono* is wrong for *teléfono*.

```bash
python -m evals.run wiktionary                              # no key needed
python -m evals.run gemini --model gemini-3.5-flash-lite    # GEMINI_API_KEY from the environment or .env
python -m evals.run gemini --model gemini-3.8-flash --thinking low
python -m evals.run claude                                  # ANTHROPIC_API_KEY; costs money
```

Each word is sent alone with the Wiktionary excerpts the app would send, saved in `evals/cache/` (committed, so every engine and every clone reads the same sources; `--refresh` fetches them again). The run prints, per word, what came back, and at the end the share right, the boundary F1 (partial credit for cut points that match), the answers whose segments don't spell the word, failures and timings. Results are kept in `evals/results/`. If a free-tier daily quota runs out mid-run, the words done so far are saved in a file ending in `-partial`; runs with `--only` end in `-subset`.

## Configuration

Every setting is an environment variable (or a line in `.env`); see `app/config.py`.

| Variable | Default | Meaning |
|---|---|---|
| `ANALYZER` | `auto` | `auto` (Claude, else Gemini, else Wiktionary only), `claude`, `gemini` or `wiktionary` (see [Without Claude](#without-claude)) |
| `CLAUDE_RETRY_SECONDS` | `600` | `auto`: how long to skip a model (Claude or Gemini) after it fails |
| `ANTHROPIC_API_KEY` | – | Claude credentials (or an `ant auth login` profile); optional |
| `CLAUDE_MODEL` | `claude-opus-5-5` | Model used for the analysis |
| `CLAUDE_EFFORT` | `medium` | Thinking effort: `low` is faster and cheaper, `high` more thorough |
| `CLAUDE_FALLBACKS` | `true` | Retry declined requests on Anthropic's recommended fallback model |
| `GEMINI_API_KEY` | – | Google AI Studio key; unset, Gemini is not used |
| `GEMINI_MODEL` | `gemini-3.8-flash` | Gemini model used for the analysis |
| `GEMINI_THINKING_LEVEL` | `low` | `low`, `medium`, `high`, or `default` for the model's own |
| `PUBLIC_URL` | `https://unearth.erickdonado.com` | Public address, for canonical links, the sitemap, `llms.txt` and social cards |
| `WIKTIONARY_USER_AGENT` | `unearth/0.1 (educational etymology tool)` | **Add a contact URL or email for a deployment**: Wikimedia allows 200 requests a minute to identified clients and 10 to the rest |
| `MAX_WORDS` | `8` | Content words analysed per request |
| `MAX_INPUT_CHARS` | `200` | Longest accepted input |
| `RATE_LIMIT_REQUESTS` / `RATE_LIMIT_WINDOW_SECONDS` | `20` / `600` | Analyses per IP per window |
| `DAILY_REQUESTS_PER_IP` | `100` | Analyses per IP in any 24 hours |
| `DAILY_LLM_CALLS` | `500` | Requests sent to a model (Claude, then Gemini if it fails) per UTC day for the whole server (0 = no cap) |
| `TRUSTED_PROXY_HOPS` | `1` in production, else `0` | Proxies in front of the app, to read the client IP |
| `DATABASE_URL` | – | Postgres connection string for the card store; unset, cards live in memory only. The table is created on start |
| `STORE_TTL_DAYS` | `180` | Age after which a stored card is analysed again |

## Deploy

`render.yaml` is a Render Blueprint for the Docker image on the free plan. It asks for `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `DATABASE_URL` and `WIKTIONARY_USER_AGENT` on the first deploy (a service created earlier needs `DATABASE_URL` added by hand); leave a key empty to do without that model, or both to run on Wiktionary alone. Rate limits and the first cache layer live in memory, which suits the single instance it runs; set `DATABASE_URL` too to keep the cards across restarts.

The public address, https://unearth.erickdonado.com, goes through [render-proxy](https://github.com/KanuSaru/render-proxy), a Cloudflare Worker that puts the visitor's IP in `X-Forwarded-For`; Render then appends the Worker's own. That is why `render.yaml` sets `TRUSTED_PROXY_HOPS=2`: with 1, every visitor would share the Worker's rate limit. The project's first address, etymon.erickdonado.com, redirects there.

## Limits

- The analysis is only as good as Wiktionary's entry and the model's (or the parser's) reading of it. Cards say when they go beyond the sources; for academic citations, check an etymological dictionary (for Spanish, the DLE and Corominas; for English, the OED or Etymonline).
- Wiktionary covers common words well; rare, technical or very recent words may have no entry, and then the card is marked as unsourced, unless a common word one or two letters away is taken for what was meant (the card then says "you typed …").
- Morpheme boundaries follow the modern spelling; spelling changes such as Latin *in-* + *mortalis* → *immortalis* are explained in a note.

## Credits and licence

Etymologies and definitions come from [Wiktionary](https://www.wiktionary.org/), available under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/); each card links to its pages. The code is under the MIT licence (see `LICENSE`). The fonts, served from `app/static/fonts/`, are [Piazzolla](https://fonts.google.com/specimen/Piazzolla), [Azeret Mono](https://fonts.google.com/specimen/Azeret+Mono) and [Mynerve](https://fonts.google.com/specimen/Mynerve), under the [SIL Open Font License 1.1](https://openfontlicense.org); their licence files sit beside them. Fixed instances of them in `app/fonts/` draw the share pictures, with a subset of [Noto Serif](https://fonts.google.com/noto/specimen/Noto+Serif) (same licence) for the letters they lack, such as Middle English ȝ.
