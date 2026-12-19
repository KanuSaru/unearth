"use strict";

// --- Interface text, in both languages ---------------------------------
const STRINGS = {
  es: {
    title: "Unearth: etimología de palabras en español e inglés",
    wordTitle: (words) => `${words}: etimología y significado | Unearth`,
    tagline: "Desentierra el sentido de las palabras a partir de su origen.",
    home: "Inicio", interfaceLanguage: "Idioma de la interfaz", wordLanguage: "Idioma de la palabra",
    inputLabel: "Palabra u oración", placeholder: "Escribe una palabra u oración…", analyze: "Analizar",
    auto: "Detectar", spanish: "Español", english: "Inglés", tryLabel: "Prueba:", legend: "Leyenda",
    footer: 'Etimologías de <a href="https://www.wiktionary.org/">Wiktionary</a> (<a href="https://creativecommons.org/licenses/by-sa/4.0/deed.es">CC BY-SA 4.0</a>), estructuradas con IA (Claude o Gemini) cuando está disponible. Para citar en un trabajo académico, verifica en un diccionario etimológico.',
    introLabel: "Qué significa unearth", prefix: "Prefijo", root: "Raíz", introOldEnglish: "inglés antiguo",
    introPrefix: "deshacer, sacar de", introRoot: "tierra, suelo", introLiteral: "literalmente «sacar de la tierra»",
    introDef: "Desenterrar; sacar a la luz lo que estaba oculto. Eso hace esta página con las palabras: desentierra sus raíces.",
    kinds: { prefix: "Prefijo", root: "Raíz", suffix: "Sufijo", ending: "Terminación", infix: "Infijo", interfix: "Interfijo", combining_form: "Elemento compositivo" },
    loading: "Consultando Wiktionary y analizando…", improving: "La IA está redactando la explicación; mientras, lo que dice Wiktionary…", done: (n) => n === 1 ? "1 palabra analizada." : `${n} palabras analizadas.`,
    literal: "Sentido literal", meaning: "Significado actual", explanation: "Cómo llegó a significarlo", history: "Historia",
    etymology: "Etimología según Wiktionary", engine: { claude: "Claude + Wiktionary", gemini: "Gemini + Wiktionary", wiktionary: "Solo Wiktionary" },
    engineTitle: {
      claude: "Desglose redactado por Claude a partir de Wiktionary",
      gemini: "Desglose redactado por Gemini (Google) a partir de Wiktionary",
      wiktionary: "Desglose leído directamente de las plantillas de Wiktionary, sin IA",
    },
    from: "del", lemma: "Forma base", langEs: "español", langEn: "inglés", literally: "literalmente",
    correctedTo: "Resultados para", correctedFrom: "escribiste", didYouMean: "¿Buscabas",
    corrections: (list) => `Se corrigió: ${list}.`, dragHint: "Arrastra las piezas · doble clic para devolverlas a su sitio",
    exact: (word) => `Buscar «${word}» tal como lo escribiste`,
    usage: { colloquial: "Coloquial", not_in_use: "No está en uso" },
    coined: "Nadie usa esta palabra, pero sus partes existen: esto significaría si alguien la usara.",
    confidence: { high: "confianza alta", medium: "confianza media", low: "confianza baja" },
    unsourced: "Wiktionary no respalda todo este análisis: parte se basa en conocimiento general. Contrástalo antes de citarlo.",
    notWord: "No parece una palabra de este idioma, ni se puede formar con sus partes.",
    sources: "Fuentes:", noSources: "Sin entrada en Wiktionary.", copy: "Copiar texto", copied: "Copiado", picture: "Descargar imagen", preview: "Vista previa", save: "Descargar", close: "Cerrar", drawing: "Dibujando la imagen…", drawFailed: "No se pudo dibujar la imagen. Inténtalo de nuevo en un momento.", parts: "Partes", seeAt: "Ver en", shape: "Formato", landscape: "Horizontal", portrait: "Vertical", retry: "Reintentar",
    truncated: (n) => `Solo se analizaron las primeras ${n} palabras con contenido.`,
    missing: "No se obtuvo análisis para:",
    errors: {
      empty: "Escribe una palabra.", too_long: "El texto es demasiado largo (máx. 200 caracteres).",
      no_words: "No se encontraron palabras para analizar.", too_many_requests: "Demasiadas consultas seguidas. Espera unos minutos.",
      daily_limit: "Se alcanzó el límite diario de análisis. Vuelve mañana.", busy: "El servicio está ocupado. Intenta de nuevo en un momento.",
      unavailable: "El servicio de análisis no está disponible ahora.", refused: "No se pudo analizar este texto.",
      incomplete: "El análisis quedó incompleto. Prueba con menos palabras.", network: "Sin conexión con el servidor.",
      unknown: "Algo salió mal. Intenta de nuevo.",
    },
  },
  en: {
    title: "Unearth: the etymology of English and Spanish words",
    wordTitle: (words) => `${words}: etymology and meaning | Unearth`,
    tagline: "Unearth what words mean from where they come from.",
    home: "Home", interfaceLanguage: "Interface language", wordLanguage: "Word language",
    inputLabel: "Word or sentence", placeholder: "Type a word or a sentence…", analyze: "Analyze",
    auto: "Detect", spanish: "Spanish", english: "English", tryLabel: "Try:", legend: "Legend",
    footer: 'Etymologies from <a href="https://www.wiktionary.org/">Wiktionary</a> (<a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>), structured with AI (Claude or Gemini) when available. Before citing in academic work, check an etymological dictionary.',
    introLabel: "What unearth means", prefix: "Prefix", root: "Root", introOldEnglish: "Old English",
    introPrefix: "undo, take out of", introRoot: "earth, ground", introLiteral: "literally “take out of the earth”",
    introDef: "To dig up; to bring to light what was hidden. That is what this page does with words: it digs up their roots.",
    kinds: { prefix: "Prefix", root: "Root", suffix: "Suffix", ending: "Ending", infix: "Infix", interfix: "Interfix", combining_form: "Combining form" },
    loading: "Reading Wiktionary and analyzing…", improving: "The AI is writing the explanation; meanwhile, what Wiktionary says…", done: (n) => n === 1 ? "1 word analyzed." : `${n} words analyzed.`,
    literal: "Literal sense", meaning: "Current meaning", explanation: "How it came to mean this", history: "History",
    etymology: "Etymology according to Wiktionary", engine: { claude: "Claude + Wiktionary", gemini: "Gemini + Wiktionary", wiktionary: "Wiktionary only" },
    engineTitle: {
      claude: "Breakdown written by Claude from Wiktionary",
      gemini: "Breakdown written by Gemini (Google) from Wiktionary",
      wiktionary: "Breakdown read straight from Wiktionary's templates, without AI",
    },
    from: "from", lemma: "Base form", langEs: "Spanish", langEn: "English", literally: "literally",
    correctedTo: "Showing results for", correctedFrom: "you typed", didYouMean: "Did you mean",
    corrections: (list) => `Corrected: ${list}.`, dragHint: "Drag the pieces · double-click to put one back",
    exact: (word) => `Search for “${word}” as typed`,
    usage: { colloquial: "Colloquial", not_in_use: "Not in use" },
    coined: "Nobody uses this word, but its parts are real: this is what it would mean if someone did.",
    confidence: { high: "high confidence", medium: "medium confidence", low: "low confidence" },
    unsourced: "Wiktionary does not back all of this analysis: part of it rests on general knowledge. Check it before citing.",
    notWord: "This doesn't look like a word of this language, nor one its parts could make.",
    sources: "Sources:", noSources: "No Wiktionary entry.", copy: "Copy text", copied: "Copied", picture: "Download image", preview: "Preview", save: "Download", close: "Close", drawing: "Drawing the image…", drawFailed: "Couldn't draw the image. Try again in a moment.", parts: "Parts", seeAt: "See it at", shape: "Format", landscape: "Landscape", portrait: "Portrait", retry: "Try again",
    truncated: (n) => `Only the first ${n} content words were analyzed.`,
    missing: "No analysis came back for:",
    errors: {
      empty: "Type a word.", too_long: "The text is too long (200 characters max).",
      no_words: "No words to analyze.", too_many_requests: "Too many searches in a row. Wait a few minutes.",
      daily_limit: "Today's analysis limit was reached. Come back tomorrow.", busy: "The service is busy. Try again in a moment.",
      unavailable: "The analysis service is unavailable right now.", refused: "This text could not be analyzed.",
      incomplete: "The analysis came back incomplete. Try fewer words.", network: "Can't reach the server.",
      unknown: "Something went wrong. Try again.",
    },
  },
};
const KINDS = ["prefix", "root", "suffix", "ending", "interfix", "combining_form"];

