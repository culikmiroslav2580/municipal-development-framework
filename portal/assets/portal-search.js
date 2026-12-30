/* A local, deterministic Slovak search over the published HTML directory. */
(function () {
  "use strict";
  const fold = value => String(value ?? "").normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
  const words = value => fold(value).match(/[\p{L}\p{N}]+/gu) || [];
  const STOP = new Set(("a aj ale alebo ako ak bo bol bola boli bude budu budem by byt co ci da da sa " +
    "do ho ich i ja je jeho jej k kde ked kolko ku ma mat mi na nad najdem nas nasa nato ne nie o od " +
    "po pod podla pre preco pri rok roka roku s sa si sme ste su ta tak take tam ten to toho tu v vo " +
    "vy z za ze zit zije ziju handlova handlovu handlovej handlovou mesto mesta meste mestom " +
    "prosim by som chcem zistit hladam ukaz zobraz ziskat mozem moze mozeme mam maju").split(/\s+/));
  // Small, documented Slovak vocabulary. This is not a morphology engine or AI.
  const GROUPS = [
    ["obyvatel", "ludia", "ludi", "populac", "demograf"],
    ["rozpocet", "rozpoct", "hospodaren"],
    ["dotac", "grant", "eurofond", "vyzv", "vyzva"],
    ["termin", "lehot", "uzavier", "kalendar"],
    ["nezamestnan", "zamestnanost", "uchadzac", "prace", "praca"],
    ["byvan", "bytov", "byty", "domacnost"],
    ["opatrov", "odkazan", "ppo"],
    ["uzemn", "uzemi", "regulativ"],
    ["stavebn", "stavba", "stavby", "vystavb"],
    ["pozem", "parcela", "parcel"],
    ["opravnen", "narok", "splnat"],
    ["uver", "pozick"],
    ["investic", "investicn", "projekt"],
    ["zakon", "predpis", "legislativ"],
    ["dlh", "dlhy", "zadlzen"],
    ["geologi", "geologick"],
    ["itms", "itms21", "itms21plus"],
    ["rizik", "nebezpec"],
    ["zosuv", "zosuvu"],
    ["cestn", "cesta", "cesty"],
    ["infrastruktur"],
    ["kles", "pokles", "ubyt"],
  ];
  const CATEGORY_HINTS = {
    dotacie: ["dotac", "eurofond", "grant", "vyzv", "itms"],
    terminy: ["termin", "lehot", "kalendar", "uzavier"],
    projekty: ["projekt", "investic"],
    legislativa: ["zakon", "predpis", "legislativ"],
    nastroje: ["kalkul", "simulator"],
    zdroje: ["metodik", "zdroj", "dokaz"],
  };
  const isStem = (token, stem) => token === stem || (stem.length >= 4 && token.startsWith(stem));
  const groups = token => GROUPS.map((group, i) => group.some(stem => isStem(token, stem)) ? i : -1)
    .filter(i => i !== -1);
  function tokenStrength(query, candidate) {
    if (query === candidate) return 4;
    if (query.length >= 4 && candidate.length >= 4 &&
        (/^\p{L}+$/u.test(query) && /^\p{L}+$/u.test(candidate)) &&
        (candidate.startsWith(query) || query.startsWith(candidate))) return 3;
    const aliases = groups(query);
    if (aliases.length && groups(candidate).some(i => aliases.includes(i))) return 2;
    return 0;
  }
  function significant(query) {
    return [...new Set(words(query.slice(0, 160)).filter(t => !STOP.has(t)))];
  }
  function prepare(row) {
    return {...row, titleWords: words(row.title), keywordWords: words(row.keywords),
      descriptionWords: words(row.description), metaWords: words(row.meta)};
  }
  function fieldScore(token, candidates) {
    return candidates.reduce((score, word) => Math.max(score, tokenStrength(token, word)), 0);
  }
  function rank(records, query, category = "") {
    const trimmed = String(query ?? "").slice(0, 160).trim();
    const terms = significant(trimmed);
    if (trimmed && !terms.length) return [];
    return records.map((record, order) => {
      if (category && record.category !== category) return null;
      if (!terms.length) return {record, order, score: 0};
      let score = 0;
      for (const token of terms) {
        const best = Math.max(fieldScore(token, record.titleWords) * 10,
          fieldScore(token, record.keywordWords) * 6,
          fieldScore(token, record.descriptionWords) * 3,
          fieldScore(token, record.metaWords) * 2);
        if (!best) return null;
        score += best;
        if ((CATEGORY_HINTS[record.category] || []).some(stem => isStem(token, stem))) score += 12;
      }
      // A precise title or phrase outranks scattered matches, but not via fuzzy guesses.
      const joined = terms.join(" ");
      const title = record.titleWords.join(" ");
      if (title === joined) score += 100;
      else if ((" " + title + " ").includes(" " + joined + " ")) score += 24;
      return {record, score, order};
    }).filter(Boolean).sort((a, b) => b.score - a.score || a.order - b.order).map(r => r.record);
  }
  function readHash(hash, categories) {
    const params = new URLSearchParams(hash.replace(/^#/, ""));
    const category = params.get("oblast") || "";
    const query = (params.get("q") || "").slice(0, 160);
    return {query, category: categories.includes(category) ? category : ""};
  }
  function writeHash(query, category) {
    const params = new URLSearchParams();
    if (query.trim()) params.set("q", query.trim().slice(0, 160));
    if (category) params.set("oblast", category);
    return params.size ? "#" + params.toString() : "";
  }
  if (typeof module !== "undefined" && module.exports) {
    module.exports = {fold, words, significant, tokenStrength, prepare, rank, readHash, writeHash};
  }
  if (typeof document === "undefined") return;
  const form = document.getElementById("portal-search");
  if (!form) return;
  const input = document.getElementById("search-query");
  const category = document.getElementById("search-category");
  const clear = document.getElementById("search-clear");
  const list = document.getElementById("search-results");
  const count = document.getElementById("search-count");
  const empty = document.getElementById("search-empty");
  const more = document.getElementById("search-more");
  const heading = document.getElementById("search-results-title");
  const edit = document.getElementById("search-edit");
  const opts = [...category.options].map(option => option.value);
  const items = [...list.querySelectorAll("[data-search-result]")].map(el => prepare({
    el, title: el.querySelector("h3").textContent, keywords: el.dataset.keywords,
    description: el.querySelector(".search-description").textContent,
    meta: el.querySelector(".search-meta").textContent, category: el.dataset.category,
  }));
  const pageSize = 15;
  let results = items, shown = pageSize;
  function render() {
    const visible = new Set(results.slice(0, shown));
    for (const record of items) record.el.hidden = !visible.has(record);
    // Move existing, escaped DOM nodes, never inject a query or HTML from untrusted data.
    for (const record of results) list.appendChild(record.el);
    const n = Math.min(shown, results.length);
    count.textContent = results.length ? `Zobrazených ${n} z ${results.length} výsledkov` : "0 výsledkov";
    empty.hidden = results.length > 0;
    empty.textContent = input.value.trim() && significant(input.value).length === 0
      ? "Zadajte konkrétne slovo, napríklad rozpočet, byty alebo termín."
      : "Žiadny výsledok. Skúste kratší výraz, iné slovo alebo zrušte filter oblasti.";
    more.hidden = n >= results.length;
    clear.disabled = !input.value && !category.value;
  }
  function apply(save = false) {
    shown = pageSize;
    results = rank(items, input.value, category.value);
    if (save) {
      const hash = writeHash(input.value, category.value);
      if (location.hash !== hash) history.pushState(null, "", location.pathname + location.search + hash);
    }
    render();
  }
  function restore() {
    // Skip-link navigation must not reset an already visible search.
    if (location.hash && !/^#(?:q|oblast)=/.test(location.hash)) return;
    const state = readHash(location.hash, opts);
    input.value = state.query;
    category.value = state.category;
    apply();
  }
  function showResults() {
    heading.focus({preventScroll:true});
    heading.scrollIntoView({block:"start"});
  }
  form.addEventListener("submit", event => { event.preventDefault(); apply(true); showResults(); });
  edit.addEventListener("click", () => { input.focus({preventScroll:true}); input.scrollIntoView({block:"center"}); });
  edit.hidden = false;
  category.addEventListener("change", () => apply(true));
  input.addEventListener("input", () => { clear.disabled = !input.value && !category.value; });
  clear.addEventListener("click", () => { input.value = ""; category.value = ""; apply(true); input.focus(); });
  form.addEventListener("click", event => {
    const button = event.target.closest("[data-search-query]");
    if (!button) return;
    input.value = button.dataset.searchQuery;
    category.value = "";
    apply(true);
    showResults();
  });
  more.addEventListener("click", () => {
    const first = results[shown];
    shown += pageSize;
    render();
    if (first) first.el.querySelector("a").focus();
  });
  window.addEventListener("popstate", restore);
  window.addEventListener("hashchange", restore);
  form.hidden = false;
  if (location.hash && /^#(?:q|oblast)=/.test(location.hash)) restore();
  else apply();
})();
