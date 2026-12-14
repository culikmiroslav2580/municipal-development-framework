/* SPDX-License-Identifier: AGPL-3.0-only */
/* Interaktivní vrstva analytické publikace (progresivní rozšíření statického vydání).
 *
 * Skript jen vybírá, kreslí a vypisuje hodnoty, které připravil Python (publication/
 * edition_interactive.py) z ověřených exportů. Nic nepočítá: míry, mediány a kvartily jsou
 * v datech. Bez JavaScriptu zůstává celé vydání čitelné (statické grafy, tabulky, seznamy).
 * Žádné externí knihovny ani síťové požadavky. Licence: viz LICENSE-CODE.txt ve vydání.
 */
(function () {
  "use strict";
  var NS = "http://www.w3.org/2000/svg";
  var COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"];
  var MAX_EXTRA = 6;

  function el(tag, attrs, parent, svg) {
    var node = svg ? document.createElementNS(NS, tag) : document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        if (k === "text") node.textContent = attrs[k];
        else node.setAttribute(k, attrs[k]);
      });
    }
    if (parent) parent.appendChild(node);
    return node;
  }

  function fmt(v, digits) {
    if (v === null || v === undefined) return "údaj chybí";
    // Czech format without relying on the browser's locale data: 12 345,6 and − for minus.
    var parts = Math.abs(v).toFixed(digits).split(".");
    var whole = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, "\u00a0");
    var s = parts.length > 1 ? whole + "," + parts[1] : whole;
    return (v < 0 && Number(parts.join(".")) !== 0 ? "−" : "") + s;
  }

  function niceTicks(lo, hi, count) {
    if (lo === hi) { lo -= 1; hi += 1; }
    var span = hi - lo, step = Math.pow(10, Math.floor(Math.log10(span / count)));
    var err = (count * step) / span;
    if (err <= 0.15) step *= 10; else if (err <= 0.35) step *= 5; else if (err <= 0.75) step *= 2;
    var start = Math.floor(lo / step) * step, ticks = [];
    for (var t = start; t <= hi + step * 0.5; t += step) ticks.push(Math.round(t / step) * step);
    return ticks;
  }

  function uid(prefix) {
    uid.n = (uid.n || 0) + 1;
    return prefix + "-" + uid.n;
  }

  /* ------------------------------------------------------------ explorer */

  function Explorer(root) {
    this.root = root;
    this.cfg = JSON.parse(root.getAttribute("data-config"));
    this.data = window.LVD && LVD.data && LVD.data[this.cfg.dataset];
    if (!this.data) return;
    root.classList.add("is-ready");
    var nojs = root.querySelector(".lvd-nojs");
    if (nojs) nojs.remove();
    this.state = this.initialState();
    this.build();
    this.render();
  }

  Explorer.prototype.defaults = function () {
    var d = this.cfg.defaults;
    return {
      indicator: d.indicator,
      dims: Object.assign({}, d.dims || {}),
      entities: (d.entities || [this.data.highlight]).slice(),
      band: d.band || "",
      from: d.from || this.data.years[0],
      to: d.to || this.data.years[this.data.years.length - 1]
    };
  };

  Explorer.prototype.initialState = function () {
    var state = this.defaults();
    var key = "#" + this.root.id + "=";
    if (location.hash.indexOf(key) === 0) {
      try {
        var parts = decodeURIComponent(location.hash.slice(key.length)).split(";");
        var self = this;
        parts.forEach(function (p) {
          var kv = p.split(":"), k = kv[0], v = kv[1];
          if (k === "i" && self.cfg.indicators.indexOf(v) >= 0) state.indicator = v;
          else if (k === "e") state.entities = v.split(",").filter(function (c) {
            return self.data.entities[c];
          });
          else if (k === "b") state.band = self.data.groups[v] ? v : "";
          else if (k === "f") state.from = +v;
          else if (k === "t") state.to = +v;
          else if (k.indexOf("d.") === 0) state.dims[k.slice(2)] = v;
        });
        if (state.entities.indexOf(this.data.highlight) < 0) {
          state.entities.unshift(this.data.highlight);
        }
      } catch (e) { state = this.defaults(); }
    }
    return state;
  };

  Explorer.prototype.hash = function () {
    var s = this.state, dims = Object.keys(s.dims).map(function (k) {
      return "d." + k + ":" + s.dims[k];
    });
    return "#" + this.root.id + "=" + encodeURIComponent(
      ["i:" + s.indicator, "e:" + s.entities.join(","), "b:" + s.band, "f:" + s.from,
        "t:" + s.to].concat(dims).join(";"));
  };

  Explorer.prototype.variantKey = function (indicator, dims) {
    var ind = this.data.indicators[indicator];
    var keys = this.data.dims.map(function (d) { return dims[d.id]; });
    var exact = keys.join("|");
    if (ind.variants[exact]) return exact;
    for (var i = keys.length - 1; i >= 0; i--) {
      var alt = keys.slice(); alt[i] = "*";
      if (ind.variants[alt.join("|")]) return alt.join("|");
    }
    return null;
  };

  Explorer.prototype.optionAvailable = function (dimId, value) {
    var dims = Object.assign({}, this.state.dims);
    dims[dimId] = value;
    return this.variantKey(this.state.indicator, dims) !== null;
  };

  Explorer.prototype.fixDims = function () {
    var self = this;
    if (this.variantKey(this.state.indicator, this.state.dims)) return;
    this.data.dims.forEach(function (d) {
      if (self.variantKey(self.state.indicator, self.state.dims)) return;
      for (var i = 0; i < d.options.length; i++) {
        if (self.optionAvailable(d.id, d.options[i][0])) {
          self.state.dims[d.id] = d.options[i][0];
          if (self.variantKey(self.state.indicator, self.state.dims)) return;
        }
      }
    });
  };

  // Line-end labels must stay whole words: "F: počet obyvatel…" becomes "F" (the legend
  // carries the full name), "Skutečnost podle ČSÚ" becomes "Skutečnost".
  function shortLabel(text, max) {
    if (text.length <= max) return text;
    var code = /^([A-Z0-9]{1,3}):\s/.exec(text);
    if (code) return code[1];
    var cut = text.lastIndexOf(" ", max);
    return cut > 3 ? text.slice(0, cut) : text.slice(0, max - 1) + "…";
  }

  /* A collapsible settings panel opened by a button (S33 §1). The panel follows the button,
   * so opening it never moves content above the reader's position. Esc closes it. */
  function settings(root, toolbar, label) {
    var id = uid("nastaveni");
    var btn = el("button", { type: "button", class: "lvd-settings-btn", "aria-expanded": "false",
      "aria-controls": id }, toolbar);
    btn.innerHTML = '<span aria-hidden="true">⚙</span> ' + label;
    var panel = el("div", { class: "lvd-settings", id: id, hidden: "hidden" }, root);
    function set(open) {
      panel.hidden = !open;
      btn.setAttribute("aria-expanded", open ? "true" : "false");
      btn.classList.toggle("is-open", open);
    }
    btn.addEventListener("click", function () { set(panel.hidden); });
    panel.addEventListener("keydown", function (e) {
      if (e.key === "Escape") { set(false); btn.focus(); }
    });
    var close = el("button", { type: "button", class: "lvd-linkbtn lvd-close",
      text: "Zavřít nastavení" }, null);
    close.addEventListener("click", function () { set(false); btn.focus(); });
    return { panel: panel, button: btn, close: close, set: set };
  }

  Explorer.prototype.build = function () {
    var self = this, d = this.data, root = this.root;
    var intro = root.querySelector(".lvd-intro");
    this.maxExtra = this.cfg.maxExtra || MAX_EXTRA;

    // Always visible: the indicator and the settings button, then a one-line state summary.
    var toolbar = el("div", { class: "lvd-toolbar" }, root);
    var f1 = el("div", { class: "lvd-field lvd-main" }, toolbar);
    var idInd = uid("ind");
    el("label", { for: idInd, text: "Ukazatel" }, f1);
    this.indSelect = el("select", { id: idInd }, f1);
    this.cfg.indicators.forEach(function (key) {
      el("option", { value: key, text: d.indicators[key].label }, self.indSelect);
    });
    this.indSelect.addEventListener("change", function () {
      self.state.indicator = this.value; self.fixDims(); self.render();
    });
    var panelCtl = settings(root, toolbar, "Nastavení");
    this.current = el("p", { class: "lvd-current" }, root);
    this.currentText = el("span", null, this.current);
    var reset = el("button", { type: "button", class: "lvd-linkbtn", text: "Obnovit nastavení" }, null);
    reset.addEventListener("click", function () { self.state = self.defaults(); self.render(); });
    this.share = el("a", { class: "lvd-share", text: "Sdílet zobrazení" }, null);
    var tools = el("span", { class: "lvd-tools" }, this.current);
    tools.appendChild(reset);
    tools.appendChild(document.createTextNode(" · "));
    tools.appendChild(this.share);
    root.insertBefore(panelCtl.panel, null);

    var form = el("form", { class: "lvd-controls", "aria-label": "Nastavení grafu" },
      panelCtl.panel);
    form.addEventListener("submit", function (e) { e.preventDefault(); });

    this.dimInputs = {};
    d.dims.forEach(function (dim) {
      if (dim.options.length < 2) return;
      var fs = el("fieldset", { class: "lvd-field lvd-seg" }, form);
      el("legend", { text: dim.label }, fs);
      self.dimInputs[dim.id] = [];
      var name = uid("dim");
      dim.options.forEach(function (opt) {
        var lab = el("label", null, fs);
        var inp = el("input", { type: "radio", name: name, value: opt[0] }, lab);
        el("span", { text: opt[1] }, lab);
        inp.addEventListener("change", function () {
          self.state.dims[dim.id] = this.value; self.fixDims(); self.render();
        });
        self.dimInputs[dim.id].push(inp);
      });
    });

    if (Object.keys(d.groups).length) {
      var f2 = el("div", { class: "lvd-field" }, form);
      var idBand = uid("band");
      el("label", { for: idBand, text: "Srovnávací pásmo" }, f2);
      this.bandSelect = el("select", { id: idBand }, f2);
      el("option", { value: "", text: "bez pásma" }, this.bandSelect);
      Object.keys(d.groups).forEach(function (g) {
        el("option", { value: g, text: d.groups[g].label }, self.bandSelect);
      });
      this.bandSelect.addEventListener("change", function () {
        self.state.band = this.value; self.render();
      });
    }

    // Period as one compact row: "Období [od] – [do]".
    var f3 = el("fieldset", { class: "lvd-field lvd-period" }, form);
    el("legend", { text: "Období" }, f3);
    var idFrom = uid("from"), idTo = uid("to");
    el("label", { for: idFrom, class: "lvd-sr", text: "Od roku" }, f3);
    this.fromSelect = el("select", { id: idFrom }, f3);
    el("span", { "aria-hidden": "true", text: "–" }, f3);
    el("label", { for: idTo, class: "lvd-sr", text: "Do roku" }, f3);
    this.toSelect = el("select", { id: idTo }, f3);
    d.years.forEach(function (y) {
      el("option", { value: y, text: y }, self.fromSelect);
      el("option", { value: y, text: y }, self.toSelect);
    });
    this.fromSelect.addEventListener("change", function () {
      self.state.from = Math.min(+this.value, self.state.to); self.render();
    });
    this.toSelect.addEventListener("change", function () {
      self.state.to = Math.max(+this.value, self.state.from); self.render();
    });

    // Municipalities or scenarios: removable chips plus one "add" list instead of a long
    // checkbox group. Featured entities come first in the list.
    var fs4 = el("fieldset", { class: "lvd-field lvd-entities" }, form);
    el("legend", { text: this.cfg.entityLabel || "Obce v grafu" }, fs4);
    this.chips = el("ul", { class: "lvd-chips" }, fs4);
    var add = el("div", { class: "lvd-add" }, fs4);
    var idAdd = uid("add");
    el("label", { for: idAdd, text: "Přidat do grafu" }, add);
    this.addSelect = el("select", { id: idAdd }, add);
    this.addSelect.addEventListener("change", function () {
      if (this.value) self.toggle(this.value, true);
      this.value = "";
    });
    var foot = el("div", { class: "lvd-actions" }, form);
    foot.appendChild(panelCtl.close);

    this.message = el("p", { class: "lvd-message", role: "status" }, root);
    var fig = el("figure", { class: "lvd-figure" }, root);
    this.title = el("figcaption", { class: "lvd-title" }, fig);
    this.svg = el("svg", {
      class: "lvd-chart", role: "img", tabindex: "0", viewBox: "0 0 760 380",
      preserveAspectRatio: "xMidYMid meet"
    }, fig, true);
    this.tooltip = el("div", { class: "lvd-tooltip", hidden: "hidden" }, fig);
    this.legend = el("ul", { class: "lvd-legend" }, fig);
    this.live = el("p", { class: "lvd-live", "aria-live": "polite" }, fig);
    this.note = el("p", { class: "lvd-note" }, fig);
    // The explanatory text stays visible, below the chart instead of above it.
    if (intro) root.appendChild(intro);
    var details = el("details", { class: "lvd-table" }, root);
    el("summary", { text: "Tabulka hodnot zobrazených v grafu" }, details);
    this.tableWrap = el("div", { class: "table-wrap" }, details);
    this.bindPointer();
    // A static chart that answers the same question is replaced (it stays for print and
    // without JavaScript).
    Array.prototype.forEach.call(
      document.querySelectorAll('[data-enhanced-by="' + root.id + '"]'),
      function (n) { n.classList.add("is-replaced"); });
    var timer = null, lastWidth = fig.clientWidth;
    window.addEventListener("resize", function () {
      clearTimeout(timer);
      timer = setTimeout(function () {
        if (Math.abs(fig.clientWidth - lastWidth) > 20) { lastWidth = fig.clientWidth; self.render(); }
      }, 150);
    });
  };

  Explorer.prototype.toggle = function (code, on) {
    var list = this.state.entities, i = list.indexOf(code);
    this.message.textContent = "";
    if (on && i < 0) {
      if (list.length - 1 >= this.maxExtra) {
        this.message.textContent = "Najednou lze zobrazit nejvýše " + this.maxExtra +
          " dalších položek. Nejdřív některou odeberte.";
        this.syncControls();
        return;
      }
      list.push(code);
    } else if (!on && i >= 0 && code !== this.data.highlight) {
      list.splice(i, 1);
    }
    this.render();
    if (!on && this.addSelect) this.addSelect.focus();
  };

  Explorer.prototype.syncControls = function () {
    var self = this, s = this.state, d = this.data;
    this.indSelect.value = s.indicator;
    Object.keys(this.dimInputs).forEach(function (dim) {
      self.dimInputs[dim].forEach(function (inp) {
        inp.checked = s.dims[dim] === inp.value;
        inp.disabled = !self.optionAvailable(dim, inp.value);
        inp.parentNode.classList.toggle("is-disabled", inp.disabled);
      });
    });
    if (this.bandSelect) this.bandSelect.value = s.band;
    this.fromSelect.value = s.from;
    this.toSelect.value = s.to;

    this.chips.innerHTML = "";
    s.entities.forEach(function (c) {
      var li = el("li", null, self.chips);
      if (c === d.highlight) {
        el("span", { class: "lvd-chip is-fixed", text: d.entities[c] }, li);
        return;
      }
      var b = el("button", { type: "button", class: "lvd-chip",
        "aria-label": "Odebrat z grafu: " + d.entities[c] }, li);
      b.textContent = d.entities[c] + " ×";
      b.addEventListener("click", function () { self.toggle(c, false); });
    });
    this.addSelect.innerHTML = "";
    el("option", { value: "", text: "– vyberte –" }, this.addSelect);
    var rest = Object.keys(d.entities).filter(function (c) { return s.entities.indexOf(c) < 0; });
    var featured = d.featured.filter(function (c) { return rest.indexOf(c) >= 0; });
    var others = rest.filter(function (c) { return featured.indexOf(c) < 0; }).sort(function (a, b) {
      return d.entities[a].localeCompare(d.entities[b], "cs");
    });
    [[featured, others.length ? "Nabízené" : ""], [others, "Další obce ze srovnání"]].forEach(
      function (grp) {
        if (!grp[0].length) return;
        var parent = grp[1] ? el("optgroup", { label: grp[1] }, self.addSelect) : self.addSelect;
        grp[0].forEach(function (c) { el("option", { value: c, text: d.entities[c] }, parent); });
      });
    this.addSelect.disabled = rest.length === 0;

    // One-line summary of the current state (indicator, unit and period are in the chart title).
    var names = s.entities.map(function (c) { return d.entities[c]; });
    var bits = [names.length > 4 ? names[0] + " a " + (names.length - 1) + " další" +
      (names.length - 1 >= 5 ? "ch" : "") + " (seznam v legendě)" : names.join(", ")];
    d.dims.forEach(function (dim) {
      if (dim.options.length < 2) return;
      dim.options.forEach(function (o) {
        if (o[0] === s.dims[dim.id] && self.dimInputs[dim.id] &&
          !self.dimInputs[dim.id].every(function (i) { return i.disabled || i.value === o[0]; })) {
          bits.push(o[1]);
        }
      });
    });
    if (s.band && d.groups[s.band]) bits.push("pásmo: " + d.groups[s.band].short);
    this.currentText.textContent = bits.join(" · ") + " ";
    this.share.setAttribute("href", this.hash());
  };

  Explorer.prototype.series = function () {
    var s = this.state, d = this.data, key = this.variantKey(s.indicator, s.dims);
    if (!key) return null;
    var v = d.indicators[s.indicator].variants[key];
    var i0 = d.years.indexOf(s.from), i1 = d.years.indexOf(s.to);
    var years = d.years.slice(i0, i1 + 1);
    var styles = d.styles || {};
    var lines = s.entities.map(function (code) {
      var vals = (v.values[code] || []).slice(i0, i1 + 1);
      return {
        code: code, name: d.entities[code], values: vals, color: COLORS[0],
        main: code === d.highlight, dash: styles[code] === "dash"
      };
    });
    var colorIndex = 1;
    lines.forEach(function (l) {
      if (!l.main) { l.color = COLORS[colorIndex % 7]; colorIndex += 1; }
    });
    var bandData = null;
    if (s.band && v.bands && v.bands[s.band]) {
      var b = v.bands[s.band];
      bandData = {
        median: b.median.slice(i0, i1 + 1), q1: b.q1.slice(i0, i1 + 1),
        q3: b.q3.slice(i0, i1 + 1), n: b.n.slice(i0, i1 + 1), label: d.groups[s.band].short
      };
    }
    return { years: years, lines: lines, band: bandData, unit: v.unit, digits: v.digits,
      zero: d.indicators[s.indicator].zero !== false };
  };

  Explorer.prototype.render = function () {
    this.fixDims();
    this.syncControls();
    var data = this.series(), svg = this.svg;
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    this.legend.innerHTML = "";
    this.tooltip.hidden = true;
    var ind = this.data.indicators[this.state.indicator];
    if (!data) {
      this.message.textContent = "Pro tuto kombinaci nastavení nejsou data.";
      this.title.textContent = ind.label;
      this.tableWrap.innerHTML = "";
      return;
    }
    var all = [];
    data.lines.forEach(function (l) { l.values.forEach(function (v) { if (v !== null) all.push(v); }); });
    if (data.band) {
      ["q1", "q3", "median"].forEach(function (k) {
        data.band[k].forEach(function (v) { if (v !== null) all.push(v); });
      });
    }
    this.title.textContent = ind.label + " (" + data.unit + "), " + data.years[0] + "–" +
      data.years[data.years.length - 1];
    if (!all.length) {
      this.message.textContent = "Pro vybrané obce a roky nejsou v datech žádné hodnoty.";
      this.tableWrap.innerHTML = "";
      this.note.textContent = "";
      return;
    }
    var missing = data.lines.filter(function (l) {
      return l.values.every(function (v) { return v === null; });
    }).map(function (l) { return l.name; });
    this.message.textContent = missing.length ?
      "Bez údajů pro tento ukazatel: " + missing.join(", ") + "." : "";
    var lo = Math.min.apply(null, all), hi = Math.max.apply(null, all);
    if (data.zero) { lo = Math.min(lo, 0); hi = Math.max(hi, 0); }
    var ticks = niceTicks(lo, hi, 5);
    lo = Math.min(lo, ticks[0]); hi = Math.max(hi, ticks[ticks.length - 1]);
    // Draw at the real width so that text stays readable on phones (12 px at scale 1).
    var avail = Math.round((this.svg.parentNode && this.svg.parentNode.clientWidth) || 760);
    var W = Math.max(300, Math.min(760, avail)), narrow = W < 520;
    var H = narrow ? 300 : 380;
    var m = narrow ? { l: 46, r: 92, t: 12, b: 30 } : { l: 70, r: 150, t: 14, b: 34 };
    // The left margin grows with the longest axis number so that "30 000" is never cut off.
    var longest = Math.max.apply(null, ticks.map(function (t) { return fmt(t, 0).length; }));
    m.l = Math.max(m.l, longest * 7 + 14);
    var maxLabel = narrow ? 12 : 22;
    svg.setAttribute("viewBox", "0 0 " + W + " " + H);
    this.width = W;
    var n = data.years.length;
    var x = function (i) { return m.l + (n === 1 ? 0 : (i * (W - m.l - m.r)) / (n - 1)); };
    var y = function (v) { return m.t + ((hi - v) * (H - m.t - m.b)) / (hi - lo); };
    this.geom = { x: x, y: y, data: data, m: m, W: W, H: H };
    var axes = el("g", { class: "lvd-axes" }, svg, true);
    ticks.forEach(function (t) {
      el("line", { x1: m.l, x2: W - m.r, y1: y(t), y2: y(t), class: t === 0 ? "zero" : "grid" },
        axes, true);
      el("text", { x: m.l - 8, y: y(t) + 4, "text-anchor": "end", text: fmt(t, 0) }, axes, true);
    });
    var step = n > 30 ? 10 : n > 12 ? (narrow ? 10 : 5) : n > 6 ? 2 : 1;
    // Keep endpoint labels and use the rendered text widths to space interior labels.
    function yearLabel(i) {
      return el("text", { x: x(i), y: H - 10, "text-anchor": "middle",
        class: "lvd-year-tick", text: data.years[i] }, axes, true);
    }
    var firstYear = yearLabel(0);
    if (n > 1) {
      var lastYear = yearLabel(n - 1);
      var padding = 8;
      var previousRight = x(0) + firstYear.getComputedTextLength() / 2;
      var lastLeft = x(n - 1) - lastYear.getComputedTextLength() / 2;
      for (var i = 1; i < n - 1; i++) {
        if (data.years[i] % step !== 0) continue;
        var label = yearLabel(i);
        var half = label.getComputedTextLength() / 2;
        if (x(i) - half < previousRight + padding || x(i) + half > lastLeft - padding) {
          axes.removeChild(label);
        } else {
          previousRight = x(i) + half;
        }
      }
      axes.appendChild(lastYear);
    }
    function pathFor(vals) {
      var d = "", pen = false;
      vals.forEach(function (v, i) {
        if (v === null) { pen = false; return; }
        d += (pen ? "L" : "M") + x(i).toFixed(1) + " " + y(v).toFixed(1);
        pen = true;
      });
      return d;
    }
    if (data.band) {
      var top = "", bottom = "";
      var segs = [], cur = [];
      data.years.forEach(function (_, i) {
        if (data.band.q1[i] === null || data.band.q3[i] === null) {
          if (cur.length) segs.push(cur); cur = [];
        } else cur.push(i);
      });
      if (cur.length) segs.push(cur);
      segs.forEach(function (seg) {
        top = seg.map(function (i, k) {
          return (k ? "L" : "M") + x(i).toFixed(1) + " " + y(data.band.q3[i]).toFixed(1);
        }).join("");
        bottom = seg.slice().reverse().map(function (i) {
          return "L" + x(i).toFixed(1) + " " + y(data.band.q1[i]).toFixed(1);
        }).join("");
        el("path", { d: top + bottom + "Z", class: "lvd-band" }, svg, true);
      });
      el("path", { d: pathFor(data.band.median), class: "lvd-median" }, svg, true);
    }
    var labels = [];
    data.lines.forEach(function (l) {
      var p = el("path", { d: pathFor(l.values), class: "lvd-line" + (l.main ? " main" : ""),
        stroke: l.color }, svg, true);
      if (l.dash) p.setAttribute("stroke-dasharray", "6 4");
      var last = -1;
      l.values.forEach(function (v, i) { if (v !== null) last = i; });
      if (last >= 0) labels.push({ y: y(l.values[last]), text: l.name, color: l.color,
        x: x(last) });
      l.values.forEach(function (v, i) {
        var prev = i > 0 ? l.values[i - 1] : null, next = i < n - 1 ? l.values[i + 1] : null;
        if (v !== null && prev === null && next === null) {
          el("circle", { cx: x(i), cy: y(v), r: 3.5, fill: l.color }, svg, true);
        }
      });
    });
    if (data.band) {
      var lastB = -1;
      data.band.median.forEach(function (v, i) { if (v !== null) lastB = i; });
      if (lastB >= 0) labels.push({ y: y(data.band.median[lastB]), x: x(lastB),
        text: "medián " + data.band.label, color: "#666666" });
    }
    // A line that ends before the last year (observed values next to scenarios) is labelled at
    // its end point, not at the right edge, so that no leader suggests a continuation.
    var inner = labels.filter(function (lab) { return lab.x < W - m.r - 2; });
    labels = labels.filter(function (lab) { return lab.x >= W - m.r - 2; });
    inner.forEach(function (lab) {
      var name = shortLabel(lab.text, maxLabel);
      el("text", { x: lab.x - 4, y: lab.y + 20, "text-anchor": "end", class: "lvd-label",
        text: name }, svg, true);
    });
    labels.sort(function (a, b) { return a.y - b.y; });
    for (var i = 1; i < labels.length; i++) {
      if (labels[i].y - labels[i - 1].y < 13) labels[i].y = labels[i - 1].y + 13;
    }
    labels.forEach(function (lab) {
      var name = shortLabel(lab.text, maxLabel);
      el("text", { x: W - m.r + 8, y: lab.y + 4, class: "lvd-label", text: name }, svg, true);
      el("line", { x1: lab.x + 3, x2: W - m.r + 5, y1: lab.y, y2: lab.y, stroke: lab.color,
        class: "lvd-leader" }, svg, true);
    });
    this.cursor = el("g", { class: "lvd-cursor", visibility: "hidden" }, svg, true);
    data.lines.forEach(function (l) {
      var item = el("li", null, this.legend);
      var sw = el("span", { class: "lvd-swatch" + (l.dash ? " dash" : ""), "aria-hidden": "true" },
        item);
      sw.style.borderColor = l.color;
      item.appendChild(document.createTextNode(l.name));
    }, this);
    if (data.band) {
      var bi = el("li", null, this.legend);
      el("span", { class: "lvd-swatch band", "aria-hidden": "true" }, bi);
      bi.appendChild(document.createTextNode(
        this.data.groups[this.state.band].label + ": medián a prostřední polovina obcí"));
    }
    var notes = [];
    if (!data.zero && lo > 0) notes.push("Svislá osa nezačíná nulou.");
    notes.push("Zdroj: " + this.data.source);
    this.note.textContent = notes.join(" ");
    svg.setAttribute("aria-label", this.title.textContent + ". " + this.summary(data) +
      " Přesné hodnoty jsou v tabulce pod grafem; šipkami doleva a doprava lze procházet roky.");
    this.table(data);
  };

  Explorer.prototype.summary = function (data) {
    var parts = data.lines.map(function (l) {
      var first = null, last = null, fy, ly;
      l.values.forEach(function (v, i) {
        if (v === null) return;
        if (first === null) { first = v; fy = data.years[i]; }
        last = v; ly = data.years[i];
      });
      if (first === null) return l.name + ": bez údajů";
      return l.name + " " + fmt(first, data.digits) + " (" + fy + ") a " +
        fmt(last, data.digits) + " (" + ly + ")";
    });
    return parts.join("; ") + ".";
  };

  Explorer.prototype.table = function (data) {
    var wrap = this.tableWrap;
    wrap.innerHTML = "";
    var t = el("table", null, wrap);
    el("caption", { text: this.title.textContent }, t);
    var head = el("tr", null, el("thead", null, t));
    el("th", { scope: "col", text: "Rok" }, head);
    data.lines.forEach(function (l) { el("th", { scope: "col", class: "num", text: l.name }, head); });
    if (data.band) {
      ["medián", "1. kvartil", "3. kvartil", "počet obcí"].forEach(function (h) {
        el("th", { scope: "col", class: "num", text: h + " (" + data.band.label + ")" }, head);
      });
    }
    var body = el("tbody", null, t);
    data.years.forEach(function (yr, i) {
      var tr = el("tr", null, body);
      el("th", { scope: "row", text: yr }, tr);
      data.lines.forEach(function (l) {
        el("td", { class: "num", text: fmt(l.values[i], data.digits) }, tr);
      });
      if (data.band) {
        el("td", { class: "num", text: fmt(data.band.median[i], data.digits) }, tr);
        el("td", { class: "num", text: fmt(data.band.q1[i], data.digits) }, tr);
        el("td", { class: "num", text: fmt(data.band.q3[i], data.digits) }, tr);
        el("td", { class: "num", text: fmt(data.band.n[i], 0) }, tr);
      }
    });
  };

  Explorer.prototype.showYear = function (i) {
    var g = this.geom;
    if (!g) return;
    var data = g.data, n = data.years.length;
    i = Math.max(0, Math.min(n - 1, i));
    this.cursorIndex = i;
    var c = this.cursor;
    while (c.firstChild) c.removeChild(c.firstChild);
    c.setAttribute("visibility", "visible");
    el("line", { x1: g.x(i), x2: g.x(i), y1: g.m.t, y2: g.H - g.m.b, class: "lvd-crosshair" }, c,
      true);
    var rows = [];
    data.lines.forEach(function (l) {
      var v = l.values[i];
      if (v !== null) {
        el("circle", { cx: g.x(i), cy: g.y(v), r: 4.5, fill: l.color, class: "lvd-dot" }, c, true);
      }
      rows.push([l.name, fmt(v, data.digits), l.color]);
    });
    if (data.band) rows.push(["medián " + data.band.label, fmt(data.band.median[i], data.digits),
      "#666666"]);
    var tip = this.tooltip;
    tip.innerHTML = "";
    el("strong", { text: String(data.years[i]) }, tip);
    var ul = el("ul", null, tip);
    rows.forEach(function (r) {
      var li = el("li", null, ul);
      var sw = el("span", { class: "lvd-swatch", "aria-hidden": "true" }, li);
      sw.style.borderColor = r[2];
      li.appendChild(document.createTextNode(r[0] + ": " + r[1]));
    });
    tip.hidden = false;
    var box = this.svg.getBoundingClientRect(), fig = this.svg.parentNode.getBoundingClientRect();
    var px = (g.x(i) / g.W) * box.width + (box.left - fig.left);
    tip.style.left = Math.max(0, Math.min(px + 12, fig.width - 220)) + "px";
    tip.style.top = (box.top - fig.top + 8) + "px";
    this.live.textContent = data.years[i] + ": " + rows.map(function (r) {
      return r[0] + " " + r[1];
    }).join(", ") + ".";
  };

  Explorer.prototype.hideYear = function () {
    if (this.cursor) this.cursor.setAttribute("visibility", "hidden");
    this.tooltip.hidden = true;
  };

  Explorer.prototype.bindPointer = function () {
    var self = this, svg = this.svg;
    function indexAt(evt) {
      var g = self.geom;
      if (!g) return null;
      var box = svg.getBoundingClientRect();
      var vx = ((evt.clientX - box.left) / box.width) * g.W;
      var n = g.data.years.length;
      var i = Math.round(((vx - g.m.l) * (n - 1)) / (g.W - g.m.l - g.m.r));
      return Math.max(0, Math.min(n - 1, i));
    }
    svg.addEventListener("pointermove", function (e) {
      var i = indexAt(e);
      if (i !== null) self.showYear(i);
    });
    svg.addEventListener("pointerdown", function (e) {
      var i = indexAt(e);
      if (i !== null) self.showYear(i);
    });
    svg.addEventListener("pointerleave", function (e) {
      if (e.pointerType === "mouse") self.hideYear();
    });
    svg.addEventListener("blur", function () { self.hideYear(); });
    svg.addEventListener("keydown", function (e) {
      if (!self.geom) return;
      var n = self.geom.data.years.length;
      var i = self.cursorIndex === undefined ? n - 1 : self.cursorIndex;
      if (e.key === "ArrowLeft") i -= 1;
      else if (e.key === "ArrowRight") i += 1;
      else if (e.key === "Home") i = 0;
      else if (e.key === "End") i = n - 1;
      else if (e.key === "Escape") { self.hideYear(); return; }
      else return;
      e.preventDefault();
      self.showYear(i);
    });
  };

  /* ------------------------------------------------------------ map */

  var STATUS_LABEL = {
    unresolved: "s nevyřešenou podstatnou podmínkou",
    conditional: "bez zjištěné nevyřešené podmínky (připravenost neověřena)",
    not_assessed: "kapacita neposuzována"
  };
  var TYPE_LABEL = { developable: "zastavitelná plocha", transformation: "plocha přestavby" };

  function AreaMap(root) {
    this.root = root;
    this.data = window.LVD && LVD.data && LVD.data.mapa;
    if (!this.data) return;
    root.classList.add("is-ready");
    var nojs = root.querySelector(".lvd-nojs");
    if (nojs) nojs.remove();
    this.view = { x: 0, y: 0, w: this.data.width, h: this.data.height };
    this.filters = { settlement: "", type: "", status: { unresolved: true, conditional: true,
      not_assessed: true } };
    this.build();
    this.applyFilters();
    var m = /^#mapa-(.+)$/.exec(location.hash);
    if (m) this.select(decodeURIComponent(m[1]), false);
  }

  AreaMap.prototype.build = function () {
    var self = this, d = this.data, root = this.root;
    var toolbar = el("form", { class: "lvd-toolbar", "aria-label": "Výběr na mapě" }, root);
    toolbar.addEventListener("submit", function (e) { e.preventDefault(); });
    var panelCtl = settings(root, toolbar, "Filtry a vrstvy");
    var form = el("form", { class: "lvd-controls", "aria-label": "Filtry a vrstvy mapy" },
      panelCtl.panel);
    form.addEventListener("submit", function (e) { e.preventDefault(); });
    var settlements = [];
    d.areas.forEach(function (a) { if (settlements.indexOf(a.settlement) < 0) settlements.push(a.settlement); });
    settlements.sort(function (a, b) { return a.localeCompare(b, "cs"); });

    var f1 = el("div", { class: "lvd-field" }, toolbar);
    toolbar.insertBefore(f1, panelCtl.button);
    var idS = uid("cast");
    el("label", { for: idS, text: "Místní část" }, f1);
    this.settlementSelect = el("select", { id: idS }, f1);
    el("option", { value: "", text: "všechny" }, this.settlementSelect);
    settlements.forEach(function (s) { el("option", { value: s, text: s }, self.settlementSelect); });
    this.settlementSelect.addEventListener("change", function () {
      self.filters.settlement = this.value; self.applyFilters(true);
    });

    var f2 = el("div", { class: "lvd-field" }, form);
    var idT = uid("typ");
    el("label", { for: idT, text: "Druh plochy" }, f2);
    this.typeSelect = el("select", { id: idT }, f2);
    [["", "všechny"], ["developable", "zastavitelné plochy"],
      ["transformation", "plochy přestavby"]].forEach(function (o) {
      el("option", { value: o[0], text: o[1] }, self.typeSelect);
    });
    this.typeSelect.addEventListener("change", function () {
      self.filters.type = this.value; self.applyFilters(false);
    });

    var f3 = el("fieldset", { class: "lvd-field lvd-radios" }, form);
    el("legend", { text: "Stav podmínek" }, f3);
    Object.keys(STATUS_LABEL).forEach(function (k) {
      var lab = el("label", null, f3);
      var inp = el("input", { type: "checkbox", value: k, checked: "checked" }, lab);
      el("span", { class: "lvd-key status-" + k, "aria-hidden": "true" }, lab);
      lab.appendChild(document.createTextNode(" " + STATUS_LABEL[k]));
      inp.addEventListener("change", function () {
        self.filters.status[k] = this.checked; self.applyFilters(false);
      });
    });

    var f4 = el("fieldset", { class: "lvd-field lvd-radios" }, form);
    el("legend", { text: "Vrstvy" }, f4);
    this.layerNodes = {};
    Object.keys(d.layers).forEach(function (k) {
      var lab = el("label", null, f4);
      var inp = el("input", { type: "checkbox", value: k }, lab);
      if (k === "built") inp.checked = true;
      el("span", { class: "lvd-key layer-" + k, "aria-hidden": "true" }, lab);
      lab.appendChild(document.createTextNode(" " + d.layers[k].label));
      inp.addEventListener("change", function () {
        self.layerNodes[k].setAttribute("visibility", this.checked ? "visible" : "hidden");
      });
      self.layerInputs = self.layerInputs || {};
      self.layerInputs[k] = inp;
    });

    var f5 = el("div", { class: "lvd-field" }, toolbar);
    toolbar.insertBefore(f5, panelCtl.button);
    var idA = uid("plocha");
    el("label", { for: idA, text: "Plocha" }, f5);
    this.areaSelect = el("select", { id: idA }, f5);
    this.areaSelect.addEventListener("change", function () {
      if (this.value) self.select(this.value, true);
    });

    el("div", { class: "lvd-actions" }, form).appendChild(panelCtl.close);
    root.insertBefore(panelCtl.panel, null);

    var wrap = el("div", { class: "lvd-mapwrap" }, root);
    var stage = el("div", { class: "lvd-mapstage" }, wrap);
    // Map buttons sit on the map. Dragging pans with a mouse or pen; a finger scrolls the page,
    // so touch users pan and zoom with the buttons (S33 §4).
    var actions = el("div", { class: "lvd-mapbtns", role: "group", "aria-label": "Ovládání mapy" },
      stage);
    function pan(dx, dy) {
      return function () {
        self.view.x += self.view.w * dx; self.view.y += self.view.h * dy; self.updateView();
      };
    }
    [["+", "Přiblížit", function () { self.zoom(0.6); }],
      ["−", "Oddálit", function () { self.zoom(1 / 0.6); }],
      ["←", "Posunout mapu doleva", pan(-0.25, 0)],
      ["→", "Posunout mapu doprava", pan(0.25, 0)],
      ["↑", "Posunout mapu nahoru", pan(0, -0.25)],
      ["↓", "Posunout mapu dolů", pan(0, 0.25)],
      ["⤢", "Zobrazit celou obec", function () { self.reset(); }]].forEach(function (b) {
      var btn = el("button", { type: "button", "aria-label": b[1], title: b[1] }, actions);
      btn.textContent = b[0];
      btn.addEventListener("click", b[2]);
    });
    this.svg = el("svg", { class: "lvd-mapsvg", tabindex: "0", role: "img",
      "aria-label": "Mapa ploch územního plánu umožňujících bydlení. Plochu vyberte v seznamu " +
        "Plocha nebo kliknutím; šipkami mapu posunete, klávesami plus a minus přiblížíte." },
    stage, true);
    var defs = el("defs", null, this.svg, true);
    var pat = el("pattern", { id: "lvd-hatch", width: 24, height: 24,
      patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" }, defs, true);
    el("rect", { width: 24, height: 24, fill: "#f47230" }, pat, true);
    el("line", { x1: 0, y1: 0, x2: 0, y2: 24, stroke: "#ffffff", "stroke-width": 8 }, pat, true);
    this.layerNodes = {};
    ["soil", "q100", "built"].forEach(function (k) {
      var g = el("path", { d: d.layers[k].d, class: "lvd-layer layer-" + k }, self.svg, true);
      g.setAttribute("visibility", k === "built" ? "visible" : "hidden");
      self.layerNodes[k] = g;
    });
    var order = ["soil", "q100", "built"];
    order.forEach(function (k) {
      if (self.layerInputs && self.layerInputs[k]) {
        self.layerNodes[k].setAttribute("visibility", self.layerInputs[k].checked ? "visible" :
          "hidden");
      }
    });
    this.areaNodes = {};
    var gAreas = el("g", { class: "lvd-areas" }, this.svg, true);
    d.areas.forEach(function (a) {
      var p = el("path", { d: a.d, class: "lvd-area status-" + a.status, "data-id": a.id },
        gAreas, true);
      el("title", { text: a.id + " – " + a.settlement + ", " + TYPE_LABEL[a.type] + ", " +
        STATUS_LABEL[a.status] }, p, true);
      p.addEventListener("click", function () { self.select(a.id, true); });
      self.areaNodes[a.id] = p;
    });
    var gLab = el("g", { class: "lvd-maplabels" }, this.svg, true);
    d.labels.forEach(function (l) {
      el("text", { x: l.x, y: l.y - 250, "text-anchor": "middle", text: l.name }, gLab, true);
    });
    this.scale = el("g", { class: "lvd-scale" }, this.svg, true);
    this.panel = el("div", { class: "lvd-panel", "aria-live": "polite", tabindex: "-1" }, wrap);
    this.panel.innerHTML = "<p>Vyberte plochu v mapě nebo v seznamu <strong>Plocha</strong>." +
      " Podrobnosti se zobrazí zde.</p>";
    this.bindPanZoom();
    this.updateView();
  };

  AreaMap.prototype.visible = function (a) {
    var f = this.filters;
    return (!f.settlement || a.settlement === f.settlement) && (!f.type || a.type === f.type) &&
      f.status[a.status];
  };

  AreaMap.prototype.applyFilters = function (fit) {
    var self = this, shown = [];
    this.data.areas.forEach(function (a) {
      var on = self.visible(a);
      self.areaNodes[a.id].setAttribute("visibility", on ? "visible" : "hidden");
      if (on) shown.push(a);
    });
    this.areaSelect.innerHTML = "";
    el("option", { value: "", text: shown.length ? "– vyberte plochu (" + shown.length + ") –" :
      "žádná plocha neodpovídá výběru" }, this.areaSelect);
    var groups = {};
    shown.forEach(function (a) {
      if (!groups[a.settlement]) {
        groups[a.settlement] = el("optgroup", { label: a.settlement }, self.areaSelect);
      }
      el("option", { value: a.id, text: a.id + " (" + TYPE_LABEL[a.type] + ")" },
        groups[a.settlement]);
    });
    if (fit && shown.length) this.fit(shown);
    if (!shown.length) fit = false;
  };

  AreaMap.prototype.fit = function (areas) {
    var xs = areas.map(function (a) { return a.x; }), ys = areas.map(function (a) { return a.y; });
    var pad = 900;
    var x0 = Math.min.apply(null, xs) - pad, x1 = Math.max.apply(null, xs) + pad;
    var y0 = Math.min.apply(null, ys) - pad, y1 = Math.max.apply(null, ys) + pad;
    var ratio = this.data.width / this.data.height;
    var w = Math.max(x1 - x0, (y1 - y0) * ratio, 1500), h = w / ratio;
    this.view = { x: (x0 + x1) / 2 - w / 2, y: (y0 + y1) / 2 - h / 2, w: w, h: h };
    this.updateView();
  };

  AreaMap.prototype.select = function (id, focusPanel) {
    var a = null;
    this.data.areas.forEach(function (x) { if (x.id === id) a = x; });
    if (!a) return;
    Object.keys(this.areaNodes).forEach(function (k) {
      this.areaNodes[k].classList.toggle("is-selected", k === id);
    }, this);
    this.areaSelect.value = this.visible(a) ? id : "";
    var source = document.getElementById("plocha-" + id);
    this.panel.innerHTML = "";
    if (source) {
      var body = source.querySelector(".area-body");
      var h = el("h3", { text: source.querySelector("summary").textContent }, this.panel);
      h.setAttribute("tabindex", "-1");
      if (body) this.panel.appendChild(body.cloneNode(true));
      var more = el("p", { class: "ids" }, this.panel);
      el("a", { href: "#plocha-" + id, text: "Tytéž údaje v seznamu ploch pod mapou" }, more);
    }
    if (history.replaceState) history.replaceState(null, "", "#mapa-" + encodeURIComponent(id));
    var w = Math.min(this.view.w, 4000), ratio = this.data.width / this.data.height;
    this.view = { x: a.x - w / 2, y: a.y - w / ratio / 2, w: w, h: w / ratio };
    this.updateView();
    if (focusPanel) this.panel.focus();
  };

  AreaMap.prototype.zoom = function (factor, cx, cy) {
    var v = this.view;
    cx = cx === undefined ? v.x + v.w / 2 : cx;
    cy = cy === undefined ? v.y + v.h / 2 : cy;
    var w = Math.max(600, Math.min(this.data.width * 1.2, v.w * factor));
    var h = w * (v.h / v.w);
    this.view = { x: cx - ((cx - v.x) * w) / v.w, y: cy - ((cy - v.y) * h) / v.h, w: w, h: h };
    this.updateView();
  };

  AreaMap.prototype.reset = function () {
    this.view = { x: 0, y: 0, w: this.data.width, h: this.data.height };
    this.updateView();
  };

  AreaMap.prototype.updateView = function () {
    var v = this.view;
    this.svg.setAttribute("viewBox", [v.x, v.y, v.w, v.h].map(function (n) {
      return Math.round(n);
    }).join(" "));
    var s = this.scale;
    while (s.firstChild) s.removeChild(s.firstChild);
    var len = v.w > 8000 ? 2000 : v.w > 3000 ? 1000 : v.w > 1500 ? 500 : 200;
    var x0 = v.x + v.w * 0.04, y0 = v.y + v.h * 0.95, k = v.w / 760;
    el("line", { x1: x0, x2: x0 + len, y1: y0, y2: y0, "stroke-width": 3 * k }, s, true);
    el("text", { x: x0 + len / 2, y: y0 - 6 * k, "text-anchor": "middle",
      "font-size": 12 * k, text: len >= 1000 ? len / 1000 + " km" : len + " m" }, s, true);
    this.svg.style.setProperty("--k", k);
  };

  AreaMap.prototype.bindPanZoom = function () {
    var self = this, svg = this.svg, drag = null;
    function toMap(evt) {
      var box = svg.getBoundingClientRect(), v = self.view;
      var scale = Math.max(v.w / box.width, v.h / box.height);
      var offX = (box.width - v.w / scale) / 2, offY = (box.height - v.h / scale) / 2;
      return { x: v.x + (evt.clientX - box.left - offX) * scale,
        y: v.y + (evt.clientY - box.top - offY) * scale, scale: scale };
    }
    svg.addEventListener("pointerdown", function (e) {
      if (e.pointerType === "touch") return;
      if (e.target.classList && e.target.classList.contains("lvd-area")) return;
      drag = { x: e.clientX, y: e.clientY, view: Object.assign({}, self.view),
        scale: toMap(e).scale };
      svg.setPointerCapture(e.pointerId);
    });
    svg.addEventListener("pointermove", function (e) {
      if (!drag) return;
      self.view = Object.assign({}, drag.view, {
        x: drag.view.x - (e.clientX - drag.x) * drag.scale,
        y: drag.view.y - (e.clientY - drag.y) * drag.scale });
      self.updateView();
    });
    svg.addEventListener("pointerup", function () { drag = null; });
    svg.addEventListener("pointercancel", function () { drag = null; });
    svg.addEventListener("wheel", function (e) {
      if (!e.ctrlKey && !e.metaKey) return;
      e.preventDefault();
      var p = toMap(e);
      self.zoom(e.deltaY > 0 ? 1.25 : 0.8, p.x, p.y);
    }, { passive: false });
    svg.addEventListener("keydown", function (e) {
      var v = self.view, step = v.w * 0.1;
      if (e.key === "ArrowLeft") v.x -= step;
      else if (e.key === "ArrowRight") v.x += step;
      else if (e.key === "ArrowUp") v.y -= step;
      else if (e.key === "ArrowDown") v.y += step;
      else if (e.key === "+" || e.key === "=") { self.zoom(0.7); e.preventDefault(); return; }
      else if (e.key === "-") { self.zoom(1 / 0.7); e.preventDefault(); return; }
      else if (e.key === "0") { self.reset(); e.preventDefault(); return; }
      else return;
      e.preventDefault();
      self.updateView();
    });
  };

  /* ------------------------------------------------------------ discoverability (S33 §3–4) */

  // Scrollable boxes get keyboard focus, a name and a visible hint while content is hidden in
  // the scroll direction. Native scrolling is untouched; the hint disappears at the end.
  function scrollHints() {
    var boxes = document.querySelectorAll(".table-wrap, .lvd-panel");
    Array.prototype.forEach.call(boxes, function (box) {
      if (box.getAttribute("data-hint")) return;
      box.setAttribute("data-hint", "1");
      var vertical = box.classList.contains("lvd-panel");
      if (!box.hasAttribute("tabindex")) box.setAttribute("tabindex", "0");
      if (!vertical) {
        box.setAttribute("role", "region");
        var cap = box.querySelector("caption");
        box.setAttribute("aria-label", (cap ? cap.textContent + " – " : "") + "posuvná tabulka");
      }
      var hint = el("p", { class: "lvd-scrollhint", "aria-hidden": "true",
        text: vertical ? "Další údaje níže – posuňte ↓" : "Tabulka pokračuje vpravo – posuňte →" });
      box.parentNode.insertBefore(hint, box.nextSibling);
      function update() {
        var more = vertical
          ? box.scrollHeight - box.clientHeight - box.scrollTop > 4
          : box.scrollWidth - box.clientWidth - box.scrollLeft > 4;
        var start = vertical ? box.scrollTop > 4 : box.scrollLeft > 4;
        hint.hidden = !more;
        box.classList.toggle("is-more", more);
        box.classList.toggle("is-scrolled", start);
      }
      box.addEventListener("scroll", update, { passive: true });
      if (window.ResizeObserver) new ResizeObserver(update).observe(box);
      var det = box.closest("details");
      if (det) det.addEventListener("toggle", update);
      update();
      box._lvdUpdate = update;
    });
  }

  // The page contents are open on wide screens (shown beside the text) and collapsed on narrow
  // ones; the reader can still toggle them.
  function contents() {
    var toc = document.getElementById("obsah-stranky");
    if (!toc || !window.matchMedia) return;
    var wide = window.matchMedia("(min-width: 1360px)");
    function apply() { toc.open = wide.matches; }
    apply();
    if (wide.addEventListener) wide.addEventListener("change", apply);
    toc.addEventListener("click", function (e) {
      if (e.target.tagName === "A" && !wide.matches) toc.open = false;
    });
  }

  function start() {
    contents();
    Array.prototype.forEach.call(document.querySelectorAll(".lvd-explorer"), function (n) {
      try { new Explorer(n); } catch (err) { n.classList.add("has-error"); }
    });
    Array.prototype.forEach.call(document.querySelectorAll(".lvd-map"), function (n) {
      try { new AreaMap(n); } catch (err) { n.classList.add("has-error"); }
    });
    scrollHints();
    // Tables built later (explorer value tables, map details) get hints when they appear.
    if (window.MutationObserver) {
      var pending = null;
      new MutationObserver(function () {
        clearTimeout(pending); pending = setTimeout(scrollHints, 50);
      }).observe(document.body, { childList: true, subtree: true });
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