const state = {
  ui: initialUi(),
  lang: "auto",
  exact: false, // the words as typed, without spelling correction
  last: null, // last response, analysed again when the interface language changes
  search: 0, // number of the latest search: a slower, older answer must not replace it
};

/** The address decides the language: /… is English, /es/… Spanish. On arrival the reader
 * is taken to theirs: the one they chose before (kept in the browser), else the browser's. */
function initialUi() {
  const fromAddress = /^\/es(\/|$)/.test(location.pathname) ? "es" : "en";
  let saved = null;
  try {
    saved = localStorage.getItem("unearth.ui") || localStorage.getItem("etymon.ui");
  } catch {
    /* storage blocked */
  }
  // Crawlers keep the address: Google renders pages with an English browser.
  const wanted = ["es", "en"].includes(saved) ? saved : /bot|crawl|spider|slurp|google|bing|yandex|baidu|lighthouse|facebookexternalhit/i.test(navigator.userAgent) ? fromAddress : browserUi();
  if (wanted !== fromAddress) history.replaceState(null, "", inUi(new URL(location.href), wanted));
  return wanted;
}

/** The browser's first language that is Spanish or English; English when it lists neither. */
function browserUi() {
  const codes = (navigator.languages?.length ? navigator.languages : [navigator.language || ""]).map((c) => c.slice(0, 2).toLowerCase());
  return codes.find((c) => c === "es" || c === "en") || "en";
}

/** ``url`` moved to the address of the page in ``ui``: /w/árbol <-> /es/w/árbol. */
function inUi(url, ui) {
  url.pathname = (ui === "es" ? "/es" : "") + (url.pathname.replace(/^\/es(?=\/|$)/, "") || "/");
  return url;
}

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const t = () => STRINGS[state.ui];

/** Builds an element; children may be strings, nodes, or null. Text is never parsed as HTML. */
function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "style") el.setAttribute("style", v);
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat(Infinity)) if (c != null && c !== false) el.append(c);
  return el;
}

const kindColor = (kind) => { const k = KINDS.includes(kind) || kind === "infix" ? kind : "root"; return `--k: var(--${k}); --kt: var(--${k}-text)`; }; // CSS colour of a morpheme kind, and its text shade

