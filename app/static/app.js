"use strict";

// --- Interface text, in both languages ---------------------------------
const STRINGS = {
  es: {
    title: "Etymon — el sentido de las palabras por su origen",
    tagline: "Descubre el sentido de las palabras a partir de su origen.",
    home: "Inicio", interfaceLanguage: "Idioma de la interfaz", wordLanguage: "Idioma de la palabra",
    inputLabel: "Palabra u oración", placeholder: "Escribe una palabra u oración…", analyze: "Analizar",
    auto: "Detectar", spanish: "Español", english: "Inglés", tryLabel: "Prueba:", legend: "Leyenda",
    footer: 'Etimologías de <a href="https://www.wiktionary.org/">Wiktionary</a> (<a href="https://creativecommons.org/licenses/by-sa/4.0/deed.es">CC BY-SA 4.0</a>), estructuradas con IA (Claude o Gemini) cuando está disponible. Para citar en un trabajo académico, verifica en un diccionario etimológico.',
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
    corrections: (list) => `Se corrigió: ${list}.`,
    confidence: { high: "confianza alta", medium: "confianza media", low: "confianza baja" },
    unsourced: "Wiktionary no respalda todo este análisis: parte se basa en conocimiento general. Contrástalo antes de citarlo.",
    notWord: "No parece una palabra de este idioma.",
    sources: "Fuentes:", noSources: "Sin entrada en Wiktionary.", copy: "Copiar", copied: "Copiado",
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
    title: "Etymon — what words mean, from where they come from",
    tagline: "Discover what words mean through where they come from.",
    home: "Home", interfaceLanguage: "Interface language", wordLanguage: "Word language",
    inputLabel: "Word or sentence", placeholder: "Type a word or a sentence…", analyze: "Analyze",
    auto: "Detect", spanish: "Spanish", english: "English", tryLabel: "Try:", legend: "Legend",
    footer: 'Etymologies from <a href="https://www.wiktionary.org/">Wiktionary</a> (<a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>), structured with AI (Claude or Gemini) when available. Before citing in academic work, check an etymological dictionary.',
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
    corrections: (list) => `Corrected: ${list}.`,
    confidence: { high: "high confidence", medium: "medium confidence", low: "low confidence" },
    unsourced: "Wiktionary does not back all of this analysis: part of it rests on general knowledge. Check it before citing.",
    notWord: "This doesn't look like a word of this language.",
    sources: "Sources:", noSources: "No Wiktionary entry.", copy: "Copy", copied: "Copied",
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
  ui: localStorage.getItem("etymon.ui") || ((navigator.language || "es").toLowerCase().startsWith("es") ? "es" : "en"),
  lang: "auto",
  last: null, // last response, analysed again when the interface language changes
  search: 0, // number of the latest search: a slower, older answer must not replace it
};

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

const kindColor = (kind) => `--k: var(--${KINDS.includes(kind) || kind === "infix" ? kind : "root"})`; // CSS colour of a morpheme kind

// --- Interface language -------------------------------------------------
function applyUi() {
  const s = t();
  document.documentElement.lang = state.ui;
  document.title = s.title;
  $$("[data-i18n]").forEach((el) => (el.textContent = s[el.dataset.i18n]));
  $$("[data-i18n-html]").forEach((el) => (el.innerHTML = s[el.dataset.i18nHtml])); // our own strings only
  $$("[data-i18n-placeholder]").forEach((el) => (el.placeholder = s[el.dataset.i18nPlaceholder]));
  $$("[data-i18n-aria]").forEach((el) => el.setAttribute("aria-label", s[el.dataset.i18nAria]));
  $$(".ui-lang button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.ui === state.ui)));
  const legend = $(".legend");
  legend.replaceChildren(...KINDS.map((k) => h("li", { style: kindColor(k) }, s.kinds[k])));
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
  url.pathname = `/w/${encodeURIComponent(text)}`;
  url.searchParams.delete("q");
  url.hash = "";
  if (state.lang === "auto") url.searchParams.delete("lang"); else url.searchParams.set("lang", state.lang);
  history.replaceState(null, "", url);

  document.body.classList.add("has-results");
  $("#results").hidden = false;
  $("#sentence").hidden = true;
  $("#cards").replaceChildren(h("div", { class: "skeleton" }));
  setStatus(t().loading);
  const button = $(".go");
  button.disabled = true;
  try {
    const response = await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, lang: state.lang, ui: state.ui, stream: true }),
    });
    if (!current()) return;
    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      const code = typeof data.detail === "string" ? data.detail : "unknown";
      $("#cards").replaceChildren();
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
      $("#cards").replaceChildren();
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

  // Keep keyboard focus on the same card when the final answer replaces the quick one.
  const focusedCard = document.activeElement?.closest?.("#cards .card")?.id;
  $("#cards").replaceChildren(...shown.map((k) => card(data.words[k])));
  if (focusedCard) document.getElementById(focusedCard)?.focus();
  resized.disconnect();
  $$("#cards .tree").forEach((tree) => resized.observe(tree)); // draws the wires now and on every resize
  document.fonts?.ready.then(() => $$("#cards .tree").forEach(wire));

  $("#cards").classList.toggle("provisional", provisional);
  if (provisional) $("#cards").setAttribute("aria-busy", "true");
  else $("#cards").removeAttribute("aria-busy");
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

  return h(
    "article",
    { class: "card", id: `w-${encodeURIComponent(w.word)}`, lang: w.language, tabindex: "-1" },
    h(
      "div",
      { class: "card-top", lang: state.ui },
      w.corrected_from
        ? h("p", { class: "corrected" }, `${s.correctedTo} `, h("b", { lang: w.language }, w.word), ` · ${s.correctedFrom} `, h("s", { lang: w.language }, w.corrected_from))
        : w.suggestion
          ? h(
              "p",
              { class: "corrected" },
              `${s.didYouMean} `,
              h("a", { href: `/w/${encodeURIComponent(w.suggestion.word)}?lang=${w.suggestion.language}`, lang: w.suggestion.language }, w.suggestion.word),
              ` (${w.suggestion.language === "es" ? s.langEs : s.langEn})?`
            )
          : h("span"),
      h(
        "div",
        { class: "badges" },
        h("span", { class: "badge" }, langName),
        // Who wrote it, and for a model its own confidence (a breakdown read from the templates has none).
        h("span", { class: "badge engine", title: s.engineTitle[w.engine] }, s.engine[w.engine] || w.engine),
        wiktionaryOnly ? null : h("span", { class: `badge ${w.confidence}` }, s.confidence[w.confidence])
      )
    ),
    // The word, each part bracketed and wired to what it meant, and all of them to what the word means now.
    h(
      "div",
      { class: "tree wired" },
      h("h2", { class: "word", "aria-label": w.word }, segments),
      w.lemma && w.lemma.toLowerCase() !== w.word.toLowerCase() ? h("p", { class: "lemma", lang: state.ui }, `${s.lemma}: `, h("i", { lang: w.language }, w.lemma)) : null,
      parts.length
        ? h(
            "ol",
            { class: "glosses", lang: state.ui },
            parts.map((p) =>
              h(
                "li",
                { class: "gloss", style: kindColor(p.kind) },
                h("span", { class: "g-kind" }, s.kinds[p.kind] || p.kind),
                h("span", { class: "g-form", lang: w.language }, p.origin_form || p.segment),
                p.origin_language ? h("span", { class: "g-lang" }, p.origin_language) : null,
                p.meaning ? h("span", { class: "g-meaning" }, p.meaning) : null
              )
            )
          )
        : null,
      hasNode
        ? h(
            "div",
            { class: "node", lang: state.ui },
            h("div", { class: "node-word", lang: w.language }, w.lemma || w.word),
            w.literal_meaning ? h("p", { class: "node-literal" }, `${s.literally} «${w.literal_meaning}»`) : null,
            w.definition ? h("p", { class: "node-def" }, w.definition) : null
          )
        : null,
      document.createElementNS(SVG, "svg")
    ),
    h(
      "div",
      { lang: state.ui },
      !w.is_word ? h("p", { class: "unsourced" }, s.notWord) : null,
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
        h("button", { type: "button", class: "copy", onclick: (e) => copy(w, e.currentTarget) }, s.copy)
      )
    )
  );
}

