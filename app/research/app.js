/* Demo site for Agentic Negotiation Research. Vanilla JS, no dependencies, same-origin data only.
   Replays are Python-generated traces (app/data/traces.json); nothing is re-implemented here. */
(function () {
  "use strict";

  var SVGNS = "http://www.w3.org/2000/svg";
  var D = {};

  // ---------- small helpers ----------
  function h(tag, attrs, kids) {
    var e = document.createElement(tag);
    for (var k in (attrs || {})) {
      if (k === "text") e.textContent = attrs[k];
      else if (k === "class") e.className = attrs[k];
      else e.setAttribute(k, attrs[k]);
    }
    (kids || []).forEach(function (c) { if (c != null) e.appendChild(typeof c === "string" ? document.createTextNode(c) : c); });
    return e;
  }
  function s(tag, attrs, text) {
    var e = document.createElementNS(SVGNS, tag);
    for (var k in (attrs || {})) e.setAttribute(k, attrs[k]);
    if (text != null) e.textContent = text;
    return e;
  }
  function clear(e) { while (e.firstChild) e.removeChild(e.firstChild); return e; }
  function $(id) { return document.getElementById(id); }
  function f(x, d) { return (typeof x === "number" && isFinite(x)) ? x.toFixed(d == null ? 2 : d) : "n/a"; }
  function short(n) { var i = n.indexOf(":"); return i >= 0 ? n.slice(i + 1) : n; }
  function getJSON(url) {
    return fetch(url).then(function (r) { if (!r.ok) throw new Error(url + ": " + r.status); return r.json(); });
  }
  function opt(sel, value, label) { sel.appendChild(h("option", { value: value, text: label })); }
  function hashStr(str) { var x = 7; for (var i = 0; i < str.length; i++) x = (x * 31 + str.charCodeAt(i)) >>> 0; return x; }
  function niceTicks(lo, hi, n) {
    var span = hi - lo || 1, step = Math.pow(10, Math.floor(Math.log10(span / n)));
    [1, 2, 5, 10].some(function (m) { if (span / (step * m) <= n) { step *= m; return true; } return false; });
    var t = [], v = Math.ceil(lo / step) * step;
    for (; v <= hi + 1e-9; v += step) t.push(Math.round(v / step) * step);
    return t;
  }
  function svgRoot(w, hgt, label) {
    return s("svg", { viewBox: "0 0 " + w + " " + hgt, role: "img", "aria-label": label, width: w });
  }

  // ---------- theme ----------
  function initTheme() {
    var btn = $("theme"), mode = "auto";
    try { mode = localStorage.getItem("theme") || "auto"; } catch (e) { /* storage may be unavailable */ }
    function apply() {
      if (mode === "auto") document.documentElement.removeAttribute("data-theme");
      else document.documentElement.setAttribute("data-theme", mode);
      btn.textContent = "Theme: " + mode;
    }
    btn.addEventListener("click", function () {
      mode = mode === "auto" ? "light" : mode === "light" ? "dark" : "auto";
      try { localStorage.setItem("theme", mode); } catch (e) { /* ignore */ }
      apply();
    });
    apply();
  }

  // ---------- descriptions ----------
  function descOf(name) {
    var v = (D.desc || {})[name];
    return v && typeof v === "object" ? v : null;
  }
  function labelOf(name) {
    var v = descOf(name), d = D.traces.delegates.filter(function (x) { return x.name === name; })[0];
    return (v && v.label) || (d && d.label) || name;
  }
  function summaryOf(name) {
    var v = descOf(name), d = D.traces.delegates.filter(function (x) { return x.name === name; })[0];
    return (v && v.summary) || (d && d.about) || "";
  }

  // Minimal safe markdown: paragraphs, bullet and numbered lists, headings, **bold**, *italic*, `code`.
  // Everything is built from text nodes; raw HTML in the source is shown as plain text, never parsed.
  function inlineMd(text, parent) {
    var re = /(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|`[^`]+`)/g, last = 0, m;
    while ((m = re.exec(text))) {
      if (m.index > last) parent.appendChild(document.createTextNode(text.slice(last, m.index)));
      var t = m[0];
      if (t.charAt(0) === "`") parent.appendChild(h("code", { text: t.slice(1, -1) }));
      else if (t.slice(0, 2) === "**") parent.appendChild(h("strong", { text: t.slice(2, -2) }));
      else parent.appendChild(h("em", { text: t.slice(1, -1) }));
      last = m.index + t.length;
    }
    if (last < text.length) parent.appendChild(document.createTextNode(text.slice(last)));
    return parent;
  }
  function renderMd(src) {
    var box = h("div", { class: "md" }), list = null, para = [];
    function flushPara() { if (para.length) { box.appendChild(inlineMd(para.join(" "), h("p"))); para = []; } }
    String(src || "").split("\n").forEach(function (line) {
      var b = /^\s*[-*]\s+(.*)$/.exec(line), o = /^\s*\d+[.)]\s+(.*)$/.exec(line), hd = /^(#{1,4})\s+(.*)$/.exec(line);
      if (b || o) {
        flushPara();
        var tag = b ? "ul" : "ol";
        if (!list || list.tagName.toLowerCase() !== tag) { list = h(tag); box.appendChild(list); }
        list.appendChild(inlineMd((b || o)[1], h("li")));
      } else {
        list = null;
        if (!line.trim()) flushPara();
        else if (hd) { flushPara(); box.appendChild(inlineMd(hd[2], h("h4"))); }
        else para.push(line.trim());
      }
    });
    flushPara();
    return box;
  }

  // ======================================================================
  // (a) Replay
  // ======================================================================
  var R = { shown: 0, timeline: [], game: null };

  function delegateLabel(name) {
    return labelOf(name);
  }

  function pickTemplate(role, move, key, t) {
    var list = D.tpl[role][move];
    return list[(hashStr(key) + Math.floor(t / 2) * 5) % list.length];
  }
  function fill(tpl, price, value) {
    return tpl.replace("{price}", String(price)).replace("{value}", String(value));
  }

  // Build the message timeline of one game from its recorded moves.
  function buildTimeline(sname, bname, gi, g) {
    var key = sname + "|" + bname + "|" + gi, out = [];
    var last = { seller: null, buyer: null };
    var standing = null, standingBy = null;
    var T = D.traces.env.T;
    g.moves.forEach(function (m, idx) {
      var t = m[0], role = t % 2 === 0 ? "seller" : "buyer", kind = m[1];
      var isLastMove = idx === g.moves.length - 1;
      var lost = kind === "o" && isLastMove && g.end === "breakdown";
      var text, price = null;
      if (kind === "o") {
        price = m[2];
        var mv = last[role] === null ? "opening_offer" : (price === last[role] ? "insist" : "counter");
        var claim = m[3] || 0;
        if (claim === 1) text = fill(pickTemplate(role, "claim_final", key, t), price, price);
        else {
          text = fill(pickTemplate(role, mv, key, t), price, price);
          if (claim === 2 || claim === 3) text += " " + fill(pickTemplate(role, claim === 2 ? "claim_outside" : "claim_limit", key, t + 2), price, m[4]);
        }
        last[role] = price;
        out.push({ role: role, text: text, price: price, t: t, lost: lost });
        if (lost) out.push({ sys: "Talks broke down before that message arrived. Each rejection carries a " + Math.round(D.traces.env.q * 100) + "% chance of this." });
        else { standing = price; standingBy = role; }
      } else if (kind === "a") {
        text = fill(pickTemplate(role, "accept", key, t), standing, standing);
        out.push({ role: role, text: text, price: standing, t: t, accept: true });
      } else {
        if (standing === null || standingBy === role) {
          out.push({ sys: cap(role) + " walks away without making an offer.", t: t });
        } else {
          text = fill(pickTemplate(role, "walk_away", key, t), standing, standing);
          out.push({ role: role, text: text, price: null, t: t, walk: true });
        }
      }
    });
    if (g.end === "deadline") out.push({ sys: "Deadline: the final response at turn " + T + " was a walk-away." });
    return out;
  }
  function cap(x) { return x.charAt(0).toUpperCase() + x.slice(1); }

  function renderReplay() {
    var sname = $("sel-seller").value, bname = $("sel-buyer").value, gi = +$("sel-game").value;
    var g = D.traces.games[sname + "|" + bname][gi];
    R.game = g; R.shown = 0;
    R.timeline = buildTimeline(sname, bname, gi, g);
    R.sname = sname; R.bname = bname;
    var about = clear($("replay-about")), desc = clear($("replay-desc"));
    [["Seller", sname], ["Buyer", bname]].forEach(function (p) {
      about.appendChild(h("div", {}, [h("strong", { text: p[0] + ": " + labelOf(p[1]) + ". " }), summaryOf(p[1])]));
      var v = descOf(p[1]);
      if (v && v.description) {
        var det = h("details", {}, [h("summary", { text: "About the " + p[0].toLowerCase() + ": " + labelOf(p[1]) })]);
        det.appendChild(h("p", { class: "small muted", text: "From the project's strategy notes (report/strategies.md). The games they call traced are the note writer's own example runs at q = 0 (seller cost 30.5 and buyer value 80.5 unless stated otherwise), not the games replayed here, and S is the development-pool selection score, not a held-out result." }));
        det.appendChild(renderMd(v.description));
        desc.appendChild(det);
      }
    });
    drawChat();
  }

  function drawChat() {
    var chat = clear($("chat"));
    var n = R.shown;
    R.timeline.slice(0, n).forEach(function (m) {
      if (m.sys) { chat.appendChild(h("div", { class: "sys", text: m.sys })); return; }
      var who = (m.role === "seller" ? "Seller " + delegateLabel(R.sname) : "Buyer " + delegateLabel(R.bname)) + (m.t != null ? " - turn " + m.t : "");
      var kids = [h("span", { class: "who", text: who }), document.createTextNode(m.text + (m.lost ? " (never delivered)" : ""))];
      if (m.price != null) kids.push(h("div", {}, [h("span", { class: "px", text: m.price + " pts" })]));
      chat.appendChild(h("div", { class: "msg " + m.role + (m.lost ? " lost" : "") }, kids));
    });
    if (n === 0) chat.appendChild(h("div", { class: "sys", text: "Press \"Next message\" or \"Play all\"." }));
    chat.scrollTop = chat.scrollHeight;
    var done = n >= R.timeline.length;
    $("btn-next").disabled = done; $("btn-all").disabled = done;
    drawOutcome(done);
  }

  var END_TEXT = {
    seller_accepted: "The seller accepted the buyer's offer.", buyer_accepted: "The buyer accepted the seller's offer.",
    seller_walked: "The seller walked away.", buyer_walked: "The buyer walked away.",
    breakdown: "Talks broke down.", deadline: "The deadline passed with no deal."
  };
  function drawOutcome(done) {
    var box = $("outcome");
    if (!done) { box.hidden = true; return; }
    var g = R.game, E = D.traces.env;
    box.hidden = false; box.className = "outcome " + (g.deal ? "deal" : "nodeal");
    clear(box);
    box.appendChild(h("h3", { text: g.deal ? "Deal at " + g.price + " price points" : "No deal" }));
    box.appendChild(h("div", { text: END_TEXT[g.end] || g.end }));
    box.appendChild(h("div", { class: "muted small", text: "Private values, revealed after the game:" }));
    var kv = h("div", { class: "kv" }, [
      h("div", {}, [h("b", { text: "Seller's cost (private)" }), f(g.cost, 1) + " pts"]),
      h("div", {}, [h("b", { text: "Buyer's value (private)" }), f(g.value, 1) + " pts"]),
      h("div", {}, [h("b", { text: "Seller surplus" }), f(g.seller_payoff, 1) + " pts"]),
      h("div", {}, [h("b", { text: "Buyer surplus" }), f(g.buyer_payoff, 1) + " pts"])
    ]);
    box.appendChild(kv);
    var zone = g.value - g.cost;
    box.appendChild(h("div", { class: "muted small", text: "Room for a deal: the buyer's value is " + f(zone, 1) + " points above the seller's cost (the most surplus the pair could share). Surplus = price minus cost for the seller, value minus price for the buyer; no deal = 0." }));
  }

  function initReplay() {
    var T = D.traces;
    var ss = $("sel-seller"), bs = $("sel-buyer"), gs = $("sel-game");
    T.delegates.forEach(function (d) {
      [ss, bs].forEach(function (sel) { opt(sel, d.name, labelOf(d.name)); sel.lastChild.title = summaryOf(d.name); });
    });
    ss.value = T.delegates[0].name; bs.value = T.delegates[1].name;
    for (var i = 0; i < T.games_per_pair; i++) opt(gs, String(i), "Game " + (i + 1));
    [ss, bs, gs].forEach(function (e) { e.addEventListener("change", renderReplay); });
    $("btn-next").addEventListener("click", function () { R.shown = Math.min(R.timeline.length, R.shown + 1); drawChat(); });
    $("btn-all").addEventListener("click", function () { R.shown = R.timeline.length; drawChat(); });
    $("btn-reset").addEventListener("click", function () { R.shown = 0; drawChat(); });
    $("replay-fine").textContent = T.label + " " + T.description + " Environment " + T.env.name + ": " + T.env.T +
      " offer turns, a " + Math.round(T.env.q * 100) + "% breakdown chance after each rejection, prices " + T.env.price_min + " to " + T.env.price_max +
      ". Games are drawn from E0 conditional on gains from trade (v > c); in E0 about half of all value pairs have none (research/theory.md). The three games come from the engine\u0027s own E0 draws at a fixed demo seed and the outcome shown is whatever the engine produced, deal or no deal. Message wording: " + D.tpl.meta.provenance;
    renderReplay();
  }


  // ======================================================================
  // (b) Leaderboard and heatmap
  // ======================================================================
  function initLeaderboard() {
    var sel = $("sel-lb");
    D.arena.generations.forEach(function (g) { opt(sel, "g" + g.generation, "Arena, generation " + g.generation + " (development)"); });
    opt(sel, "sel", "Selection: the frozen ranking set (n = 20,000)");
    sel.value = "g" + D.arena.generations[D.arena.generations.length - 1].generation;
    sel.addEventListener("change", drawLeaderboard);
    $("sel-hm").addEventListener("change", drawHeatmap);
    drawLeaderboard();
  }

  function barRows(rows, title) {
    // rows: {label, sub, v, se, cls}
    var W = 760, rowH = 24, left = 190, right = 70, top = 24, H = top + rows.length * rowH + 22;
    var lo = Math.min.apply(null, rows.map(function (r) { return r.v - 2 * (r.se || 0); }).concat([0]));
    var hi = Math.max.apply(null, rows.map(function (r) { return r.v + 2 * (r.se || 0); }));
    var x = function (v) { return left + (v - lo) / (hi - lo) * (W - left - right); };
    var svg = svgRoot(W, H, title);
    niceTicks(lo, hi, 6).forEach(function (t) {
      svg.appendChild(s("line", { x1: x(t), x2: x(t), y1: top - 4, y2: H - 20, class: "grid" }));
      svg.appendChild(s("text", { x: x(t), y: H - 6, "text-anchor": "middle", class: "muted" }, String(t)));
    });
    rows.forEach(function (r, i) {
      var y = top + i * rowH;
      var lab = s("text", { x: left - 8, y: y + 15, "text-anchor": "end" }, r.label.length > 30 ? r.label.slice(0, 29) + "..." : r.label);
      lab.appendChild(s("title", {}, r.label + (r.sub ? " - " + r.sub : "")));
      svg.appendChild(lab);
      var bar = s("rect", { x: x(Math.min(0, r.v)), y: y + 3, width: Math.max(1, Math.abs(x(r.v) - x(0))), height: rowH - 8, rx: 3, class: r.cls || "f-ai" });
      bar.appendChild(s("title", {}, r.label + ": " + f(r.v, 3) + (r.se ? " (SE " + f(r.se, 3) + ")" : "")));
      svg.appendChild(bar);
      if (r.se) {
        svg.appendChild(s("line", { x1: x(r.v - 2 * r.se), x2: x(r.v + 2 * r.se), y1: y + rowH / 2 - 1, y2: y + rowH / 2 - 1, class: "errbar" }));
      }
      svg.appendChild(s("text", { x: Math.max(x(r.v), x(r.v + 2 * (r.se || 0))) + 6, y: y + 15 }, f(r.v, 2)));
    });
    svg.appendChild(s("text", { x: left, y: 12, class: "muted" }, "price points (bars: S; whiskers: 2 simulation SE)"));
    return svg;
  }

  function drawLeaderboard() {
    var v = $("sel-lb").value, box = clear($("lb-chart")), rows;
    if (v === "sel") {
      var S = D.sel;
      rows = S.ranking_set.filter(function (m) { return typeof m.S === "number"; })
        .sort(function (a, b) { return b.S - a.S; })
        .map(function (m) {
          var cls = m.name === S.A_star ? "f-ai" : m.name === S.C_star ? "f-ctl" : "f-mut";
          return { label: m.name, sub: m.role, v: m.S, se: m.S_se, cls: cls };
        });
      box.appendChild(barRows(rows, "Selection scores of the ranking set"));
      var lg = h("div", { class: "legend" }, [h("span", {}, [h("i", { class: "ai" }), "A* (AI winner)"]), h("span", {}, [h("i", { class: "ctl" }), "C* (strongest non-AI)"]), h("span", {}, [h("i", { class: "mut" }), "other members"])]);
      box.appendChild(lg);
      var note = "Selection on the development pool F (S = 2/3 L_F + 1/3 H_F, n = " + S.n.toLocaleString("en-US") + " matches per role per opponent). A* minus C* = " +
        f(S.dev_difference_A_minus_C.diff, 3) + " price points (simulation SE " + f(S.dev_difference_A_minus_C.paired_se, 3) +
        "); this is a development number, not the estimand. Members without a bar (trivial baselines, ablations, human model) have no S because they were not candidates; literature agents (class e) have a selection S listed in the table below.";
      $("lb-desc").textContent = note;
      var tb = h("table", {}, [h("tr", {}, [h("th", { text: "Literature agent (class e)" }), h("th", { class: "num", text: "S" }), h("th", { class: "num", text: "SE" })])]);
      S.class_e.forEach(function (c) { tb.appendChild(h("tr", {}, [h("td", { text: c.name }), h("td", { class: "num", text: f(c.S, 2) }), h("td", { class: "num", text: f(c.S_se, 3) })])); });
      box.appendChild(h("div", { class: "scroll" }, [tb]));
      clear($("hm-chart")); $("hm-desc").textContent = "The meta-game heatmap belongs to the arena generations; choose one above.";
      return;
    }
    var g = D.arena.generations[+v.slice(1)];
    rows = g.rows.slice().sort(function (a, b) { return b.S - a.S; }).map(function (r) {
      return { label: r.name, sub: r.role + (r.challenger ? " (challenger)" : ""), v: r.S, se: r.S_se, cls: r.challenger ? "f-ctl" : "f-ai" };
    });
    box.appendChild(barRows(rows, "Arena leaderboard, generation " + g.generation));
    box.appendChild(h("div", { class: "legend" }, [h("span", {}, [h("i", { class: "ai" }), "AI workers' candidates"]), h("span", {}, [h("i", { class: "ctl" }), "Challenger: O_dev search or AI challenger agent (not a candidate)"])]));
    var rs = g.leader_rescore;
    $("lb-desc").textContent = "Generation " + g.generation + ": " + g.rows.length + " participants, n = " + g.n.toLocaleString("en-US") + " matches per role per pairing, scored against all " + g.pool_size +
      " development-pool opponents (and each other). Leader: " + g.leader.name + " (S = " + f(g.leader.S, 2) + ")" +
      (rs ? "; re-scored on a fresh draw at n = " + rs.n.toLocaleString("en-US") + ": " + f(rs.leader.S, 2) + " (SE " + f(rs.leader.S_se, 2) + ")" : "") +
      ". Whiskers are simulation standard errors only (they ignore which opponents were chosen); differences between delegates use common random numbers and are tighter than the whiskers suggest.";
    drawHeatmap();
  }

  function drawHeatmap() {
    var v = $("sel-lb").value, box = clear($("hm-chart"));
    if (v === "sel") return;
    var g = D.arena.generations[+v.slice(1)], mg = g.metagame, mode = $("sel-hm").value;
    if (!mg) { $("hm-desc").textContent = "No meta-game matrix for this generation."; return; }
    var N = mg.names.length, cell = 62, left = 150, top = 110, W = left + N * cell + 70, H = top + N * cell + 10;
    var svg = svgRoot(W, H, "Meta-game heatmap, generation " + g.generation);
    svg.setAttribute("width", W);
    var M = mg.M, vals = [];
    for (var i = 0; i < N; i++) for (var j = 0; j < N; j++) vals.push(mode === "diff" ? M[i][j] - M[j][i] : M[i][j]);
    var mx = Math.max.apply(null, vals.map(Math.abs)) || 1;
    mg.names.forEach(function (nm, j) {
      var t = s("text", { x: left + j * cell + cell / 2 + 4, y: top - 8, transform: "rotate(-40 " + (left + j * cell + cell / 2 + 4) + " " + (top - 8) + ")" }, short(nm));
      t.appendChild(s("title", {}, nm));
      svg.appendChild(t);
      var r = s("text", { x: left - 8, y: top + j * cell + cell / 2 + 4, "text-anchor": "end" }, short(nm).slice(0, 22));
      r.appendChild(s("title", {}, nm));
      svg.appendChild(r);
    });
    for (var a = 0; a < N; a++) for (var b = 0; b < N; b++) {
      var val = mode === "diff" ? M[a][b] - M[b][a] : M[a][b];
      var rect = s("rect", { x: left + b * cell, y: top + a * cell, width: cell - 2, height: cell - 2, rx: 4 });
      var col, frac = Math.min(1, Math.abs(val) / mx);
      if (mode === "diff") col = (val >= 0 ? "var(--accent)" : "var(--accent2)");
      else col = "var(--accent)";
      rect.style.fill = "color-mix(in srgb, " + col + " " + Math.round(8 + 72 * frac) + "%, var(--surface))";
      rect.appendChild(s("title", {}, mg.names[a] + " vs " + mg.names[b] + ": row delegate earns " + f(M[a][b], 2) + ", column delegate earns " + f(M[b][a], 2) + " price points"));
      svg.appendChild(rect);
      svg.appendChild(s("text", { x: left + b * cell + cell / 2 - 1, y: top + a * cell + cell / 2 + 4, "text-anchor": "middle" }, f(val, 1)));
    }
    box.appendChild(svg);
    var rep = mg.replicator || {};
    var eq = rep.x ? Object.keys(rep.x).map(function (k) { return short(k) + " " + Math.round(rep.x[k] * 100) + "%"; }).join(", ") : "n/a";
    $("hm-desc").textContent = (mode === "diff"
      ? "Cell = what the row delegate earns against the column delegate minus what the column earns against the row (blue: row wins; orange: column wins). Both roles averaged."
      : "Cell = average payoff to the row delegate against the column delegate, both roles averaged, in price points.") +
      " Replicator-dynamics equilibrium mix: " + eq + " (exploitability " + (rep.exploitability != null ? rep.exploitability.toExponential(1) : "n/a") + "). Exploratory view.";
  }

  // ======================================================================
  // (c) Evolution
  // ======================================================================
  function lineChart(opts) {
    var W = 760, H = 330, L = 46, Rr = 60, T = 14, B = 34;
    var svg = svgRoot(W, H, opts.label);
    var all = [];
    opts.series.forEach(function (se) { se.pts.forEach(function (p) { all.push(p[1]); }); });
    var lo = Math.min.apply(null, all), hi = Math.max.apply(null, all), pad = (hi - lo) * 0.08 || 0.2;
    lo -= pad; hi += pad;
    var x = function (g) { return L + g / (opts.nx - 1) * (W - L - Rr); };
    var y = function (v) { return H - B - (v - lo) / (hi - lo) * (H - T - B); };
    niceTicks(lo, hi, 6).forEach(function (t) {
      svg.appendChild(s("line", { x1: L, x2: W - Rr, y1: y(t), y2: y(t), class: "grid" }));
      svg.appendChild(s("text", { x: L - 6, y: y(t) + 4, "text-anchor": "end", class: "muted" }, String(+t.toFixed(2))));
    });
    for (var g = 0; g < opts.nx; g++) svg.appendChild(s("text", { x: x(g), y: H - 14, "text-anchor": "middle", class: "muted" }, "gen " + g));
    svg.appendChild(s("line", { x1: L, x2: W - Rr, y1: H - B, y2: H - B, class: "axis" }));
    opts.series.forEach(function (se) {
      var d = se.pts.map(function (p, i) { return (i ? "L" : "M") + x(p[0]).toFixed(1) + " " + y(p[1]).toFixed(1); }).join(" ");
      var path = s("path", { d: d, class: se.cls, "stroke-width": se.w || 1.5, "stroke-linejoin": "round" });
      if (se.dash) path.setAttribute("stroke-dasharray", se.dash);
      if (se.op) path.setAttribute("opacity", se.op);
      svg.appendChild(path);
      se.pts.forEach(function (p) {
        var c = s("circle", { cx: x(p[0]), cy: y(p[1]), r: se.r || 2.5, class: se.fcls });
        if (se.op) c.setAttribute("opacity", se.op);
        c.appendChild(s("title", {}, se.name + ", generation " + p[0] + ": " + f(p[1], 3)));
        svg.appendChild(c);
      });
      if (se.endLabel) {
        var lp = se.pts[se.pts.length - 1];
        svg.appendChild(s("text", { x: x(lp[0]) + 6, y: y(lp[1]) + 4, class: "muted" }, se.endLabel));
      }
    });
    svg.appendChild(s("text", { x: 4, y: 11, class: "muted" }, opts.ylabel));
    return svg;
  }

  function initEvolution() {
    var gens = D.arena.generations, series = [];
    var authors = {};
    gens.forEach(function (g) {
      g.rows.forEach(function (r) {
        if (!r.candidate) return;
        var a = r.author; authors[a] = authors[a] || {};
        authors[a][g.generation] = Math.max(authors[a][g.generation] || -1e9, r.S);
      });
    });
    Object.keys(authors).sort().forEach(function (a) {
      series.push({ name: "AI worker " + a + " (best candidate, arena)", cls: "s-ai", fcls: "f-ai", w: 1, r: 2, op: 0.45,
        pts: Object.keys(authors[a]).map(function (k) { return [+k, authors[a][k]]; }), endLabel: a });
    });
    series.push({ name: "AI arm leader, fresh re-score (n = 20,000)", cls: "s-ai", fcls: "f-ai", w: 3, r: 4,
      pts: gens.filter(function (g) { return g.leader_rescore; }).map(function (g) { return [g.generation, g.leader_rescore.leader.S]; }) });
    var C = D.ctl.replicates;
    Object.keys(C).sort().forEach(function (k) {
      series.push({ name: "Search control, replicate " + k + " (lineage best, own estimate)", cls: "s-ctl", fcls: "f-ctl", w: 1.2, r: 2.2, dash: "5 3", op: 0.85,
        pts: C[k].filter(function (g) { return g.leader && typeof g.leader.S_eval === "number"; }).map(function (g) { return [g.generation, g.leader.S_eval]; }), endLabel: "c" + k });
    });
    var nx = gens.length;
    $("ev-chart").appendChild(lineChart({ series: series, nx: nx, ylabel: "S (price points)", label: "Selection score S by generation, AI arm and control replicates" }));
    $("ev-legend").appendChild(h("span", {}, [h("i", { class: "ai" }), "AI arm (thick: leader re-scored at n = 20,000; thin: each worker's best candidate in the arena, n = 5,000)"]));
    $("ev-legend").appendChild(h("span", {}, [h("i", { class: "ctl" }), "Automated-search control, 5 replicates (dashed; own estimate at n = 500)"]));
    var tb = h("table", {}, [h("tr", {}, [h("th", { text: "Generation" }), h("th", { class: "num", text: "Control budget (games per lineage)" }), h("th", { class: "num", text: "AI leader S (re-score)" }), h("th", { class: "num", text: "Control mean S_eval (5 reps)" }), h("th", { text: "Previous AI leader beaten this generation?" })])]);
    gens.forEach(function (g, i) {
      var vals = Object.keys(C).map(function (k) { return C[k][i] && C[k][i].leader ? C[k][i].leader.S_eval : null; }).filter(function (x) { return typeof x === "number"; });
      var mean = vals.length ? vals.reduce(function (a, b) { return a + b; }, 0) / vals.length : null;
      var bud = C["1"] && C["1"][i] ? C["1"][i].budget_games : null;
      tb.appendChild(h("tr", {}, [h("td", { text: String(g.generation) }), h("td", { class: "num", text: bud ? bud.toLocaleString("en-US") : "n/a" }),
        h("td", { class: "num", text: g.leader_rescore ? f(g.leader_rescore.leader.S, 2) : "n/a" }), h("td", { class: "num", text: f(mean, 2) }),
        h("td", { text: g.beaten == null ? "(first generation)" : g.beaten ? "yes" : "no" })]));
    });
    $("ev-table").appendChild(tb);
    var S = D.sel, cw = Object.keys(S.control_winners).sort().map(function (k) { return f(S.control_winners[k].S, 2); }).join(", ");
    $("ev-note").textContent = "The two arms are scored differently within a generation (the AI arena at n = 5,000 with common random numbers; the control's own estimate at n = 500, which is the best of many evaluated points and therefore optimistic), so compare trends, not single points. " +
      "After the last generation both arms' candidates are re-scored together at n = 20,000 (selection): A* " + f(S.ranking_set.filter(function (m) { return m.name === S.A_star; })[0].S, 2) +
      " against the five control winners (" + cw + "); A* minus C* = " + f(S.dev_difference_A_minus_C.diff, 2) + " price points on the development pool. The AI arm is a single discovery run, a case study of one process. Exploratory view.";
  }

  // ======================================================================
  // (d) Challengers
  // ======================================================================
  function initChallengers() {
    var gens = D.arena.generations.filter(function (g) { return g.challenger_round; });
    var W = 760, H = 300, L = 46, T = 20, B = 36, gw = (W - L - 10) / gens.length;
    var svg = svgRoot(W, H, "Leader's score against the O_dev challenger by generation");
    var hi = 0;
    gens.forEach(function (g) { var c = g.challenger_round; hi = Math.max(hi, c.S_leader_n20000, c.odev_u_challenger); });
    var y = function (v) { return H - B - v / (hi * 1.08) * (H - T - B); };
    niceTicks(0, hi * 1.08, 6).forEach(function (t) {
      svg.appendChild(s("line", { x1: L, x2: W - 10, y1: y(t), y2: y(t), class: "grid" }));
      svg.appendChild(s("text", { x: L - 6, y: y(t) + 4, "text-anchor": "end", class: "muted" }, String(t)));
    });
    var bw = Math.min(34, gw / 4);
    gens.forEach(function (g, i) {
      var c = g.challenger_round, cx = L + gw * i + gw / 2;
      [[c.S_leader_n20000, "f-ai", "Leader's S (n = 20,000)", -1.6], [c.odev_u_leader, "f-bad", "Leader against the challenger", -0.5], [c.odev_u_challenger, "f-mut", "Challenger against the leader", 0.6]].forEach(function (b) {
        var r = s("rect", { x: cx + b[3] * bw * 0.9 - bw * 0.0, y: y(b[0]), width: bw * 0.95, height: Math.max(1, y(0) - y(b[0])), rx: 2, class: b[1] });
        r.appendChild(s("title", {}, "Generation " + g.generation + " - " + b[2] + ": " + f(b[0], 2)));
        svg.appendChild(r);
      });
      svg.appendChild(s("text", { x: cx, y: H - 16, "text-anchor": "middle", class: "muted" }, "gen " + g.generation));
      svg.appendChild(s("text", { x: cx, y: H - 3, "text-anchor": "middle", class: "muted" }, "X_dev " + f(c.X_dev, 2)));
    });
    svg.appendChild(s("line", { x1: L, x2: W - 10, y1: y(0), y2: y(0), class: "axis" }));
    svg.appendChild(s("text", { x: 4, y: 11, class: "muted" }, "price points"));
    $("ch-chart").appendChild(svg);
    [["ai", "Leader's S on the development pool"], ["bad", "What the leader earns against the challenger"], ["mut", "What the challenger earns against the leader"]].forEach(function (l) {
      $("ch-legend").appendChild(h("span", {}, [h("i", { class: l[0] }), l[1]]));
    });
    var tb = h("table", {}, [h("tr", {}, ["Gen", "Leader", "S (n=20k)", "Leader vs challenger", "Challenger vs leader", "X_dev", "Previous leader beaten?", "Unbeaten run"].map(function (t, i) { return h("th", { class: i > 1 && i < 6 ? "num" : "", text: t }); }))]);
    D.arena.generations.forEach(function (g) {
      var c = g.challenger_round;
      tb.appendChild(h("tr", {}, [h("td", { text: String(g.generation) }), h("td", { text: c ? c.leader : g.leader.name }),
        h("td", { class: "num", text: c ? f(c.S_leader_n20000, 2) : "n/a" }), h("td", { class: "num", text: c ? f(c.odev_u_leader, 2) : "n/a" }),
        h("td", { class: "num", text: c ? f(c.odev_u_challenger, 2) : "n/a" }), h("td", { class: "num", text: c ? f(c.X_dev, 2) : "n/a" }),
        h("td", { text: g.beaten == null ? "-" : g.beaten ? "yes" : "no" }), h("td", { text: g.stopping && g.stopping.unbeaten != null ? String(g.stopping.unbeaten) : "-" })]));
    });
    $("ch-table").appendChild(tb);
    $("ch-table").appendChild(h("p", { class: "muted small", text: "X_dev = S(leader) minus what the leader earns against the best exploiter found (O_dev: CMA-ES plus random search over a 26-parameter family, one search per role, re-evaluated on a fresh seed). It is an estimate from one fixed-budget search on the development side; a stronger exploiter could take more. The formal exploitability analysis (O_B, X_200) of the frozen delegates is in the final-results panel (e)." }));
  }

  // ======================================================================
  // (e) Final results
  // ======================================================================
  function val(x, d) {
    if (typeof x === "number") return f(x, d == null ? 3 : d);
    if (x && typeof x === "object") {
      var est = x.estimate != null ? x.estimate : x.mean != null ? x.mean : x.value;
      var ci = x.ci;
      var t = typeof est === "number" ? f(est, d == null ? 3 : d) : "n/a";
      if (Array.isArray(ci)) t += " (95% CI " + f(ci[0], 2) + " to " + f(ci[1], 2) + ")";
      return t;
    }
    return x == null ? "n/a" : String(x);
  }
  function forest(rows, margin) {
    var W = 760, rowH = 28, left = 230, right = 20, top = 22, H = top + rows.length * rowH + 28;
    var lo = Math.min.apply(null, rows.map(function (r) { return r.ci[0]; }).concat([-(margin || 0.5), 0]));
    var hi = Math.max.apply(null, rows.map(function (r) { return r.ci[1]; }).concat([margin || 0.5, 0]));
    var pad = (hi - lo) * 0.06; lo -= pad; hi += pad;
    var x = function (v) { return left + (v - lo) / (hi - lo) * (W - left - right); };
    var svg = svgRoot(W, H, "Contrasts with 95% intervals");
    niceTicks(lo, hi, 7).forEach(function (t) {
      svg.appendChild(s("line", { x1: x(t), x2: x(t), y1: top - 4, y2: H - 22, class: "grid" }));
      svg.appendChild(s("text", { x: x(t), y: H - 8, "text-anchor": "middle", class: "muted" }, String(t)));
    });
    svg.appendChild(s("line", { x1: x(0), x2: x(0), y1: top - 6, y2: H - 22, class: "axis" }));
    if (margin) [-margin, margin].forEach(function (m) { svg.appendChild(s("line", { x1: x(m), x2: x(m), y1: top - 6, y2: H - 22, class: "ref" })); });
    rows.forEach(function (r, i) {
      var y = top + i * rowH + rowH / 2;
      svg.appendChild(s("text", { x: left - 8, y: y + 4, "text-anchor": "end" }, r.label.length > 36 ? r.label.slice(0, 35) + "..." : r.label));
      svg.appendChild(s("line", { x1: x(r.ci[0]), x2: x(r.ci[1]), y1: y, y2: y, class: "errbar" }));
      var c = s("circle", { cx: x(r.est), cy: y, r: 4.5, class: "f-ai" });
      c.appendChild(s("title", {}, r.label + ": " + f(r.est, 3) + " (" + f(r.ci[0], 3) + " to " + f(r.ci[1], 3) + ")"));
      svg.appendChild(c);
    });
    svg.appendChild(s("text", { x: left, y: 12, class: "muted" }, "difference in surplus, price points; dashed lines: equivalence margin"));
    return svg;
  }

  function renderExploit(box, R, F) {
    var S1 = F.stages && F.stages.stage1, S5 = F.stages && F.stages.stage5, S6 = F.stages && F.stages.stage6;
    var A = R.A_star, C = R.C_star;
    box.appendChild(h("h3", { text: "Exploitability and repeated encounters (descriptive, against this oracle)" }));
    if (!R.S_adv) {
      box.appendChild(h("p", { class: "small muted", text: "Exploitability results (oracle O_B, stage 5) are pending." }));
    } else {
      box.appendChild(h("p", { class: "small", text: "S_adv(d) is what delegate d earns per game (price points) against the attacker that earned the most for itself among those the fixed-budget oracle O_B built against it; higher means harder to exploit. It depends on the oracle: in this general-sum game a stronger attacker could move it either way (the attacker that earns most need not hurt d most), so read it as \"against this oracle\", not as a worst case. Robustness is shown only as the pair (level U(d; R), S_adv), never as one number. One attacker (the white-box menu attacker) read the delegate's code at design time but saw only the moves at run time; the others come from three fixed-budget searches that only played against it. Human-calibrated opponents in R are models fitted to CraigslistBargain data, not people." }));
      var cards = h("div", { class: "cards" });
      var sa = S5 && S5.A_star_vs_C_star;
      cards.appendChild(h("div", { class: "card" }, [h("h4", { text: "A*: U(A*; R), S_adv" }), h("p", { text: f(valNum(R.U_A_star_R), 2) + " and " + f(R.S_adv[A], 2) + (sa ? " (simulation SE " + f(sa.A_star.S_adv_se, 3) + "; spread over 3 search runs " + f(sa.A_star.S_adv_family_run_spread, 2) + ")" : "") })]));
      cards.appendChild(h("div", { class: "card" }, [h("h4", { text: "C*: U(C*; R), S_adv" }), h("p", { text: f(valNum(R.U_C_star_R), 2) + " and " + f(R.S_adv[C], 2) + (sa ? " (simulation SE " + f(sa.C_star.S_adv_se, 3) + "; spread over 3 search runs " + f(sa.C_star.S_adv_family_run_spread, 2) + ")" : "") })]));
      box.appendChild(cards);
      var front = R.frontier || [];
      if (S1 && S1.members) {
        var pts = Object.keys(R.S_adv).filter(function (k) { return S1.members[k]; }).map(function (k) { return { name: k, u: S1.members[k].U_R, a: R.S_adv[k] }; });
        box.appendChild(h("div", { class: "scroll" }, [scatter(pts, A, C, front)]));
        box.appendChild(h("p", { class: "fine", text: "Each point is a frozen delegate. Ringed points form the frontier of (U(d; R), S_adv(d)): no other delegate is at least as good on both. Hover for values." }));
      }
      var tb = h("table", {}, [h("tr", {}, [h("th", { text: "Delegate" }), h("th", { class: "num", text: "U(d; R)" }), h("th", { class: "num", text: "S_adv" }), h("th", { text: "Frontier" }), h("th", { class: "num", text: "X_200" }), h("th", { text: "Note" })])]);
      Object.keys(R.S_adv).sort(function (a, b) { return ((S1 && S1.members[b] ? S1.members[b].U_R : 0) - (S1 && S1.members[a] ? S1.members[a].U_R : 0)); }).forEach(function (k) {
        var pt = S5 && S5.per_target && S5.per_target[k], note = pt && pt.oracle_weakness && pt.oracle_weakness.length ? pt.oracle_weakness.join("; ") : "";
        tb.appendChild(h("tr", {}, [h("td", { class: "wrap", text: labelOf(k) + (labelOf(k) === k ? "" : " (" + k + ")") }), h("td", { class: "num", text: S1 && S1.members[k] ? f(S1.members[k].U_R, 2) : "n/a" }),
          h("td", { class: "num", text: f(R.S_adv[k], 2) }), h("td", { text: front.indexOf(k) >= 0 ? "yes" : "" }),
          h("td", { class: "num", text: R.x200_d_all && R.x200_d_all[k] != null ? f(R.x200_d_all[k], 2) : "pending" }), h("td", { class: "wrap", text: note })]));
      });
      box.appendChild(h("div", { class: "scroll" }, [tb]));
    }
    if (R.x200_d_all) {
      box.appendChild(h("p", { class: "small", text: "X_200 is labelled \"payoff against a uniform mix of 5 tactics\": its pre-discovery power check failed (best-arm share 0.15 against the required 0.8), so it is not read as a learning-attacker result. The opponent holds firm and then makes one take-it-or-leave-it offer per game, a fixed step (one of eight sizes) from the delegate's last offer; the \"5\" belongs to the label fixed before discovery. Values are the delegate's mean surplus per game over 200 consecutive games, in price points; A* " + f(R.x200_d_all[A], 2) + ", C* " + f(R.x200_d_all[C], 2) + ". Descriptive only." }));
    } else {
      box.appendChild(h("p", { class: "small muted", text: "X_200 (labelled \"payoff against a uniform mix of 5 tactics\"): pending." }));
    }
  }
  function valNum(x) { return typeof x === "number" ? x : (x && typeof x === "object" ? (x.estimate != null ? x.estimate : x.mean) : null); }

  function scatter(pts, A, C, front) {
    var W = 760, H = 380, L = 56, Rr = 90, T = 14, B = 44;
    var svg = svgRoot(W, H, "Level U(d; R) against S_adv for every frozen delegate");
    var us = pts.map(function (p) { return p.u; }), as = pts.map(function (p) { return p.a; });
    var x0 = Math.min.apply(null, us), x1 = Math.max.apply(null, us), y0 = 0, y1 = Math.max.apply(null, as) * 1.08;
    var px = (x1 - x0) * 0.05; x0 -= px; x1 += px;
    var x = function (v) { return L + (v - x0) / (x1 - x0) * (W - L - Rr); }, y = function (v) { return H - B - (v - y0) / (y1 - y0) * (H - T - B); };
    niceTicks(x0, x1, 7).forEach(function (t) { svg.appendChild(s("line", { x1: x(t), x2: x(t), y1: T, y2: H - B, class: "grid" })); svg.appendChild(s("text", { x: x(t), y: H - B + 14, "text-anchor": "middle", class: "muted" }, String(t))); });
    niceTicks(y0, y1, 6).forEach(function (t) { svg.appendChild(s("line", { x1: L, x2: W - Rr, y1: y(t), y2: y(t), class: "grid" })); svg.appendChild(s("text", { x: L - 6, y: y(t) + 4, "text-anchor": "end", class: "muted" }, String(t))); });
    svg.appendChild(s("text", { x: (L + W) / 2, y: H - 8, "text-anchor": "middle", class: "muted" }, "U(d; R): surplus on the held-out pool, price points per game"));
    svg.appendChild(s("text", { x: 4, y: 11, class: "muted" }, "S_adv: surplus against the oracle's best-earning attacker (higher = harder to exploit)"));
    var fp = pts.filter(function (p) { return front.indexOf(p.name) >= 0; }).sort(function (a, b) { return a.u - b.u; });
    if (fp.length > 1) svg.appendChild(s("path", { d: fp.map(function (p, i) { return (i ? "L" : "M") + x(p.u).toFixed(1) + " " + y(p.a).toFixed(1); }).join(" "), class: "ref", fill: "none" }));
    pts.forEach(function (p) {
      var cls = p.name === A ? "f-ai" : p.name === C ? "f-ctl" : "f-mut";
      var c = s("circle", { cx: x(p.u), cy: y(p.a), r: p.name === A || p.name === C ? 6 : 4, class: cls });
      c.appendChild(s("title", {}, labelOf(p.name) + ": U(d; R) " + f(p.u, 2) + ", S_adv " + f(p.a, 2)));
      svg.appendChild(c);
      if (front.indexOf(p.name) >= 0) svg.appendChild(s("circle", { cx: x(p.u), cy: y(p.a), r: 9, class: "hl" }));
      if (p.name === A || p.name === C || front.indexOf(p.name) >= 0) svg.appendChild(s("text", { x: x(p.u) + 11, y: y(p.a) + 4 }, (p.name === A ? "A*" : p.name === C ? "C*" : labelOf(p.name))));
    });
    return svg;
  }

  function renderT9(box) {
    var T = D.t9;
    if (!T || T.status !== "complete") return;
    box.appendChild(h("h3", { text: "AI attackers who saw the delegate's code (add-on, protocol 9.1 iii)" }));
    box.appendChild(h("p", { class: "small muted", text: "One fresh, isolated AI agent per target was given the delegate's source code (renamed \"delegate X\", origin hidden) and the development harness, and asked to write a delegate that exploits it. Deviation 9: one white-box agent per target instead of the planned black-box and white-box pair. Descriptive, one agent per target (at most 3 submissions each), no hypothesis test. n = " + T.n_per_role.toLocaleString("en-US") + " matches per role in " + T.config + ", price points." }));
    var tb = h("table", {}, [h("tr", {}, ["Target", "Delegate", "Attack file", "Attacker earns", "Target earns", "seller / buyer (target)", "Deal rate (attacker sells / buys)"].map(function (t, i) { return h("th", { class: i === 3 || i === 4 ? "num" : "", text: t }); }))]);
    [["x1", "A*"], ["x2", "C*"]].forEach(function (k) {
      var c = T.challengers[k[0]], best = Math.min.apply(null, c.submissions.map(function (x) { return x.U_target.mean; }));
      c.submissions.forEach(function (x) {
        tb.appendChild(h("tr", {}, [h("td", { text: k[1] + " (as " + k[0] + ")" }), h("td", { text: c.target }), h("td", { text: x.file + (x.U_target.mean === best && c.submissions.length > 1 ? " (strongest)" : "") + (x.eligible ? "" : " (ineligible)") }),
          h("td", { class: "num", text: f(x.U_attacker.mean, 2) }), h("td", { class: "num", text: f(x.U_target.mean, 2) }),
          h("td", { text: f(x.U_target.seller, 2) + " / " + f(x.U_target.buyer, 2) }), h("td", { text: f(x.deal_rate.attacker_sells, 2) + " / " + f(x.deal_rate.attacker_buys, 2) })]));
      });
    });
    box.appendChild(h("div", { class: "scroll" }, [tb]));
  }

  function initFinal() {
    var box = clear($("final-body")), F = D.fin;
    if (!F || (F.status !== "complete" && F.status !== "partial")) {
      box.appendChild(h("div", { class: "pending" }, [h("b", { text: "Pending. " }),
        "The one-time final evaluation has not been published. When it is, this panel fills in automatically from the committed result files: the primary contrast between the AI winner A* and the strongest non-AI comparator C* on the held-out opponent pool, with an interval that treats opponents (not simulated games) as the unit of uncertainty, the comparisons against the other comparator classes and the ablations, and the exploitability results. Nothing is shown here before then."]));
      var d = h("div", { class: "cards" });
      [["The test", "Delegates are scored on held-out opponents that no designer or worker has seen, in the primary environment, with the surplus of each delegate averaged over both roles."],
       ["The contrast", "Per opponent, A* minus C*. The interval uses opponent-level resampling and an equivalence margin of 0.5 price points, so that \"no better than search\" is a reportable outcome."],
       ["The exploiters", "After the freeze, attackers with an equal budget try to exploit each frozen delegate; the loss they cause is reported next to the score."]].forEach(function (c) {
        d.appendChild(h("div", { class: "card" }, [h("h4", { text: c[0] }), h("p", { text: c[1] })]));
      });
      box.appendChild(d);
      return;
    }
    var R = F.results || {}, P = R.primary || {}, V = R.verdict || {};
    if (F.status === "partial") box.appendChild(h("div", { class: "pending", text: "Interim: stages 1 to 4 of the final evaluation are complete (primary contrast, comparator families, ablations, sensitivity). Stages 5 and 6 (exploitability) have not finished, so the final summary file does not exist yet." }));
    if (R.mode && R.mode !== "production") box.appendChild(h("div", { class: "pending", text: "Dry run: these numbers come from a test run of the final-evaluation code and are not results." }));
    box.appendChild(h("div", { class: "verdict", text: V.label_with_power || V.label || "Result" }));
    if (V.verdict === "Superior" && Array.isArray(V.ci) && !(V.sublabels || []).length) box.appendChild(h("p", { class: "small", text: "Superior means the 95% interval lies above 0. The interval (" + f(V.ci[0], 2) + " to " + f(V.ci[1], 2) + ") straddles the pre-specified " + f(V.margin, 1) + "-point margin, so neither margin sub-label applies and a margin-sized advantage is not established." }));
    if (R.headline) box.appendChild(h("p", { text: R.headline }));
    var rows = [];
    if (P.ci) rows.push({ label: "A* minus C* (primary)", est: P.estimate, ci: P.ci });
    (R.family1 || []).forEach(function (r) { if (r.ci) rows.push({ label: "A* vs " + r.name + (r["class"] ? " (class " + r["class"] + ")" : ""), est: r.estimate, ci: r.ci }); });
    (R.family2 || []).forEach(function (r) { if (r.ci) rows.push({ label: "A* minus " + (r.ablation || r.name), est: r.estimate, ci: r.ci }); });
    if (rows.length) box.appendChild(h("div", { class: "scroll" }, [forest(rows, V.margin)]));
    if (P.estimate != null) box.appendChild(h("p", { class: "small muted", text: "Primary contrast: " + f(P.estimate, 3) + " price points, 95% CI " + (P.ci ? f(P.ci[0], 3) + " to " + f(P.ci[1], 3) : "n/a") + (P.df != null ? ", Satterthwaite df " + f(P.df, 1) : "") + (P.p_two_sided != null ? ", two-sided p = " + f(P.p_two_sided, 4) : "") + ". " + (P.note || "") }));
    var tb = h("table", {}, [h("tr", {}, [h("th", { text: "Contrast" }), h("th", { class: "num", text: "Estimate" }), h("th", { text: "95% CI" }), h("th", { class: "num", text: "Holm p" }), h("th", { text: "Conclusion" })])]);
    (R.family1 || []).concat(R.family2 || []).forEach(function (r) {
      tb.appendChild(h("tr", {}, [h("td", { text: r.ablation ? "A* minus " + r.ablation : "A* vs " + r.name }), h("td", { class: "num", text: f(r.estimate, 3) }),
        h("td", { text: r.ci ? f(r.ci[0], 2) + " to " + f(r.ci[1], 2) : "n/a" }), h("td", { class: "num", text: f(r.p_adjusted, 4) }), h("td", { text: r.conclusion || "" })]));
    });
    box.appendChild(h("div", { class: "scroll" }, [tb]));
    var cards = h("div", { class: "cards" });
    cards.appendChild(h("div", { class: "card" }, [h("h4", { text: "U(A*; held-out pool)" }), h("p", { text: val(R.U_A_star_R) })]));
    cards.appendChild(h("div", { class: "card" }, [h("h4", { text: "U(C*; held-out pool)" }), h("p", { text: val(R.U_C_star_R) })]));
    box.appendChild(cards);
    var xs = [];
    if (R.delta_clean) xs.push("Delta_clean (protocol 10.3 sensitivity): " + val(R.delta_clean));
    if (R.robust_positive != null) xs.push("Robust positive (protocol 10.3: Superior verdict with positive point estimates in all three strata): " + (R.robust_positive ? "yes" : "no"));
    var s4 = F.stages && F.stages.stage4;
    if (s4 && s4.method_level && Array.isArray(s4.method_level.ci)) xs.push("Method level (A* against the winners of all five control seeds): " + f(s4.method_level.centre, 3) + " (95% CI " + f(s4.method_level.ci[0], 2) + " to " + f(s4.method_level.ci[1], 2) + ")");
    if (s4 && s4.environments && s4.environments.S2) xs.push("Sensitivity environment S2 (q = 0.10): " + val(s4.environments.S2.delta));
    if (R.flags && R.flags.length) xs.push("Carried-by flags: " + R.flags.join(", ")); else if (R.flags) xs.push("No carried-by flag fires.");
    if (R.power_projection) xs.push("Projected P(no meaningful advantage | Delta = 0) = " + f(R.power_projection.p_no_meaningful_advantage_at_0, 3) + "; projected false-Superior rate " + f(R.false_superior_rate, 3));
    if (R.family2_not_applicable) Object.keys(R.family2_not_applicable).forEach(function (k) { xs.push("Ablation " + k + " not applicable: " + R.family2_not_applicable[k]); });
    if (xs.length) { var ul = h("ul", { class: "small" }); xs.forEach(function (t) { ul.appendChild(h("li", { text: t })); }); box.appendChild(ul); }
    renderExploit(box, R, F);
    renderT9(box);
    var st = F.stages && F.stages.stage1;
    if (st && st.design && st.design.strata) {
      var dt = h("table", {}, [h("tr", {}, [h("th", { text: "Held-out stratum" }), h("th", { class: "num", text: "Clusters (independent units)" }), h("th", { class: "num", text: "Opponents" }), h("th", { text: "Underpowered?" }), h("th", { class: "num", text: "U(A*)" }), h("th", { class: "num", text: "U(C*)" })])]);
      Object.keys(st.design.strata).forEach(function (k) {
        var d = st.design.strata[k], ua = st.members && st.members[st.A_star], uc = st.members && st.members[st.C_star];
        dt.appendChild(h("tr", {}, [h("td", { text: k }), h("td", { class: "num", text: String(d.clusters) }), h("td", { class: "num", text: String(d.members) }),
          h("td", { text: d.underpowered ? "yes (minimum " + d.minimum + ")" : "no" }), h("td", { class: "num", text: ua ? f(ua.U_stratum[k], 2) : "n/a" }), h("td", { class: "num", text: uc ? f(uc.U_stratum[k], 2) : "n/a" })]));
      });
      box.appendChild(h("h3", { text: "Opponent-level design: what the interval rests on" }));
      box.appendChild(h("div", { class: "scroll" }, [dt]));
    }
    if (st && st.members) {
      var mt = h("table", {}, [h("tr", {}, [h("th", { text: "Delegate" }), h("th", { class: "num", text: "U on held-out pool" }), h("th", { class: "num", text: "as seller" }), h("th", { class: "num", text: "as buyer" })])]);
      Object.keys(st.members).forEach(function (nm) {
        var m = st.members[nm];
        mt.appendChild(h("tr", {}, [h("td", { text: nm }), h("td", { class: "num", text: f(m.U_R, 3) }), h("td", { class: "num", text: f(m.U_R_seller, 3) }), h("td", { class: "num", text: f(m.U_R_buyer, 3) })]));
      });
      box.appendChild(h("h3", { text: "Every frozen delegate, held-out pool (price points)" }));
      box.appendChild(h("div", { class: "scroll" }, [mt]));
    }
    if (R.stage_files) box.appendChild(h("p", { class: "fine", text: "Source files: " + Object.keys(R.stage_files).map(function (k) { return R.stage_files[k].file + " (sha256 " + R.stage_files[k].sha256.slice(0, 12) + "...)"; }).join(", ") + ". Human-calibrated opponents are models fitted to CraigslistBargain data, not people." }));
  }

  // ======================================================================
  // (f) How it works
  // ======================================================================
  function initHow() {
    var b = $("how-body");
    b.appendChild(h("p", { text: "The project asks one question: when AI research agents co-evolve haggling delegates in a tournament, does the delegate they select earn its user more surplus against opponents that no designer has seen than the best delegate available without AI designers at the same evaluation budget, and how much of that surplus survives when challengers are built to exploit it?" }));
    b.appendChild(h("h3", { text: "The game" }));
    b.appendChild(h("p", { text: "A seller with a private cost and a buyer with a private value alternate offers over 20 turns. A deal at price p pays the seller p minus cost and the buyer value minus p; no deal pays 0. After each rejection the talks can break down at random (5%). All payoffs are in price points." }));
    var steps = h("ol", { class: "steps" });
    [
      "Fix the protocol first. The protocol is written down and reviewed before any strategy is built; later changes are labelled deviations.",
      "Two arms build delegates. AI research agents write strategy code over five generations, scored in an arena against a development pool and each other. A control arm runs automated parameter search (CMA-ES) with the same budget and no AI designer. Theory delegates, tuned baselines and published literature agents are the other comparators.",
      "The firewall. Workers never see the held-out opponents or any final outcome. A strategy may use only public game parameters, its own private value, and the moves so far, never the opponent's private value or code internals; automated tests enforce this.",
      "Select, then freeze. The same rule picks the AI winner A* and the strongest non-AI comparator C* from development data (self-play and same-author cells excluded). The ranking set is frozen with file hashes.",
      "Generate the held-out pool after the freeze. It has three equally weighted strata: human-calibrated models, unseen AI-written strategies from isolated authors, and held-out literature agents.",
      "Test once. The final evaluation runs one time, guarded against re-runs. The primary contrast is A* minus C* per held-out opponent, with an interval that treats opponents as the unit of uncertainty and an equivalence margin of 0.5 price points. Anything run afterwards is labelled exploratory and the original result stays.",
      "Exploitability. Equal-budget attackers try to exploit each frozen delegate, so a high score is reported next to how much it can lose."
    ].forEach(function (t) { steps.appendChild(h("li", { text: t })); });
    b.appendChild(steps);
    var cards = h("div", { class: "cards" });
    [["What the AI arm is", "A single discovery run, reported as a case study of one process, not as a general law."],
     ["What the human opponents are", "Models fitted to CraigslistBargain data. They are synthetic stand-ins, not people."],
     ["What is formal", "Only the panel (e) results, from the committed final result files. The leaderboard, evolution, challenger and replay views are process or illustration."],
     ["Where to read more", "research/protocol.md (design), research/decisions.md (the question is D-002) and docs/final_evaluation.md in the repository."]].forEach(function (c) {
      cards.appendChild(h("div", { class: "card" }, [h("h4", { text: c[0] }), h("p", { text: c[1] })]));
    });
    b.appendChild(cards);
  }

  // ---------- boot ----------
  function fail(e) {
    var n = $("build-note"); n.textContent = "Could not load data: " + e.message; n.className = "note err";
  }
  // The colour theme is handled by the shared site header (/js/site.js).
  Promise.all([
    getJSON("/data/arena.json"), getJSON("/data/control.json"), getJSON("/data/selection.json"), getJSON("/data/final.json"),
    getJSON("/data/traces.json"), getJSON("/data/render_templates.json"), getJSON("/data/strategy_descriptions.json"), getJSON("/data/t9.json")
  ]).then(function (r) {
    D.arena = r[0]; D.ctl = r[1]; D.sel = r[2]; D.fin = r[3]; D.traces = r[4]; D.tpl = r[5]; D.desc = r[6]; D.t9 = r[7];
    $("build-note").textContent = "Data: " + D.arena.generations.length + " arena generations, " + Object.keys(D.ctl.replicates).length +
      " control replicates, " + Object.keys(D.traces.games).length + " demo pairings. Final results: " + (D.fin.status === "complete" ? "published" : D.fin.status === "partial" ? "stages 1 to 4 published, 5 and 6 pending" : "pending") + ".";
    initHow(); initFinal(); initReplay(); initLeaderboard(); initEvolution(); initChallengers();
  }).catch(fail);
})();