// --- Interface language -------------------------------------------------
function applyUi() {
  const s = t();
  document.documentElement.lang = state.ui;
  const shown = state.last?.text || queryFromAddress(new URLSearchParams(location.search));
  document.title = shown ? s.wordTitle(shown) : s.title;
  $$("[data-i18n]").forEach((el) => (el.textContent = s[el.dataset.i18n]));
  $$("[data-i18n-html]").forEach((el) => (el.innerHTML = s[el.dataset.i18nHtml])); // our own strings only
  $$("[data-i18n-placeholder]").forEach((el) => (el.placeholder = s[el.dataset.i18nPlaceholder]));
  $$("[data-i18n-aria]").forEach((el) => el.setAttribute("aria-label", s[el.dataset.i18nAria]));
  $$(".ui-lang button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.ui === state.ui)));
  const legend = $(".legend");
  legend.replaceChildren(...KINDS.map((k) => h("li", { style: kindColor(k) }, s.kinds[k])));
}

/** On a failed search: the skeleton goes, the server's summary of a /w/ page stays. */
function dropPlaceholder() {
  if (!$("#cards .prerender")) $("#cards").replaceChildren();
}

// --- Search ---------------------------------------------------------------
function setStatus(text, isError = false) {
  const el = $("#status");
  el.textContent = text;
  el.classList.toggle("error", isError);
}

async function analyze(text) {
  text = text.trim();
  if (!text) return setStatus(t().errors.empty, true);
  const search = ++state.search;
  const current = () => search === state.search;
  let latest = null; // this search's last answer
  // Shareable address: /w/<words>, which launchers can build (https://…/w/{query}).
  const url = new URL(location.href);
  url.pathname = `${state.ui === "es" ? "/es" : ""}/w/${encodeURIComponent(text)}`;
  url.searchParams.delete("ui"); // the older ?ui= addresses
  url.searchParams.delete("q");
  url.hash = "";
  if (state.lang === "auto") url.searchParams.delete("lang"); else url.searchParams.set("lang", state.lang);
  if (state.exact) url.searchParams.set("exact", "1"); else url.searchParams.delete("exact");
  history.replaceState(null, "", url);

  document.body.classList.add("has-results");
  $("#results").hidden = false;
  $("#sentence").hidden = true;
  // The server's plain summary of a /w/ page stays up until the cards arrive.
  if (!$("#cards .prerender")) $("#cards").replaceChildren(h("div", { class: "skeleton" }));
  setStatus(t().loading);
  const button = $(".go");
  button.disabled = true;
  try {
    const response = await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, lang: state.lang, ui: state.ui, stream: true, exact: state.exact }),
    });
    if (!current()) return;
    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      const code = typeof data.detail === "string" ? data.detail : "unknown";
      dropPlaceholder();
      return setStatus(t().errors[code] || t().errors.unknown, true);
    }
    // JSON lines: maybe a quick Wiktionary-only answer, then the final one.
    for await (const data of jsonLines(response)) {
      if (!current()) return;
      state.last = latest = data;
      render(data, !data.final);
      button.disabled = false; // the quick cards are there: a new search may start
    }
    if (!latest) throw new Error("empty answer");
  } catch {
    if (!current()) return;
    if (!latest) {
      dropPlaceholder();
      setStatus(t().errors.network, true);
    } else if (!latest.final) {
      // The quick answer stays when the final one never comes.
      $("#cards").classList.remove("provisional");
      $("#cards").removeAttribute("aria-busy");
      setStatus(t().errors.unavailable, true);
    }
  } finally {
    if (current()) button.disabled = false;
  }
}

/** Each JSON object of a newline-delimited stream, as it arrives. */
async function* jsonLines(response) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
    let newline;
    while ((newline = buffer.indexOf("\n")) >= 0) {
      const line = buffer.slice(0, newline).trim();
      buffer = buffer.slice(newline + 1);
      if (line) yield JSON.parse(line);
    }
    if (done) break;
  }
  if (buffer.trim()) yield JSON.parse(buffer);
}

// --- Results ----------------------------------------------------------------
function render(data, provisional = false) {
  const s = t();
  const keys = [...new Set(data.tokens.filter((tk) => tk.analyzed).map((tk) => tk.key))];
  const shown = keys.filter((k) => data.words[k]);

  const sentence = $("#sentence");
  if (data.tokens.length > 1) {
    sentence.replaceChildren(
      ...data.tokens.map((tk) =>
        data.words[tk.key] && tk.analyzed ? h("a", { href: `#w-${encodeURIComponent(tk.key)}` }, tk.text) : h("span", {}, tk.text)
      )
    );
    sentence.hidden = false;
  } else {
    sentence.hidden = true;
  }

  // When the final answer replaces the quick one: keep keyboard focus on the same
  // card, keep the boxes where they were dragged, and don't make them rise again.
  const focusedCard = document.activeElement?.closest?.("#cards .card")?.id;
  const moved = new Map($$("#cards .card").map((c) => [c.id, $$(".movable", c).map((m) => [m.dataset.dx, m.dataset.dy])]));
  const sameSearch = state.shownText === data.text;
  state.shownText = data.text;
  $("#cards").classList.toggle("settled", sameSearch);
  $("#cards").replaceChildren(...shown.map((k) => card(data.words[k])));
  if (focusedCard) document.getElementById(focusedCard)?.focus();
  resized.disconnect();
  $$("#cards .tree").forEach((tree) => {
    makeMovable(tree);
    const offsets = sameSearch && moved.get(tree.closest(".card").id);
    // Restored by position, so only onto the same boxes (the model's answer may add intermediate forms).
    if (offsets && offsets.length !== $$(".movable", tree).length) offsets.length = 0;
    if (offsets) {
      $$(".movable", tree).forEach((m, i) => {
        const [dx, dy] = offsets[i] || [];
        if (!dx && !dy) return;
        Object.assign(m.dataset, { dx, dy });
        m.style.translate = `${dx}px ${dy}px`;
      });
    }
    resized.observe(tree); // draws the wires now and on every resize
    if (!sameSearch) follow(tree, 1000); // the boxes rise into place
  });
  document.fonts?.ready.then(() => $$("#cards .tree").forEach(wire));

  $("#cards").classList.toggle("provisional", provisional);
  if (provisional) $("#cards").setAttribute("aria-busy", "true");
  else $("#cards").removeAttribute("aria-busy");
  document.title = s.wordTitle(data.text);
  const messages = [provisional ? s.improving : s.done(shown.length)];
  if (data.truncated) messages.push(s.truncated(data.max_words));
  const fixed = Object.entries(data.corrections || {});
  if (fixed.length) messages.push(s.corrections(fixed.map(([typed, word]) => `${typed} → ${word}`).join(", "))); // read out by screen readers
  if (data.missing.length) messages.push(`${s.missing} ${data.missing.join(", ")}`);
  setStatus(messages.join(" "));
}