// --- Wires: dashed lines from each part to its meaning, and on to the definition -------
const SVG = "http://www.w3.org/2000/svg";

/** Redraws a card's wires from where its boxes landed. Glosses that wrap to a
 * second row (narrow screens) get no wires: they read as a list instead. */
function wire(tree) {
  const svg = tree.querySelector("svg");
  const at = (el, edge) => {
    const r = el.getBoundingClientRect();
    return [r.left + r.width / 2 - box.left, (edge === "top" ? r.top : r.bottom) - box.top];
  };
  const segs = $$(".word .seg", tree);
  const glosses = $$(".gloss", tree);
  const node = $(".node", tree);
  const oneRow = new Set(glosses.map((g) => Math.round(g.getBoundingClientRect().top))).size <= 1;
  tree.classList.toggle("wired", oneRow);
  const box = tree.getBoundingClientRect(); // measured after the class, which changes the spacing
  const lines = [];
  if (oneRow) {
    glosses.forEach((g, i) => segs[i] && lines.push([at(segs[i], "bottom"), at(g, "top")]));
    if (node) {
      const [x, y] = at(node, "top");
      const from = glosses.length ? glosses : [$(".lemma", tree) || $(".word", tree)];
      from.forEach((g, i) => lines.push([at(g, "bottom"), [x + (i - (from.length - 1) / 2) * 14, y]]));
    }
  }
  svg.setAttribute("viewBox", `0 0 ${box.width} ${box.height}`);
  svg.setAttribute("preserveAspectRatio", "none");
  svg.setAttribute("aria-hidden", "true");
  svg.replaceChildren(
    ...lines.map(([[x1, y1], [x2, y2]]) => {
      const line = document.createElementNS(SVG, "line");
      Object.entries({ x1, y1: y1 + 6, x2, y2: y2 - 6 }).forEach(([k, v]) => line.setAttribute(k, v.toFixed(1)));
      return line;
    })
  );
}

