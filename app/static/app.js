"use strict";

// --- Interface text, in both languages ---------------------------------
const STRINGS = {
  es: {
    title: "Etymon — el sentido de las palabras por su origen",
    tagline: "Descubre el sentido de las palabras a partir de su origen.",
    home: "Inicio", interfaceLanguage: "Idioma de la interfaz", wordLanguage: "Idioma de la palabra",
    inputLabel: "Palabra u oración", placeholder: "Escribe una palabra u oración…", analyze: "Analizar",
    auto: "Detectar", spanish: "Español", english: "Inglés", tryLabel: "Prueba:", legend: "Leyenda",
    footer: 'Etimologías de <a href="https://www.wiktionary.org/">Wiktionary</a> (<a href="https://creativecommons.org/licenses/by-sa/4.0/deed.es">CC BY-SA 4.0</a>), estructuradas con Claude cuando está disponible. Para citar en un trabajo académico, verifica en un diccionario etimológico.',
    kinds: { prefix: "Prefijo", root: "Raíz", suffix: "Sufijo", ending: "Terminación", infix: "Infijo", interfix: "Interfijo", combining_form: "Elemento compositivo" },
    loading: "Consultando Wiktionary y analizando…", done: (n) => n === 1 ? "1 palabra analizada." : `${n} palabras analizadas.`,
    literal: "Sentido literal", meaning: "Significado actual", explanation: "Cómo llegó a significarlo", history: "Historia",
    etymology: "Etimología según Wiktionary", engine: { claude: "Claude + Wiktionary", wiktionary: "Solo Wiktionary" },
    engineTitle: { claude: "Desglose redactado por Claude a partir de Wiktionary", wiktionary: "Desglose leído directamente de las plantillas de Wiktionary, sin IA" },
    from: "del", lemma: "Forma base", langEs: "español", langEn: "inglés",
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
    footer: 'Etymologies from <a href="https://www.wiktionary.org/">Wiktionary</a> (<a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>), structured with Claude when it is available. Before citing in academic work, check an etymological dictionary.',
    kinds: { prefix: "Prefix", root: "Root", suffix: "Suffix", ending: "Ending", infix: "Infix", interfix: "Interfix", combining_form: "Combining form" },
    loading: "Reading Wiktionary and analyzing…", done: (n) => n === 1 ? "1 word analyzed." : `${n} words analyzed.`,
    literal: "Literal sense", meaning: "Current meaning", explanation: "How it came to mean this", history: "History",
    etymology: "Etymology according to Wiktionary", engine: { claude: "Claude + Wiktionary", wiktionary: "Wiktionary only" },
    engineTitle: { claude: "Breakdown written by Claude from Wiktionary", wiktionary: "Breakdown read straight from Wiktionary's templates, without AI" },
    from: "from", lemma: "Base form", langEs: "Spanish", langEn: "English",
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
  const url = new URL(location.href);
  url.searchParams.set("q", text);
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
      body: JSON.stringify({ text, lang: state.lang, ui: state.ui }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const code = typeof data.detail === "string" ? data.detail : "unknown";
      $("#cards").replaceChildren();
      return setStatus(t().errors[code] || t().errors.unknown, true);
    }
    state.last = data;
    render(data);
  } catch {
    $("#cards").replaceChildren();
    setStatus(t().errors.network, true);
  } finally {
    button.disabled = false;
  }
}

// --- Results ----------------------------------------------------------------
function render(data) {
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

  $("#cards").replaceChildren(...shown.map((k) => card(data.words[k])));

  const messages = [s.done(shown.length)];
  if (data.truncated) messages.push(s.truncated(data.max_words));
  if (data.missing.length) messages.push(`${s.missing} ${data.missing.join(", ")}`);
  setStatus(messages.join(" "));
}

function card(w) {
  const s = t();
  const langName = w.language === "es" ? s.langEs : s.langEn;
  const wiktionaryOnly = w.engine === "wiktionary";
  const segments = w.parts.length ? w.parts.map((p) => h("span", { class: "seg", style: kindColor(p.kind) }, p.segment)) : [w.word];

  return h(
    "article",
    { class: "card", id: `w-${encodeURIComponent(w.word)}`, lang: w.language },
    h(
      "div",
      { class: "card-head" },
      h("h2", { class: "word", "aria-label": w.word }, segments),
      h(
        "div",
        { class: "badges", lang: state.ui },
        h("span", { class: "badge" }, langName),
        // Confidence is the model's own judgement; a breakdown read from the templates says where it comes from instead.
        wiktionaryOnly
          ? h("span", { class: "badge engine", title: s.engineTitle.wiktionary }, s.engine.wiktionary)
          : h("span", { class: `badge ${w.confidence}` }, s.confidence[w.confidence])
      ),
      w.lemma && w.lemma.toLowerCase() !== w.word.toLowerCase() ? h("p", { class: "lemma", lang: state.ui }, `${s.lemma}: `, h("i", { lang: w.language }, w.lemma)) : null
    ),
    h(
      "div",
      { lang: state.ui },
      !w.is_word ? h("p", { class: "unsourced" }, s.notWord) : null,
      w.parts.length
        ? h(
            "ol",
            { class: "parts" },
            w.parts.map((p) =>
              h(
                "li",
                { class: "part", style: kindColor(p.kind) },
                h("div", { class: "kind" }, s.kinds[p.kind] || p.kind),
                h("div", { class: "segment", lang: w.language }, p.segment),
                h("div", { class: "origin" }, `${s.from} ${p.origin_language} `, h("i", {}, p.origin_form)),
                h("div", { class: "meaning" }, p.meaning)
              )
            )
          )
        : null,
      w.literal_meaning ? h("p", { class: "literal" }, h("small", {}, s.literal), `«${w.literal_meaning}»`) : null,
      w.definition ? [h("h3", {}, s.meaning), h("p", {}, w.definition)] : null,
      w.explanation ? [h("h3", {}, wiktionaryOnly ? s.etymology : s.explanation), h("p", {}, w.explanation)] : null,
      w.history.length
        ? [
            h("h3", {}, s.history),
            h(
              "ol",
              { class: "history" },
              w.history.map((st) =>
                h("li", {}, h("span", { class: "step" }, h("span", { class: "lang" }, st.language), h("span", { class: "form" }, st.form), st.gloss ? h("span", { class: "gloss" }, st.gloss) : null))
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

/** Copies the analysis as plain text, for notes or a class handout. */
async function copy(w, button) {
  const s = t();
  const lines = [
    `${w.word}${w.parts.length ? ` = ${w.parts.map((p) => p.segment).join(" + ")}` : ""}`,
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
  if (params.get("q")) {
    input.value = params.get("q");
    analyze(params.get("q"));
  } else {
    input.focus();
  }
});