function card(w) {
  const s = t();
  const langName = w.language === "es" ? s.langEs : s.langEn;
  const wiktionaryOnly = w.engine === "wiktionary";
  const parts = w.parts;
  const segments = parts.length ? parts.map((p) => h("span", { class: "seg", style: kindColor(p.kind) }, p.segment)) : [h("span", { class: "seg" }, w.word)];
  const hasNode = w.definition || w.literal_meaning;
  const coined = !w.is_word && parts.length > 0; // not in use, but built from real parts
  const usage = w.usage && w.usage !== "standard" && (w.is_word || coined) ? w.usage : null;
  // Intermediate forms (constructor in deconstructor), one row per level of nesting,
  // the innermost nearest the parts. The server sends them innermost first.
  const combos = (w.combinations || []).map((c) => ({ ...c }));
  combos.forEach((c) => (c.depth = 1 + Math.max(0, ...combos.filter((k) => k !== c && c.first <= k.first && k.last <= c.last).map((k) => k.depth || 0))));
  const levels = [...new Set(combos.map((c) => c.depth))].sort((a, b) => a - b).map((d) => combos.filter((c) => c.depth === d).sort((a, b) => a.first - b.first));
  // On a phone the pieces form one column: each form right after the parts it joins.
  let o = 0;
  const order = new Map();
  parts.forEach((_, i) => {
    order.set(i, o++);
    combos.filter((c) => c.last === i).sort((a, b) => a.last - a.first - (b.last - b.first)).forEach((c) => order.set(c, o++));
  });

  return h(
    "article",
    { class: coined ? "card coined-word" : "card", id: `w-${encodeURIComponent(w.word)}`, lang: w.language, tabindex: "-1" },
    h(
      "div",
      { class: "card-top", lang: state.ui },
      w.corrected_from
        ? h(
            "p",
            { class: "corrected" },
            `${s.correctedTo} `,
            h("b", { lang: w.language }, w.word),
            ` · ${s.correctedFrom} `,
            h("s", { lang: w.language }, w.corrected_from),
            // A coinage or a slang word may sit one letter from a real word: offer it as typed.
            w.corrected_from.includes(",")
              ? null
              : [" · ", h("a", { class: "exact-link", href: exactAddress(), onclick: searchAsTyped }, s.exact(w.corrected_from))]
          )
        : w.suggestion
          ? h(
              "p",
              { class: "corrected" },
              `${s.didYouMean} `,
              h("a", { href: `${state.ui === "es" ? "/es" : ""}/w/${encodeURIComponent(w.suggestion.word)}?lang=${w.suggestion.language}`, lang: w.suggestion.language }, w.suggestion.word),
              ` (${w.suggestion.language === "es" ? s.langEs : s.langEn})?`
            )
          : h("span"),
      h(
        "div",
        { class: "badges" },
        h("span", { class: "badge" }, langName),
        // Who wrote it, and for a model its own confidence (a breakdown read from the templates has none).
        usage ? h("span", { class: `badge ${usage}`, title: w.usage_note || null }, s.usage[usage]) : null,
        h("span", { class: "badge engine", title: s.engineTitle[w.engine] }, s.engine[w.engine] || w.engine),
        wiktionaryOnly || !w.is_word ? null : h("span", { class: `badge ${w.confidence}` }, s.confidence[w.confidence])
      )
    ),
    coined ? h("p", { class: "coined", lang: state.ui }, s.coined) : null,
    // The word, each part bracketed and wired to what it meant, and all of them to what the word means now.
    h(
      "div",
      { class: "tree wired", style: `--rails: ${levels.length + 1}` },
      h("h2", { class: "word", "aria-label": w.word }, segments),
      w.lemma && w.lemma.toLowerCase() !== w.word.toLowerCase() ? h("p", { class: "lemma", lang: state.ui }, `${s.lemma}: `, h("i", { lang: w.language }, w.lemma)) : null,
      parts.length
        ? h(
            "ol",
            { class: "glosses", lang: state.ui },
            parts.map((p, i) =>
              h(
                "li",
                { class: "gloss", style: `${kindColor(p.kind)}; --i: ${i}; --o: ${order.get(i)}` },
                h("span", { class: "g-kind" }, s.kinds[p.kind] || p.kind),
                h("span", { class: "g-form", lang: w.language }, p.origin_form || p.segment),
                p.origin_language ? h("span", { class: "g-lang" }, p.origin_language) : null,
                p.meaning ? h("span", { class: "g-meaning" }, p.meaning) : null
              )
            )
          )
        : null,
      levels.map((row) =>
        h(
          "ol",
          { class: "combos", lang: state.ui },
          row.map((c) =>
            h(
              "li",
              { class: "combo", style: `--o: ${order.get(c)}`, "data-first": c.first, "data-last": c.last, "data-depth": c.depth },
              h("span", { class: "c-form", lang: w.language }, c.form),
              c.meaning ? h("span", { class: "c-meaning" }, c.meaning) : null
            )
          )
        )
      ),
      hasNode
        ? h(
            "div",
            { class: "node", lang: state.ui },
            h("div", { class: "node-word", lang: w.language }, w.lemma || w.word),
            w.literal_meaning ? h("p", { class: "node-literal" }, `${s.literally} «${w.literal_meaning}»`) : null,
            w.definition ? h("p", { class: "node-def" }, w.definition) : null,
            usage && w.usage_note ? h("p", { class: "node-usage" }, w.usage_note) : null
          )
        : null,
      document.createElementNS(SVG, "svg"),
      h("p", { class: "tree-hint", lang: state.ui, "aria-hidden": "true" }, s.dragHint)
    ),
    h(
      "div",
      { class: "card-body", lang: state.ui },
      !w.is_word && !coined ? h("p", { class: "unsourced" }, s.notWord) : null,
      w.explanation ? [h("h3", {}, wiktionaryOnly ? s.etymology : s.explanation), h("p", {}, w.explanation)] : null,
      w.history.length
        ? [
            h("h3", {}, s.history),
            h(
              "ol",
              { class: "history" },
              w.history.map((st) =>
                h("li", {}, h("span", { class: "step" }, h("span", { class: "lang" }, st.language), h("span", { class: "form" }, st.form), st.gloss ? h("span", { class: "gloss-step" }, st.gloss) : null))
              )
            ),
          ]
        : null,
      w.note ? h("p", { class: "note" }, w.note) : null,
      w.is_word && !w.sourced && !wiktionaryOnly ? h("p", { class: "unsourced" }, s.unsourced) : null,
      h(
        "div",
        { class: "card-foot" },
        h(
          "div",
          {},
          w.sources.length ? [`${s.sources} `, w.sources.map((src) => h("a", { href: src.url, target: "_blank", rel: "noopener" }, `${src.title} (${src.site.split(".")[0]}.wiktionary)`))] : s.noSources
        ),
        h(
          "div",
          { class: "card-actions" },
          // A picture of this card, drawn by the server (app/card.py).
          w.is_word && (w.definition || w.parts.length)
            ? h("button", { type: "button", class: "picture", onclick: () => previewCard(w) }, icon(DOWNLOAD_ICON), s.picture)
            : null,
          h("button", { type: "button", class: "copy", onclick: (e) => copy(w, e.currentTarget) }, s.copy)
        )
      )
    )
  );
}