const resized = new ResizeObserver((entries) => entries.forEach((e) => wire(e.target)));

/** Copies the analysis as plain text, for notes or a class handout. */
async function copy(w, button) {
  const s = t();
  const lines = [
    `${w.word}${w.corrected_from ? ` (${w.corrected_from})` : ""}${w.parts.length ? ` = ${w.parts.map((p) => p.segment).join(" + ")}` : ""}`,
    ...w.parts.map((p) => `  ${p.segment} (${(s.kinds[p.kind] || p.kind).toLowerCase()}): ${s.from} ${p.origin_language} ${p.origin_form}, "${p.meaning}"`),
    w.literal_meaning && `${s.literal}: ${w.literal_meaning}`,
    w.definition && `${s.meaning}: ${w.definition}`,
    w.explanation,
    w.history.length && `${s.history}: ${w.history.map((st) => `${st.language} ${st.form}`).join(" → ")}`,
    w.note,
    w.sources.length && `${s.sources} ${w.sources.map((x) => x.url).join(" ")} (CC BY-SA 4.0)`,
  ].filter(Boolean);
  try {
    await navigator.clipboard.writeText(lines.join("\n"));
    button.textContent = s.copied;
    setTimeout(() => (button.textContent = s.copy), 1500);
  } catch {
    /* clipboard blocked: nothing to do */
  }
}

// --- Wiring -----------------------------------------------------------------
/** The words to look up from the address: /w/<words> (launchers and shared links) or the older ?q=<words>. */
function queryFromAddress(params) {
  const path = location.pathname.match(/^\/w\/(.+)$/);
  if (path) {
    try {
      return decodeURIComponent(path[1].replace(/\+/g, " ")).trim(); // some launchers send spaces as +
    } catch {
      return path[1].trim(); // a stray % that isn't an escape
    }
  }
  return (params.get("q") || "").trim();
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
    analyze(input.value);
  });
  $$(".word-lang button").forEach((b) => b.addEventListener("click", () => setLang(b.dataset.lang)));
  $$(".ui-lang button").forEach((b) =>
    b.addEventListener("click", () => {
      state.ui = b.dataset.ui;
      localStorage.setItem("etymon.ui", state.ui);
      applyUi();
      // Explanations are written in the interface language, so ask again.
      if (state.last) analyze(input.value || state.last.text);
    })
  );
  $$(".example").forEach((b) =>
    b.addEventListener("click", () => {
      input.value = b.textContent;
      analyze(b.textContent);
    })
  );
  document.addEventListener("keydown", (e) => {
    if (e.key === "/" && document.activeElement !== input) {
      e.preventDefault();
      input.focus();
    }
  });

  const params = new URLSearchParams(location.search);
  if (["es", "en"].includes(params.get("lang"))) setLang(params.get("lang"));
  const query = queryFromAddress(params);
  if (query) {
    input.value = query;
    analyze(query);
  } else {
    input.focus();
  }
});
