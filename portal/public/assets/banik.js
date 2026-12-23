"use strict";
(() => {
  const form = document.getElementById("composer");
  const thread = document.getElementById("thread");
  const question = document.getElementById("question");
  const send = document.getElementById("send");
  const error = document.getElementById("error");
  const connection = document.getElementById("connection");
  const model = document.getElementById("use-model");
  let context = {}, busy = false, available = false, generation = 0;
  const text = (tag, value, parent, cls) => {
    const node = document.createElement(tag); node.textContent = String(value);
    if (cls) node.className = cls;
    if (parent) parent.append(node);
    return node;
  };
  const safeLink = (parent, label, url) => {
    try {
      const parsed = new URL(url);
      if (parsed.protocol !== "https:" || parsed.username || parsed.password) return;
      const link = text("a", label + " ↗", parent);
      link.href = parsed.href; link.target = "_blank"; link.rel = "noopener noreferrer";
    } catch (_) { /* no untrusted URL */ }
  };
  const message = (role, body) => {
    const entry = text("article", "", thread, "message " + role);
    text("span", role === "user" ? "Ty" : "Baník", entry, "sender");
    text("p", body, entry); thread.scrollTop = thread.scrollHeight; return entry;
  };
  const fmt = value => String(value).replace("T", " ");
  function renderHours(parent, label, hours) {
    if (!hours) return;
    if (Array.isArray(hours.intervals)) {
      let value = hours.intervals.length ? hours.intervals.map(pair => pair.join(" – ")).join(", ") : "Podľa rozpisu zatvorené";
      if (hours.status === "published_exception") value += " (zverejnená výnimka)";
      if (hours.scheduled_at !== null && hours.scheduled_at !== undefined) value += hours.scheduled_at ? " · v zadanom čase podľa rozpisu" : " · mimo rozpisu v zadanom čase";
      text("p", label + ": " + value, parent);
    } else {
      const labels = {date_required:"doplň dátum", outside_verified_period:"mimo overeného obdobia", special_hours_unverified:"sviatočný rozpis neoverený", hours_unverified:"hodiny neoverené"};
      text("p", label + ": " + (labels[hours.status] || "neoverené"), parent);
    }
  }
  function render(result) {
    const a = result.answer, d = a.details || {};
    const entry = message("assistant", a.message);
    for (const p of d.places || []) {
      const card = text("div", "", entry, "result-card");
      text("h3", p.name, card); text("p", p.address, card);
      renderHours(card, "Otváracie hodiny", p.hours);
      renderHours(card, "Kuchyňa", p.kitchen_hours);
      if (p.note) text("p", p.note, card);
      safeLink(card, "Mapa", p.map_url); text("span", " · ", card); safeLink(card, p.source_kind === "directory" ? "Verejný katalóg" : "Prevádzkovateľ / register", p.source_url);
      if (p.note_url) { text("span", " · ", card); safeLink(card, "Overiť podrobnosti", p.note_url); }
    }
    for (const j of d.journeys || []) {
      const card = text("div", "", entry, "result-card");
      text("h3", fmt(j.departure) + " → " + fmt(j.arrival), card);
      text("p", j.duration_minutes + " min · prestupy: " + j.transfers, card);
      for (const l of j.legs || []) text("p", l.train + " · " + l.origin + " " + fmt(l.departure) + " → " + l.destination + " " + fmt(l.arrival), card);
    }
    for (const j of d.departures || []) {
      const card = text("div", "", entry, "result-card");
      text("h3", "Linka " + j.line, card);
      text("p", j.origin + " " + j.departure + " → " + j.destination + " " + j.arrival, card);
      safeLink(card, "Cestovný poriadok", j.source);
    }
    for (const item of d.items || []) {
      const card = text("p", "", entry);
      safeLink(card, item.title, item.url); text("span", " · " + fmt(item.published_at), card);
    }
    if (d.links) for (const [k,v] of Object.entries(d.links)) {
      const labels = {planner:"Otvoriť CP",realtime_rail:"Poloha vlakov",bus_operator:"Autobusový dopravca"};
      if (labels[k]) safeLink(text("p", "", entry), labels[k], v);
    }
    if (d.source && typeof d.source === "string") safeLink(text("p", "", entry), "Zdroj rozpisu", d.source);
    if (d.license_url) safeLink(text("p", "", entry), "Licencia GTFS", d.license_url);
    if (a.required_context?.length) text("p", "Upresni: " + a.required_context.join(", "), entry);
    const interpreted = Object.entries(result.interpreted || {}).filter(([,v]) => v !== false).map(([k,v]) => ({day:"Dátum",after:"Čas",origin:"Odkiaľ",destination:"Kam",place:"Prevádzka",need:"Potreba",locality:"Lokalita",arrive_by:"Príchod"}[k] || k)+": "+v);
    if (interpreted.length) text("p", interpreted.join(" · "), entry, "meta");
    if (a.data_as_of) text("p","Dátový stav/kontrola: "+a.data_as_of,entry,"meta");
    if (a.suggestions?.length) {
      const row = text("div", "", entry, "follow-prompts");
      for (const prompt of a.suggestions) {
        const button = text("button", prompt, row, "prompt");
        button.type = "button";
        button.addEventListener("click", () => {question.value = prompt; question.focus();});
      }
    }
    if (result.model_status === "fallback") text("p","Model neodpovedal; použitý lokálny režim.",entry,"meta");
    if (result.model_status === "used") text("p","AI pomohla rozpoznať parametre. Fakty pochádzajú z uvedených zdrojov.",entry,"meta");
    if (result.model_status === "no_new_parameters") text("p","AI spracovala otázku; použité boli lokálne rozpoznané parametre.",entry,"meta");
    if (result.model_status === "disabled_or_not_applicable") text("p","AI nebola použitá pre túto otázku.",entry,"meta");
    if (a.sources?.length) {
      const details = text("details","",entry); text("summary","Zdroje",details);
      const list = text("ul","",details,"links"), seen = new Set();
      for (const s of a.sources) {
        if (!seen.has(s.url)) { safeLink(text("li","",list),s.name,s.url); seen.add(s.url); }
      }
    }
    thread.scrollTop = thread.scrollHeight;
  }
  function setBusy(value) { busy = value; send.disabled = busy || !available; send.textContent = busy ? "Spracúvam…" : "Odoslať ↑"; }
  async function connect() {
    try {
      const r = await fetch("/api/banik", {cache:"no-store"});
      if (!r.ok) throw Error();
      const data = await r.json();
      if (data.available !== true) throw Error();
      available = true; connection.textContent = data.mode === "preview" ? "Testovací web · online" : "Lokálny pilot · online";
      document.getElementById("model-control").hidden = !data.model_available;
      document.getElementById("model-note").hidden = !data.model_available;
      setBusy(false);
    } catch (_) {
      connection.textContent = "Pilot bez pripojeného backendu";
      error.textContent = "Chat zatiaľ nie je pripojený. Otvor testovaciu verziu alebo použi odkazy na zdroje nižšie.";
    }
  }
  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (busy || !available || !question.value.trim()) return;
    const q = question.value.trim(), fields = {};
    for (const k of ["day","after","origin","destination","place","need","locality"]) {
      const val = form.elements.namedItem(k).value.trim();
      if (val) fields[k] = val;
    }
    if (form.elements.namedItem("arrive_by").checked) fields.arrive_by = true;
    const use_model = model.checked, turn = ++generation;
    message("user", q); form.reset(); model.checked = false; error.textContent = ""; setBusy(true);
    try {
      const r = await fetch("/api/banik", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({question:q,filters:fields,context,use_model})});
      const data = await r.json();
      if (turn !== generation) return;
      if (!r.ok || !data.answer) throw Error(data.error || "Nepodarilo sa získať odpoveď.");
      context = data.context || {}; render(data);
    } catch (e) {
      if (turn === generation) error.textContent = e.message || "Pripojenie sa nepodarilo.";
    } finally { if (turn === generation) {setBusy(false); question.focus();} }
  });
  document.getElementById("reset").addEventListener("click", () => {
    generation++; context = {}; thread.replaceChildren();
    message("assistant", "Nový rozhovor. Čo potrebuješ zistiť?"); form.reset(); error.textContent = ""; setBusy(false); question.focus();
  });
  document.querySelectorAll(".prompt").forEach(button => button.addEventListener("click", () => {question.value = button.textContent; question.focus();}));
  connect();
})();