// --- Wires: dashed lines from each part to its meaning, and on to the definition -------
const SVG = "http://www.w3.org/2000/svg";
const narrow = matchMedia("(max-width: 560px)"); // the phone layout in styles.css

/** Redraws a card's wires from where its pieces landed. The "wired" class marks
 * parts in one row, the only layout where they lift and can be dragged. */
function wire(tree) {
  const svg = tree.querySelector("svg");
  const at = (el, edge) => {
    const r = el.getBoundingClientRect();
    return [r.left + r.width / 2 - box.left, (edge === "top" ? r.top : r.bottom) - box.top];
  };
  const segs = $$(".word .seg", tree);
  const glosses = $$(".gloss", tree);
  const node = $(".node", tree);
  // Where each gloss sits in the layout (offsetTop ignores animations and drags).
  const phone = narrow.matches; // the outline layout: never wired, nothing to drag
  const oneRow = !phone && new Set(glosses.map((g) => g.offsetTop)).size <= 1;
  const flipped = tree.classList.contains("wired") !== oneRow;
  tree.classList.toggle("wired", oneRow);
  if (flipped) follow(tree, 500); // the parts glide to their new heights: the wires follow them
  if (!oneRow) tree.querySelectorAll(".movable").forEach(putBack); // a list has no room for moved boxes
  const box = tree.getBoundingClientRect(); // measured after the class, which changes the spacing
  // Wired in every layout: when the parts wrap or stack (a phone), a line to a lower
  // part passes behind the ones above it, which hide it (CSS fills their circles).
  const lines = [];
  if (!phone) glosses.forEach((g, i) => segs[i] && lines.push([at(segs[i], "bottom"), at(g, "top")]));
  // Each intermediate form, and then the definition, is wired from the pieces it joins:
  // the parts and smaller forms inside its span that no other form inside it holds.
  const units = [...glosses.map((g, i) => [i, i, g]), ...$$(".combo", tree).map((c) => [+c.dataset.first, +c.dataset.last, c])];
  const inside = (u, span) => u !== span && span[0] <= u[0] && u[1] <= span[1];
  const pieces = (span) => units.filter((u) => inside(u, span) && !units.some((v) => inside(u, v) && inside(v, span))).sort((a, b) => a[0] - b[0]).map((u) => u[2]);
  const join = (from, el) => {
    const [x, y] = at(el, "top");
    from.forEach((g, i) => lines.push([at(g, "bottom"), [x + (i - (from.length - 1) / 2) * 14, y]]));
  };
  const paths = [];
  const dots = [];
  const f = (n) => n.toFixed(1);
  if (phone) {
    // An outline: the colours tie each part to the word; a bracket in the left margin
    // gathers the pieces of each form, and the outermost one leads to the definition.
    const midY = (el) => {
      const r = el.getBoundingClientRect();
      return r.top + r.height / 2 - box.top;
    };
    const left = Math.min(...[...units.map((u) => u[2]), node].filter(Boolean).map((el) => el.getBoundingClientRect().left)) - box.left;
    // The unit itself is passed to pieces(), which must not count a form as its own piece.
    const spans = units.filter((u) => u[0] !== u[1]).map((u) => [u, +u[2].dataset.depth || 1]);
    if (node && glosses.length) spans.push([[0, glosses.length - 1, node], Math.max(0, ...spans.map((sp) => sp[1])) + 1]);
    for (const [span, depth] of spans) {
      const x = left - depth * 12 + 4;
      const ys = pieces(span).map(midY);
      if (!ys.length) continue; // indices that hold no part: nothing to gather
      const y = midY(span[2]);
      paths.push(`M${f(x)} ${f(Math.min(...ys))} V${f(y)}`);
      for (const yy of [...ys, y]) {
        paths.push(`M${f(x)} ${f(yy)} H${f(left)}`);
        dots.push([left, yy]);
      }
    }
  } else {
    units.forEach((u) => u[0] !== u[1] && join(pieces(u), u[2]));
    if (node) join(glosses.length ? pieces([0, glosses.length - 1]) : [$(".lemma", tree) || $(".word", tree)], node);
  }
  for (let [[x1, y1], [x2, y2]] of lines) {
    // A soft S-curve, leaving and entering each box vertically, a dot at each end.
    [y1, y2] = [y1 + 6, y2 - 6];
    const mid = (y1 + y2) / 2;
    paths.push(`M${f(x1)} ${f(y1)} C${f(x1)} ${f(mid)} ${f(x2)} ${f(mid)} ${f(x2)} ${f(y2)}`);
    dots.push([x1, y1], [x2, y2]);
  }
  svg.setAttribute("viewBox", `0 0 ${box.width} ${box.height}`);
  svg.setAttribute("preserveAspectRatio", "none");
  svg.setAttribute("aria-hidden", "true");
  const dot = (x, y) => {
    const c = document.createElementNS(SVG, "circle");
    c.setAttribute("cx", x.toFixed(1));
    c.setAttribute("cy", y.toFixed(1));
    c.setAttribute("r", "2.2");
    return c;
  };
  svg.replaceChildren(
    ...paths.map((d) => {
      const path = document.createElementNS(SVG, "path");
      path.setAttribute("d", d);
      return path;
    }),
    ...dots.map(([x, y]) => dot(x, y))
  );
}

/** Redraws a tree's wires on every frame for ``ms``, while its boxes move by themselves. */
function follow(tree, ms) {
  const end = performance.now() + ms;
  const step = (now) => {
    if (!tree.isConnected) return;
    wire(tree);
    if (now < end) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

// --- Moving the boxes, as on a whiteboard ----------------------------------------
// Only with a mouse or trackpad: on a touch screen a drag must scroll the page.
const finePointer = matchMedia("(hover: hover) and (pointer: fine)");

/** Sends a dragged box back to its place in the layout. */
function putBack(el) {
  el.dataset.dx = el.dataset.dy = "";
  el.style.translate = "";
}

/** The word, each part and the definition can be dragged; the wires follow. A
 * double-click sends a box back. Only while the tree is wired. */
function makeMovable(tree) {
  for (const el of tree.querySelectorAll(".word, .gloss, .combo, .node")) {
    el.classList.add("movable");
    el.addEventListener("pointerdown", (e) => {
      if (e.button !== 0 || !finePointer.matches || !tree.classList.contains("wired") || el.classList.contains("dragging")) return;
      e.preventDefault();
      el.setPointerCapture(e.pointerId);
      const [dx0, dy0] = [+el.dataset.dx || 0, +el.dataset.dy || 0];
      const r = el.getBoundingClientRect();
      const box = tree.getBoundingClientRect();
      // The box's centre stays inside the tree.
      const left = box.left - (r.left - dx0) - r.width / 2, right = box.right - (r.left - dx0) - r.width / 2;
      const top = box.top - (r.top - dy0) - r.height / 2, bottom = box.bottom - (r.top - dy0) - r.height / 2;
      const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
      el.classList.add("dragging");
      let frame = 0;
      const move = (ev) => {
        if (ev.pointerId !== e.pointerId) return;
        const dx = clamp(dx0 + ev.clientX - e.clientX, left, right);
        const dy = clamp(dy0 + ev.clientY - e.clientY, top, bottom);
        el.dataset.dx = dx;
        el.dataset.dy = dy;
        el.style.translate = `${dx}px ${dy}px`;
        if (!frame) frame = requestAnimationFrame(() => ((frame = 0), wire(tree)));
      };
      const stop = (ev) => {
        if (ev.pointerId !== e.pointerId) return;
        el.removeEventListener("pointermove", move);
        el.removeEventListener("pointerup", stop);
        el.removeEventListener("pointercancel", stop);
        el.classList.remove("dragging");
        follow(tree, 500); // the box springs back to its size
      };
      el.addEventListener("pointermove", move);
      el.addEventListener("pointerup", stop);
      el.addEventListener("pointercancel", stop);
    });
    el.addEventListener("dblclick", () => {
      putBack(el);
      follow(tree, 700);
    });
  }
}

const resized = new ResizeObserver((entries) => entries.forEach((e) => wire(e.target)));
const introObserver = new ResizeObserver((entries) => entries.forEach((e) => wire(e.target)));

const DOWNLOAD_ICON = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v11m-5-5 5 5 5-5M5 20h14"/></svg>';
/** A static SVG icon: h() makes HTML elements, so the markup goes in as our own string. */
function icon(svg) {
  const el = h("span", { class: "icon", "aria-hidden": "true" });
  el.innerHTML = svg;
  return el;
}

const esc = (x) => String(x).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

/** Copies the analysis for notes or a class handout: plain text with sections, and the same
 * as HTML so it pastes with headings and a list into Docs, Word or Notion. */
async function copy(w, button) {
  const s = t();
  const q = (x) => (state.ui === "es" ? `«${x}»` : `“${x}”`);
  const page = `${location.origin}${state.ui === "es" ? "/es" : ""}/w/${encodeURIComponent(w.word)}`;
  const kind = (p) => (s.kinds[p.kind] || p.kind).toLowerCase();
  const title = `${w.word}${w.corrected_from ? ` (${w.corrected_from})` : ""}`;
  const formula = w.parts.map((p) => p.segment).join(" + ");
  const usage = w.usage && w.usage !== "standard" && [s.usage[w.usage], w.usage_note].filter(Boolean).join(": ");
  const steps = w.history.map((st) => `${st.language} ${st.form}${st.gloss ? ` (${st.gloss})` : ""}`);
  const heading = w.engine === "wiktionary" ? s.etymology : s.explanation;
  /** A part's kind, origin and meaning, leaving out what the card leaves out; ``html`` escapes and italicises the form. */
  const partText = (p, html = false) => {
    const e = html ? esc : (x) => x;
    const form = p.origin_form && (html ? `<i>${esc(p.origin_form)}</i>` : p.origin_form);
    const origin = [p.origin_language && e(p.origin_language), form].filter(Boolean).join(" ");
    return [e(kind(p)), origin && `${e(s.from)} ${origin}`, p.meaning && e(q(p.meaning))].filter(Boolean);
  };

  const text = [
    [title, formula].filter(Boolean).join("\n"),
    w.parts.length && [s.parts, ...w.parts.map((p) => `• ${p.segment}: ${partText(p).join(", ")}`)].join("\n"),
    [w.literal_meaning && `${s.literal}: ${q(w.literal_meaning)}`, w.definition && `${s.meaning}: ${w.definition}`, usage].filter(Boolean).join("\n"),
    w.explanation && `${heading}\n${w.explanation}`,
    steps.length && `${s.history}\n${steps.join(" → ")}`,
    w.note,
    [w.sources.length && `${s.sources} ${w.sources.map((x) => x.url).join(" ")} (CC BY-SA 4.0)`, `${s.seeAt} Unearth: ${page}`].filter(Boolean).join("\n"),
  ].filter(Boolean).join("\n\n");

  const html = [
    `<h2>${esc(title)}</h2>`,
    formula && `<p><b>${esc(formula)}</b></p>`,
    w.parts.length && `<ul>${w.parts.map((p) => `<li><b>${esc(p.segment)}</b>: ${partText(p, true).join(", ")}</li>`).join("")}</ul>`,
    w.literal_meaning && `<p><b>${esc(s.literal)}:</b> ${esc(q(w.literal_meaning))}</p>`,
    w.definition && `<p><b>${esc(s.meaning)}:</b> ${esc(w.definition)}</p>`,
    usage && `<p><i>${esc(usage)}</i></p>`,
    w.explanation && `<h3>${esc(heading)}</h3><p>${esc(w.explanation)}</p>`,
    steps.length && `<h3>${esc(s.history)}</h3><p>${steps.map(esc).join(" → ")}</p>`,
    w.note && `<p>${esc(w.note)}</p>`,
    `<p><small>${w.sources.length ? `${esc(s.sources)} ${w.sources.map((x) => `<a href="${esc(x.url)}">${esc(x.title)}</a>`).join(", ")} (CC BY-SA 4.0) · ` : ""}<a href="${esc(page)}">Unearth</a></small></p>`,
  ].filter(Boolean).join("");

  try {
    try {
      await navigator.clipboard.write([new ClipboardItem({ "text/plain": new Blob([text], { type: "text/plain" }), "text/html": new Blob([html], { type: "text/html" }) })]);
    } catch {
      await navigator.clipboard.writeText(text); // no ClipboardItem, or the browser refused text/html
    }
    button.textContent = s.copied;
    setTimeout(() => (button.textContent = s.copy), 1500);
  } catch {
    /* clipboard blocked: nothing to do */
  }
}

/** Shows the card's picture before saving it, landscape (1920x1080) or portrait for stories
 * (1080x1920). Each shape is fetched once, so the file saved is the one previewed even if the
 * model's card replaces the quick one meanwhile. */
function previewCard(w) {
  const s = t();
  const pictures = {}; // shape → object URL, or a promise of one while it's drawn
  let shown = "landscape";
  const frame = h("div", { class: "preview-frame" });
  const status = h("p", { class: "visually-hidden", role: "status" }); // stays in the dialog so readers announce its changes
  const save = h("a", { class: "picture", "aria-disabled": "true" }, icon(DOWNLOAD_ICON), s.save);
  const picks = ["landscape", "portrait"].map((shape) =>
    h("button", { type: "button", "aria-pressed": String(shape === shown), onclick: () => show(shape) }, s[shape])
  );
  const dialog = h(
    "dialog",
    { class: "preview", "aria-label": `${s.preview}: ${w.word}`, lang: state.ui },
    frame,
    status,
    h("div", { class: "preview-actions" },
      h("div", { class: "shape-pick", role: "group", "aria-label": s.shape }, picks),
      h("button", { type: "button", class: "copy", onclick: () => dialog.close() }, s.close),
      save)
  );
  dialog.addEventListener("click", (e) => {
    const r = dialog.getBoundingClientRect(); // the dialog itself is the target of clicks on its blank paper too
    if (e.target === dialog && (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom)) dialog.close();
  });
  dialog.addEventListener("close", () => {
    dialog.remove();
    Object.values(pictures).forEach((p) => typeof p === "string" && URL.revokeObjectURL(p));
  });

  const draw = (shape) =>
    (pictures[shape] ??= fetch(`/card/${encodeURIComponent(w.word)}?lang=${w.language}&ui=${state.ui}&exact=1&shape=${shape}`)
      .then((res) => (res.ok ? res.blob() : Promise.reject(new Error(String(res.status)))))
      .then((blob) => {
        if (!dialog.isConnected) throw new Error("closed"); // closed while drawing: no URL to leak
        return (pictures[shape] = URL.createObjectURL(blob));
      })
      .catch((err) => {
        delete pictures[shape]; // the next click asks again
        throw err;
      }));

  async function show(shape) {
    shown = shape;
    picks.forEach((b, i) => b.setAttribute("aria-pressed", String(["landscape", "portrait"][i] === shape)));
    frame.className = `preview-frame ${shape}`;
    save.setAttribute("aria-disabled", "true");
    save.removeAttribute("href");
    frame.replaceChildren(h("p", { class: "preview-status" }, s.drawing));
    status.textContent = s.drawing;
    try {
      const url = await draw(shape);
      if (shown !== shape || !dialog.isConnected) return; // switched or closed while drawing
      frame.replaceChildren(h("img", { src: url, alt: `${s.preview}: ${w.word}`, width: shape === "portrait" ? 1080 : 1920, height: shape === "portrait" ? 1920 : 1080 }));
      save.href = url;
      save.download = `unearth-${w.word}${shape === "portrait" ? "-vertical" : ""}.png`;
      save.removeAttribute("aria-disabled");
      status.textContent = "";
    } catch {
      if (shown !== shape || !dialog.isConnected) return;
      frame.replaceChildren(h("p", { class: "preview-status failed" }, s.drawFailed, " ", h("button", { type: "button", class: "copy", onclick: () => (show(shape), picks.find((b) => b.getAttribute("aria-pressed") === "true").focus()) }, s.retry)));
      status.textContent = s.drawFailed;
    }
  }

  document.body.append(dialog);
  dialog.showModal();
  show(shown);
}

// --- Wiring -----------------------------------------------------------------
/** The words to look up from the address: /w/<words> (launchers and shared links) or the older ?q=<words>. */
function queryFromAddress(params) {
  const path = location.pathname.match(/^(?:\/es)?\/w\/(.+)$/);
  if (path) {
    try {
      return decodeURIComponent(path[1].replace(/\+/g, " ")).trim(); // some launchers send spaces as +
    } catch {
      return path[1].trim(); // a stray % that isn't an escape
    }
  }
  return (params.get("q") || "").trim();
}

/** The address of the last search with nothing corrected: /w/<text>?exact=1, keeping lang and ui. */
function exactAddress() {
  const url = new URL(location.href);
  url.searchParams.set("exact", "1");
  return url.pathname + url.search;
}

/** Analyses the last search again as typed, without correcting any word. */
function searchAsTyped(e) {
  e.preventDefault();
  state.exact = true;
  const text = state.last?.text || $("#q").value;
  $("#q").value = text;
  analyze(text);
}

function setLang(lang) {
  state.lang = lang;
  $$(".word-lang button").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.lang === lang)));
}

document.addEventListener("DOMContentLoaded", () => {
  applyUi();
  const input = $("#q");

  $(".search").addEventListener("submit", (e) => {
    e.preventDefault();
    state.exact = false; // a new search is corrected as usual
    analyze(input.value);
  });
  $$(".word-lang button").forEach((b) => b.addEventListener("click", () => setLang(b.dataset.lang)));
  $$(".ui-lang button").forEach((b) =>
    b.addEventListener("click", () => {
      state.ui = b.dataset.ui;
      try {
        localStorage.setItem("unearth.ui", state.ui);
      } catch {
        /* storage blocked: the address still says it */
      }
      history.replaceState(null, "", inUi(new URL(location.href), state.ui));
      applyUi();
      // Explanations are written in the interface language, so ask again.
      if (state.last) analyze(input.value || state.last.text);
    })
  );
  $$(".example").forEach((b) =>
    b.addEventListener("click", (e) => {
      e.preventDefault(); // a plain link without the script
      input.value = b.textContent;
      state.exact = false;
      analyze(b.textContent);
    })
  );
  // The landing tree (the name itself) moves like any card.
  const intro = $(".intro .tree");
  if (intro) {
    makeMovable(intro);
    introObserver.observe(intro);
    follow(intro, 1000);
  }
  document.addEventListener("keydown", (e) => {
    if (e.key === "/" && document.activeElement !== input) {
      e.preventDefault();
      input.focus();
    }
  });

  const params = new URLSearchParams(location.search);
  if (["es", "en"].includes(params.get("lang"))) setLang(params.get("lang"));
  state.exact = params.get("exact") === "1";
  const query = queryFromAddress(params);
  if (query) {
    input.value = query;
    analyze(query);
  } else {
    input.focus();
  }
});
