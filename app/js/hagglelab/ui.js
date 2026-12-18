/* HaggleLab pages: home (the tool and the plain-language summary), plan (for the user's role only: the strategy and
   its idea, a round-by-round table in the user's own money, why it works, why we recommend it, where it came from,
   what beats it, the practice simulator), guide (one role at a time) and research (study.html).
   Data: data/hagglelab.json (docs/hagglelab_data.md). Every result number shown is read from that file at render
   time. Everything runs in the browser; nothing is sent anywhere. */
(function () {
  "use strict";
  var HL = window.HL, M = HL.model, B = HL.bots, R = HL.recommend, S = HL.simulate;
  var ICONS = (document.body && document.body.getAttribute("data-page") === "research2" ? "/" : "") + "img/icons.svg#i-";
  var EXAMPLE = { role: "buy", walk: "9500", low: "8000", high: "11000", cur: "$", opp: "all", prio: "50", pick: "rule" };
  var PICKS = ["rule", "simple", "max"];
  var STRATA = [["C_R", "Common haggling tactics"], ["L_R", "Published negotiation programs"], ["A_R", "Opponents written by AI agents"],
    ["H_R", "Computer models of human hagglers (not real people)"]];
  var GROUP_PHRASE = { all: "all four kinds of test opponents", people: "everyday hagglers (common tactics and computer models of human hagglers, not real people)",
    pro: "published negotiation programs", ai: "opponents written by AI agents" };
  var GROUP_SHORT = { all: "not sure (all kinds)", people: "an everyday haggler", pro: "a pro or software agent", ai: "an AI negotiator" };
  var GROUP_ROW = { people: "Everyday hagglers (common tactics and models of human hagglers)", pro: "Published negotiation programs",
    ai: "Opponents written by AI agents", all: "All test opponents (the four groups weighted equally)" };
  var CLASS_PHRASE = { ai: "designed by an AI agent in this study", control: "found by computer tuning", pocket: "a three-number rule found by a computer search over short, memorizable rules",
    theory: "from textbook bargaining theory", published: "a published negotiation program", tactics: "a common haggling tactic", derived: "a simplified version of an AI-designed strategy" };
  var ORIGIN_LABEL = { ai: "Designed by an AI agent in this study", control: "Found by computer tuning in this study", pocket: "Found by a computer search over short, memorizable rules in this study",
    theory: "From textbook bargaining theory", published: "A published negotiation program", tactics: "A common haggling tactic", derived: "Simplified from an AI-designed strategy in this study" };
  /** The three levels of effort (the glossary's names; the data file's tier names are not shown). */
  var TIERS = { 1: { name: "Memorize it", short: "A few numbers you can keep in your head" },
    2: { name: "One-page cheat sheet", short: "A short price table plus one or two if-then rules" },
    3: { name: "Needs a computer", short: "Too many numbers or calculations to follow by hand in the middle of a haggle" } };

  /** The attacker's name when the search built it from scratch: saying "an opponent built to beat it" twice adds nothing. */
  var GENERIC_ATTACKER = /^an opponent that a computer search built/i;

  // ---------- helpers ----------
  function $(id) { return document.getElementById(id); }
  function el(tag, attrs, kids) {
    var e = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === "text") e.textContent = attrs[k];
      else if (k === "class") e.className = attrs[k];
      else if (attrs[k] !== false && attrs[k] != null) e.setAttribute(k, attrs[k] === true ? "" : attrs[k]);
    });
    (kids || []).forEach(function (c) { if (c != null) e.appendChild(typeof c === "string" ? document.createTextNode(c) : c); });
    return e;
  }
  function icon(name, cls) {
    var s = document.createElementNS("http://www.w3.org/2000/svg", "svg"), u = document.createElementNS("http://www.w3.org/2000/svg", "use");
    s.setAttribute("class", cls || "icon"); s.setAttribute("aria-hidden", "true"); u.setAttribute("href", ICONS + name); s.appendChild(u);
    return s;
  }
  function clear(e) { while (e.firstChild) e.removeChild(e.firstChild); return e; }
  function getData() {
    // study.html uses root-absolute paths: with clean URLs it may be served at /research or /research/
    var url = document.body.getAttribute("data-page") === "research2" ? "/data/hagglelab.json" : "data/hagglelab.json";
    return fetch(url).then(function (r) { if (!r.ok) throw new Error(url + ": " + r.status); return r.json(); });
  }
  function query() {
    var q = {}; new URLSearchParams(location.search).forEach(function (v, k) { q[k] = v; }); return q;
  }
  function qs(o) { var p = new URLSearchParams(); Object.keys(o).forEach(function (k) { if (o[k] != null && o[k] !== "") p.set(k, o[k]); }); return p.toString(); }
  function remember(o) { try { localStorage.setItem("hl-last", JSON.stringify(o)); } catch (e) { /* ignore */ } }
  function recall() { try { return JSON.parse(localStorage.getItem("hl-last")) || null; } catch (e) { return null; } }
  function num(v) { var x = parseFloat(String(v == null ? "" : v).replace(/[, ]/g, "")); return isFinite(x) ? x : NaN; }
  function prioWords(p) {
    p = +p;
    if (p <= 0) return "All about the best price";
    if (p < 40) return "Mostly the best price";
    if (p <= 60) return "Balanced: price and safety count equally";
    if (p < 100) return "Mostly hard to take advantage of";
    return "All about not being taken advantage of";
  }
  function tierInfo(data, t) {
    var d = find((data && data.tiers) || [], function (x) { return x.tier === t; });
    return d && d.name ? { name: d.name, short: d.short || (TIERS[t] || {}).short || "" } : (TIERS[t] || { name: "Level " + t, short: "" });
  }
  /** A text written per role ({seller, buyer}) or shared by both: the role's own text. */
  function forRole(x, role) { return x && typeof x === "object" && !Array.isArray(x) ? x[role] || null : x; }
  function tierBadge(data, t) {
    var dots = el("span", { class: "tier-dots", "aria-hidden": "true" }, [1, 2, 3].map(function (i) { return el("i", { class: i <= t ? "on" : "" }); }));
    return el("span", { class: "tier tier-" + t, title: tierInfo(data, t).short }, [dots, tierInfo(data, t).name]);
  }
  function statusBanner(box, data, what) {
    if (!box || data.status === "final") return;
    box.hidden = false;
    clear(box).appendChild(icon("flag"));
    box.appendChild(el("span", { text: data.status === "placeholder"
      ? "Preview: the scores behind " + what + " are placeholders until the final results are in. The plans, the bots and the practice games work as described."
      : "Preliminary: " + what + " use development results, not the final test." }));
  }

  // ---------- user's situation ----------
  function situation(q) {
    var s = { role: q.role === "sell" ? M.SELLER : M.BUYER, walk: num(q.walk), low: num(q.low), high: num(q.high),
      cur: q.cur == null ? "$" : q.cur, opp: ["people", "pro", "ai", "all"].indexOf(q.opp) >= 0 ? q.opp : "all",
      prio: isFinite(num(q.prio)) ? M.clip(num(q.prio), 0, 100) : 50,
      pick: PICKS.indexOf(q.pick) >= 0 ? q.pick : (q.max === "1" ? "max" : (q.simple === "1" ? "simple" : "rule")) };
    s.ok = isFinite(s.walk) && isFinite(s.low) && isFinite(s.high) && s.high > s.low;
    if (s.ok) { s.scale = M.makeScale(s.low, s.high); s.value = s.scale.valueOf(s.walk); }
    return s;
  }
  function f1(x) { return x == null || !isFinite(x) ? "n/a" : (Math.round(x * 10) / 10).toFixed(1); }
  function pc(x) { return f1(x) + "%"; }
  /** A table cell: one decimal, or a dash when the value was not measured. */
  function dash(x) { return x == null || !isFinite(x) ? "\u2013" : f1(x); }
  /** A whole-number percentage for running text ("about 56%"); tables keep one decimal. */
  function pc0(x) { return x == null || !isFinite(x) ? "n/a" : Math.round(x) + "%"; }
  /** A bot description written for both roles ("As a seller: ... As a buyer: ..."), cut down to the bot's own role:
      the text before the first role marker plus that role's part. Text without markers is returned unchanged. */
  function roleOnly(text, role) {
    var re = /\b[Aa]s an? (seller|buyer)\b[:,]?\s*/g, m, parts = [], last = 0, pre = null, cur = null;
    text = text || "";
    while ((m = re.exec(text))) {
      if (pre === null) pre = text.slice(0, m.index); else parts.push([cur, text.slice(last, m.index)]);
      cur = m[1]; last = re.lastIndex;
    }
    if (pre === null) return text;
    parts.push([cur, text.slice(last)]);
    var mine = parts.filter(function (p) { return p[0] === role; }).map(function (p) { return p[1].replace(/[;,.\s]+$/, ""); });
    if (!mine.length) return text;
    var body = mine.join(". ");
    body = body.charAt(0).toUpperCase() + body.slice(1) + ".";
    pre = pre.replace(/[;,\s]+$/, "");
    return (pre ? pre + (/[.:!?]$/.test(pre) ? " " : ". ") : "") + body;
  }
  function lowerFirst(t) { return t ? t.charAt(0).toLowerCase() + t.slice(1) : t; }
  function find(list, pred) { for (var i = 0; i < (list || []).length; i++) if (pred(list[i])) return list[i]; return null; }
  function formatter(sit) {
    // with a currency symbol, amounts are shown to the cent at most, and every amount in a table shows the same
    // number of decimals ($9.80 and $8.00, never $9.8 and $8, never $0.220); without one, the range's own step
    var inc = sit.cur ? Math.max(sit.scale.inc, 0.01) : sit.scale.inc, dec = Math.max(0, -Math.round(Math.log10(inc)));
    var nd = sit.cur ? (dec > 0 ? 2 : 0) : Math.min(dec, 4);
    var nf = new Intl.NumberFormat("en-US", { minimumFractionDigits: nd, maximumFractionDigits: nd });
    var nfRaw = new Intl.NumberFormat("en-US", { minimumFractionDigits: nd, maximumFractionDigits: Math.max(nd, 4) });
    /** Step-rounded numbers with the step's decimals; an edge of the range (or the walk-away price) as typed. */
    function fmtN(p) { return Math.abs(p - +p.toFixed(nd)) > 1e-9 ? nfRaw.format(p) : nf.format(p); }
    /** A scale point in the user's money, rounded to the display step and kept inside the likely range. */
    function near(x) {
      var p = +(Math.round(sit.scale.toPrice(x) / inc) * inc).toFixed(nd);
      if (p < sit.low) p = +(Math.ceil(sit.low / inc - 1e-9) * inc).toFixed(nd);
      if (p > sit.high) p = +(Math.floor(sit.high / inc + 1e-9) * inc).toFixed(nd);
      return p;
    }
    /** The user's own price for a scale point: rounded to the display step, never past the walk-away price. */
    function own(x) {
      var p = near(x), w = sit.walk;
      if (sit.role === M.BUYER && p > w) p = +(Math.floor(w / inc + 1e-9) * inc).toFixed(nd);
      if (sit.role === M.SELLER && p < w) p = +(Math.ceil(w / inc - 1e-9) * inc).toFixed(nd);
      return Math.min(Math.max(p, Math.min(sit.low, w)), Math.max(sit.high, w));
    }
    return {
      price: function (x) { return sit.cur + fmtN(near(x)); },
      mine: function (x) { return sit.cur + fmtN(own(x)); },
      raw: function (p) { return sit.cur + nfRaw.format(p); },
      plain: function (x) { return near(x); },
      own: own, inc: inc, nd: nd
    };
  }

  // =====================================================================
  // Home
  // =====================================================================
  var CASES = {
    car: { role: "buy", walk: 9500, low: 8000, high: 11000, cur: "$", opp: "pro" },
    market: { role: "sell", walk: 150, low: 140, high: 260, cur: "$", opp: "people" },
    salary: { role: "sell", walk: 68000, low: 65000, high: 85000, cur: "$", opp: "pro" },
    freelance: { role: "sell", walk: 2400, low: 2000, high: 4000, cur: "$", opp: "people" },
    rent: { role: "buy", walk: 1850, low: 1600, high: 1950, cur: "$", opp: "pro" },
    vintage: { role: "buy", walk: 70, low: 40, high: 90, cur: "$", opp: "people" }
  };
  function initHome(data) {
    var form = $("tool");
    function setRole(r) {
      var sell = r === "sell";
      $("walk-label").textContent = sell ? "Your walk-away price (the least you'd take)" : "Your walk-away price (the most you'd pay)";
      $("walk-hint").textContent = sell ? "Below this, you'd rather keep it and walk away." : "Above this, you'd rather walk away.";
    }
    function setCur(c) { Array.prototype.forEach.call(form.querySelectorAll(".cur"), function (s) { s.textContent = c; }); form.classList.toggle("no-cur", !c); }
    function fill(o) {
      if (o.role) { form.elements.role.value = o.role; setRole(o.role); }
      ["walk", "low", "high"].forEach(function (k) { if (o[k] != null) form.elements[k].value = o[k]; });
      if (o.cur != null) { form.elements.cur.value = o.cur; setCur(o.cur); }
      if (o.opp) form.elements.opp.value = o.opp;
      if (o.prio != null) { form.elements.prio.value = o.prio; $("prio-say").textContent = prioWords(o.prio); }
      var pk = PICKS.indexOf(o.pick) >= 0 ? o.pick : (String(o.max) === "1" ? "max" : (String(o.simple) === "1" ? "simple" : null));
      if (pk) form.elements.pick.value = pk;
    }
    Array.prototype.forEach.call(form.elements.role, function (r) { r.addEventListener("change", function () { setRole(r.value); }); });
    form.elements.cur.addEventListener("change", function () { setCur(form.elements.cur.value); });
    form.elements.prio.addEventListener("input", function () { $("prio-say").textContent = prioWords(form.elements.prio.value); });
    var q = query();
    if (q.walk || q.low) fill(q);
    else if (q.role === "sell" || q.role === "buy") fill({ role: q.role });
    var picked = q.s && find(data.strategies, function (x) { return x.id === q.s && x.coach !== false; });
    if (picked) {         // a strategy picked from the guide: say so, and hide the choice of how to pick a plan
      var pf = $("pick-fs"), line = $("picked-line");
      if (pf) pf.hidden = true;
      if (line) {
        line.hidden = false;
        line.appendChild(document.createTextNode("Making a plan for " + picked.name + " (picked from the guide). "));
        line.appendChild(el("a", { href: "./" + (q.role ? "?" + qs({ role: q.role }) : "") + "#tool", text: "Clear the choice" }));
      }
    } else q.s = null;
    Array.prototype.forEach.call(document.querySelectorAll(".usecase"), function (b) {
      b.addEventListener("click", function () {
        fill(CASES[b.getAttribute("data-ex")]);
        form.scrollIntoView({ behavior: "smooth", block: "start" });
        $("walk").focus({ preventScroll: true });
      });
    });
    function showErr(id, inputs, msg) {
      var p = $(id); p.hidden = !msg; p.textContent = msg || "";
      inputs.forEach(function (i) { i.setAttribute("aria-invalid", msg ? "true" : "false"); });
    }
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var f = form.elements, walk = num(f.walk.value), low = num(f.low.value), high = num(f.high.value), bad = false;
      if (!isFinite(walk)) { showErr("walk-err", [f.walk], "Enter your walk-away price as a number."); bad = true; }
      else if (walk < 0) { showErr("walk-err", [f.walk], "Your walk-away price cannot be negative."); bad = true; }
      else showErr("walk-err", [f.walk], "");
      if (!isFinite(low) || !isFinite(high)) { showErr("range-err", [f.low, f.high], "Enter the low and the high end of the likely range."); bad = true; }
      else if (low < 0) { showErr("range-err", [f.low, f.high], "The range cannot start below zero."); bad = true; }
      else if (high <= low) { showErr("range-err", [f.low, f.high], "The high end must be above the low end."); bad = true; }
      else showErr("range-err", [f.low, f.high], "");
      if (bad) { (form.querySelector('[aria-invalid="true"]') || f.walk).focus(); return; }
      var o = { role: f.role.value, walk: walk, low: low, high: high, cur: f.cur.value, opp: f.opp.value, prio: f.prio.value, pick: f.pick.value, s: q.s };
      remember(o);
      location.href = "plan.html?" + qs(o);
    });
    renderFound(data);
  }
  /** The 'What we found' cards: every number from data.research.findings (copied from the result files). */
  function foundCards(data) {
    var F = (data.research || {}).findings, out = [];
    if (data.status !== "final" || !F) return null;
    var P = F.primary, Q = F.rule10, L = F.league, H = F.hardest || [], WB = F.whitebox;
    if (P) out.push({ id: "primary", icon: "target", cls: "", title: "The AI-designed strategy did not beat the computer-tuned strategy",
      value: pc(P.U_A) + " vs " + pc(P.U_C),
      text: "Against " + P.opponents + " test opponents that neither side had seen, " + P.A + " (the strategy the AI agents picked) kept " + pc(P.U_A) +
        " of the pie and " + P.C + " (the computer-tuned strategy) kept " + pc(P.U_C) + ". The difference is " + f1(P.delta) +
        " points (95% confidence interval " + f1(P.ci[0]) + " to " + f1(P.ci[1]) + ", the range the true difference very likely lies in, with the uncertainty measured across the test opponents): the AI-designed strategy did worse, not better. A haggle that ends without a deal counts as 0% for both sides." });
    if (Q && Q.best && Q.pick) out.push({ id: "rule10", icon: "trophy", cls: "sun", title: "The computer-tuned strategy needs a computer; an AI-designed cheat sheet comes within about 10%",
      value: Q.pick.name,
      text: Q.best.name + " kept the most of the pie (" + pc(Q.best.U) + ") and had the best worst-case share, what it keeps against an opponent built specifically to beat it (" + pc(Q.best.S_adv) +
        (WB ? "; an attacker that can read the strategy's rules holds it to " + pc(WB.C) + ", below every strategy written by AI agents, " + pc(WB.ai_min) + " to " + pc(WB.ai_max) : "") +
        "). But it is a rule with many tuned numbers that you cannot follow by hand. " + Q.pick.name + ", a one-page cheat sheet " +
        (CLASS_PHRASE[Q.pick.strategy_class] || "") + ", kept " + pc(Q.pick.U) + " (" + pc(Q.pick.S_adv) + " in the worst case). " +
        Q.best.name + " keeps " + pc(Q.ratio) + " more (95% CI " + pc(Q.ci[0]) + " to " + pc(Q.ci[1]) +
        "): the estimate is under the 10% rule's limit, but the interval reaches above it, so the margin is not certain. These numbers average buying and selling; HaggleLab applies a version of the same rule to your own role, so it may suggest a different plan. Looked at after the results were in." });
    if (L && L.robust_median && L.robust_median.length) out.push({ id: "learning", icon: "spark", cls: "plum", title: "More design cycles did not make the AI agents' strategies harder to beat",
      value: L.robust_median.map(f1).join(" → "),
      text: "The agents' balanced score (half their share of the pie, half their worst-case share against opponents built to beat them, new ones included) stayed flat over " + L.generations +
        " design cycles: the median, the typical strategy's score, went " + L.robust_median.map(f1).join(", ") + " and the best " + L.robust_best.map(f1).join(", ") +
        (L.heldout_leaders ? ". Each team's leading strategy did better against the test opponents in the second cycle than in the last" : "") + "." });
    if (H.length) out.push({ id: "hardest", icon: "shield", cls: "coral", title: "A few opponents beat almost everyone",
      value: H.slice(0, 2).map(function (h) { return h.name.replace(/ \(published (agent|negotiation program)\)$/, ""); }).join(" and "),
      text: "Lowest typical (median) share across the finalists: " + H.map(function (h) { return h.name.replace(/ \(published (agent|negotiation program)\)$/, "") + " (" + pc(h.median_share) + ")"; }).join("; ") +
        ". All three are published negotiation programs; the first two won international agent-negotiation competitions. They hardly give ground in five rounds, so most haggles with them end without a deal." });
    return out;
  }
  function renderFound(data) {
    var box = clear($("found-cards")), cards = foundCards(data), F = (data.research || {}).findings || {};
    Array.prototype.forEach.call(document.querySelectorAll("[data-count=bots]"), function (e) { e.textContent = String(data.bots.length); });
    if (!cards) {
      $("found-summary").textContent = "The final results are not in yet. These cards fill in once they are.";
      ["The AI-designed strategy against the computer-tuned strategy", "The best plan a person can follow", "Did the agents keep improving?", "The hardest opponents"].forEach(function (t) {
        box.appendChild(el("div", { class: "card result-card" }, [el("h3", { text: t }), el("span", { class: "pending" }, [icon("clock"), "Result pending"])]));
      });
      return;
    }
    var P = F.primary || {}, Q = F.rule10 || {}, FS = F.fair_shot, lf = $("limit-fair");
    if (FS && lf) {
      lf.hidden = false;
      lf.appendChild(el("b", { text: "A short AI competition against long computer tuning." }));
      lf.appendChild(document.createTextNode(" The AI agents' " + FS.gen_minutes.length + " design cycles lasted about " + FS.gen_minutes.slice(0, -1).join(", ") + " and " +
        FS.gen_minutes[FS.gen_minutes.length - 1] + " minutes. They tried " + FS.agent_candidates.toLocaleString("en-US") + " candidate strategies in all, never used the tuning tool in their workspace and never saw the tuning's strategies or scores. The computer-tuned strategy is the best of " +
        FS.control_seeds + " tuning runs that together tried " + FS.control_evals.toLocaleString("en-US") + " candidates. So the result compares AI design with computer tuning at this budget; it does not show that AI agents cannot beat computer tuning. (Looked at after the results were in.)"));
    }
    $("found-summary").textContent = "Share of the pie: the pie is the gap between the two sides' walk-away prices, and your share is the part you keep, averaged over all haggles, with failed ones counting as 0. " +
      "In short: " + P.A + ", the strategy the AI agents picked, did worse than " + P.C + ", the computer-tuned strategy. " +
      (Q.pick ? "But " + Q.pick.name + ", a one-page cheat sheet " + (CLASS_PHRASE[Q.pick.strategy_class] || "") + ", has the best balance of price and safety among the plans a person can follow by hand, with buying and selling combined (looked at after the results were in)." : "");
    cards.forEach(function (c) {
      box.appendChild(el("div", { class: "card result-card", "data-finding": c.id }, [el("span", { class: "bubble-icon " + c.cls }, [icon(c.icon)]),
        el("h3", { text: c.title }), el("div", { class: "value", text: c.value }), el("p", { class: "muted", text: c.text })]));
    });
  }

  // =====================================================================
  // Plan (one role only: everything below speaks to the user's role; a link switches to the other role)
  // =====================================================================
  function planHref(q, extra) {
    return "plan.html?" + qs(Object.assign({ role: q.role, walk: q.walk, low: q.low, high: q.high, cur: q.cur, opp: q.opp, prio: q.prio, pick: q.pick, s: q.s }, extra || {}));
  }
  function initPlan(data) {
    var q = query(), sit = situation(q);
    if (!sit.ok) {
      var box = $("plan-error"); box.hidden = false;
      box.appendChild(el("h1", { class: "h3", text: "Let's set up your plan first" }));
      box.appendChild(el("p", { class: "muted", text: "We need your walk-away price and a likely price range (with the high end above the low end)." }));
      box.appendChild(el("p", {}, [el("a", { class: "btn", href: "./" + (q.s ? "?" + qs({ s: q.s, role: q.role }) : "") + "#tool" }, ["Go to the tool", icon("arrow")])]));
      return;
    }
    if (wrongSide(sit)) {
      var eb = $("plan-error"); eb.hidden = false;
      eb.appendChild(el("h1", { class: "h3", text: "Check your numbers" }));
      eb.appendChild(el("p", { class: "muted", text: sit.role === M.BUYER
        ? "The most you would pay is below the whole likely price range, so every price in that range would leave you worse off than walking away. Check your numbers, or widen the range to include your walk-away price."
        : "The least you would accept is above the whole likely price range, so every price in that range would leave you worse off than walking away. Check your numbers, or widen the range to include your walk-away price." }));
      eb.appendChild(el("p", {}, [el("a", { class: "btn", href: "./?" + qs({ role: q.role, walk: q.walk, low: q.low, high: q.high, cur: q.cur, opp: q.opp, prio: q.prio, pick: sit.pick, s: q.s }) + "#tool" }, ["Change my numbers", icon("arrow")])]));
      return;
    }
    var fmt = formatter(sit);
    var rec = R.recommend(data.strategies, { group: sit.opp, role: sit.role, w: 1 - sit.prio / 100, mode: sit.pick });
    var top = rec && rec.pick.strategy, exec = rec && (rec.hand ? rec.hand.strategy : rec.pick.strategy), forced = null;
    if (q.s) {
      var f = find(data.strategies, function (x) { return x.id === q.s; });
      if (f && f.coach !== false) { forced = f; exec = f; }
    }
    if (!top || !exec) { $("plan-error").hidden = false; $("plan-error").textContent = "No strategy matches these settings."; return; }
    $("plan").hidden = false;
    $("change").href = "./?" + qs({ role: q.role, walk: q.walk, low: q.low, high: q.high, cur: q.cur, opp: q.opp, prio: q.prio, pick: sit.pick, s: q.s }) + "#tool";
    statusBanner($("plan-status"), data, "these recommendations");
    var group = find(data.groups, function (g) { return g.id === sit.opp; });
    var chips = [(sit.role === M.SELLER ? "Selling" : "Buying"), (sit.role === M.SELLER ? "The least you'd accept: " : "The most you'd pay: ") + fmt.raw(sit.walk),
      "Likely range " + fmt.raw(sit.low) + " to " + fmt.raw(sit.high), "Other side: " + (GROUP_SHORT[sit.opp] || (group ? group.name.toLowerCase() : sit.opp)), prioWords(sit.prio),
      { rule: "Best balance (the 10% rule)", simple: "Easiest to remember", max: "Maximum performance" }[sit.pick]];
    chips.forEach(function (c) { $("situation").appendChild(el("li", { text: c })); });
    if (sit.walk < sit.low || sit.walk > sit.high)      // only the side in the user's favor gets here (see wrongSide)
      $("situation").appendChild(el("li", { text: "Your walk-away price is outside the likely range, so every price in the range works for you. The plan treats it as the edge of the range." }));
    document.title = exec.name + " · Your haggling plan · HaggleLab";
    renderHero(data, sit, q, fmt, exec, top, rec, forced);
    renderTodo(data, sit, fmt, exec, top, rec, forced);
    renderWhy(sit, exec);
    renderRec(data, sit, exec, top, rec, forced);
    renderOrigin(sit, exec);
    renderWeak(data, sit, exec);
    initPractice(data, sit, fmt, exec, q);
    if (location.hash === "#practice") setTimeout(function () { $("practice").scrollIntoView(); }, 0);
  }
  /** The walk-away price is outside the range on the side where no price in the range is acceptable. */
  function wrongSide(sit) { return (sit.role === M.BUYER && sit.walk < sit.low) || (sit.role === M.SELLER && sit.walk > sit.high); }

  function rowOf(rec, s) { return rec && find(rec.ranked, function (r) { return r.strategy.id === s.id; }); }
  function playableTxt(s) { return s.coach === false ? (s.tier === 3 ? "needs a computer" : "is not in our practice simulator") : "is harder to follow"; }
  function roleWord(role) { return role === M.SELLER ? "seller" : "buyer"; }
  /** The strategy's own scores for the role (by_role), or the group's both-roles numbers if missing. */
  function roleScores(s, group, role) { return R.scoresFor(s, group, role); }
  function idea(s, role) { return forRole(s.idea, role) || s.description || ""; }
  /** The data's one-line "why", without its trailing both-roles numbers (the page shows the role's own). */
  function whyText(s) { return (s.why || "").replace(/\s*In the final test[\s\S]*$/, ""); }

  function renderHero(data, sit, q, fmt, s, top, rec, forced) {
    $("s-name").textContent = s.name;
    $("s-idea").textContent = idea(s, sit.role);
    $("s-tier").appendChild(tierBadge(data, s.tier));
    var lab = originLabel(s);
    if (lab) { var bd = $("s-badge"); bd.hidden = false; bd.appendChild(icon("spark")); bd.appendChild(document.createTextNode(lab)); }
    $("s-eyebrow").textContent = forced ? "The strategy you picked from the guide" : top !== s ? (s.tier === 3 ? "The top plan you can practice here" : "Your plan to follow by hand")
      : rec.mode === "simple" ? "Your easiest-to-remember plan" : rec.mode === "max" ? "The top performer for your settings" : "Your recommended strategy";
    var other = sit.role === M.SELLER ? M.BUYER : M.SELLER, oq = other === M.SELLER ? "sell" : "buy";
    $("role-now").textContent = "You are " + (sit.role === M.SELLER ? "selling" : "buying") + ". Everything on this page is for the " + roleWord(sit.role) + " only.";
    var link = $("role-switch"), flip = situation(Object.assign({}, q, { role: oq }));
    link.textContent = "See this as a " + roleWord(other) + " instead";
    link.href = wrongSide(flip) ? "./?" + qs({ role: oq, low: q.low, high: q.high, cur: q.cur, opp: q.opp, prio: q.prio, pick: sit.pick, s: q.s }) + "#tool"
      : planHref(q, { role: oq });
    link.parentNode.appendChild(el("p", { class: "muted small", text: wrongSide(flip)
      ? "Your walk-away price does not work for a " + roleWord(other) + " with this range, so this opens the tool to enter new numbers."
      : "Keeps your numbers: " + fmt.raw(sit.walk) + " then means " + (other === M.SELLER ? "the least you would accept." : "the most you would pay.") }));
    link.parentNode.appendChild(el("p", { class: "muted small", text: "Why buying and selling differ: the turns are not symmetric. The seller names the first price, and the buyer makes the last offer, which the seller can only accept or refuse. So the same strategy can do better on one side than on the other." }));
  }

  /** Reactive rules: moves that depend on the other side's offers, so the table shows the planned numbers only. */
  function reactiveRule(s, role, fmt, sit) {
    var fam = (s.js_impl || {}).family, p = (s.js_impl || {}).params || {};
    if (fam === "gate2") return role === M.SELLER
      ? "One rule depends on their offers: never ask less than the highest offer they have made so far."
      : "One rule depends on their prices: never offer more than the lowest price they have asked so far.";
    if (fam === "tft") return "This strategy copies the other side: after your opening price, each round you move your price by as much as they moved theirs last time, so most cells show the rule instead of an amount. You say yes when their offer is at least as good as the price you would name next, which moves with theirs.";
    if (fam === "holdout") {
      var d = p.delta == null ? 6 : p.delta, amt = fmt.raw(+(d * (sit.high - sit.low) / 100).toPrecision(6));
      return role === M.SELLER
        ? "In round 5, your ask depends on their offers: ask " + amt + " more than their latest offer (never less than your walk-away price, and no more than the top of the range). After that, the buyer answers once more, and you take any offer at or above your walk-away price."
        : "In round 5, your offer depends on their prices: offer " + amt + " less than their latest price (never more than your walk-away price, and no less than the bottom of the range). It is your last word: the seller can only say yes or no.";
    }
    return null;
  }
  /** Table cells that depend on the other side's moves: the rule in words (in the user's money), not a sample amount.
      Returns {offer, accept}: a text for the cell, or null to show the number. */
  function reactiveCells(s, role, row, fmt, sit, lim) {
    var fam = (s.js_impl || {}).family, p = (s.js_impl || {}).params || {}, seller = role === M.SELLER, out = { offer: null, accept: null };
    if (fam === "holdout" && row.round === M.ROUNDS) {
      var amt = fmt.raw(+((p.delta == null ? 6 : p.delta) * (sit.high - sit.low) / 100).toPrecision(6));
      out.offer = seller ? "Their latest offer + " + amt + " (at least " + fmt.mine(lim) + ")" : "Their latest price \u2212 " + amt + " (at most " + fmt.mine(lim) + ")";
    }
    if (fam === "tft") {
      var init = p.initial_frac == null ? 0.1 : p.initial_frac, pc1 = (Math.round(init * 1000) / 10) + "%";
      if (row.round === 2) out.offer = seller ? "Come down " + pc1 + " of the gap between your ask and their offer" : "Go up " + pc1 + " of the gap between your offer and their price";
      else if (row.round > 2) out.offer = seller ? "Come down as much as they last came up" : "Go up as much as they last came down";
      if (seller ? row.round < M.ROUNDS : row.round > 1) out.accept = seller ? "Yes if it is at least your next ask" : "Yes if it is at most your next offer";
    }
    return out;
  }

  function renderTodo(data, sit, fmt, s, top, rec, forced) {
    var seller = sit.role === M.SELLER;
    if (s !== top && !forced) {
      var r = rowOf(rec, s), note = $("exec-note"); note.hidden = false;
      note.appendChild(el("h3", {}, [icon("spark"), "Why this plan and not the top scorer"]));
      var nis = (top.tier === 3 ? "It needs a computer" : "It is not in our practice simulator") +
        (top.not_in_simulator ? ": " + lowerFirst(top.not_in_simulator).replace(/\.?$/, ".") : (top.tier === 3 ? ": too many numbers to follow by hand in the middle of a haggle." : "."));
      note.appendChild(el("p", { text: "The top scorer for your mix of price and safety is " + top.name + ". " + nis + " The plan below is " + s.name + " (" + tierInfo(data, s.tier).name.toLowerCase() + ")" +
        (r ? ", which kept about " + pc0(r.U) + " of the pie as a " + roleWord(sit.role) + "." : ".") +
        (s.tier === 3 ? " It is rated \u201cneeds a computer\u201d too, because each move depends on the other side's last move: the table gives the rule for each round, and the practice coach works out each move for you." : "") }));
    }
    $("todo-h").textContent = "Your five rounds as the " + roleWord(sit.role);
    var pl = S.planRows(s, sit.role, sit.value), rows = pl.rows, tb = clear($("plan-table"));
    tb.setAttribute("data-role", pl.role);
    $("rounds-intro").textContent = seller
      ? "Each round you name your price first. If the buyer says yes to it, you have a deal at that price. If they answer with an offer that reaches the amount in the last column, say yes; if not, go on to the next round. Their round-5 offer is their last, so your answer to it is final: yes if it reaches the amount, otherwise no deal. All prices are in your own money, worked out from your numbers."
      : "Each round the seller names a price first. If it is at or below the amount in the middle column, say yes. If not, make the offer in the last column; if the seller says yes to it, you have a deal at that price. Your round-5 offer is the last word: the seller can only say yes or no. All prices are in your own money, worked out from your numbers.";
    var heads = seller ? ["Round", "You ask", "Say yes if their offer is at least"] : ["Round", "Say yes if their price is at most", "Otherwise offer"];
    tb.appendChild(el("thead", {}, [el("tr", {}, heads.map(function (h, i) { return el("th", { scope: "col", text: h, class: i ? "num" : "" }); }))]));
    var body = el("tbody");
    function thr(x, last) {
      if (x === undefined) return el("span", { class: "muted", text: "Depends on their earlier offers" });
      if (x == null) return el("span", { class: "muted", text: last && seller ? "Say no: no deal" : (last ? "Don't say yes" : "Don't say yes yet") });
      return el("b", { text: fmt.mine(x) });
    }
    var lim = M.betterOf(sit.role, pl.walkAway, B.ctx(M.makeState(sit.role, sit.value, [])).res);
    rows.forEach(function (row) {
      var last = row.round === M.ROUNDS, rn = el("th", { scope: "row", text: "Round " + row.round }), rc = reactiveCells(s, sit.role, row, fmt, sit, lim);
      var oc = el("td", { class: "num" }, [rc.offer ? el("span", { class: "rule-cell", text: rc.offer }) : el("b", { text: fmt.mine(row.offer) })]);
      var ac = el("td", { class: "num" }, [rc.accept ? el("span", { class: "rule-cell", text: rc.accept }) : thr(row.accept, last)]);
      if (last && seller && row.accept != null) ac.appendChild(el("span", { class: "muted small cell-note", text: "Your final answer. Below this, say no." }));
      if (last && !seller) oc.appendChild(el("span", { class: "muted small cell-note", text: "Your last offer. They can only say yes or no." }));
      body.appendChild(el("tr", { class: last ? "last" : "" }, seller ? [rn, oc, ac] : [rn, ac, oc]));
    });
    tb.appendChild(body);
    var rr = reactiveRule(s, sit.role, fmt, sit);
    if (rr) { $("reactive").hidden = false; $("reactive").textContent = rr; }
    var sn = (s.steps_note || {})[sit.role], ths = rows.map(function (r) { return r.accept; }).filter(function (x) { return typeof x === "number"; });
    var uneven = ths.some(function (x, i) { return i > 0 && (seller ? x > ths[i - 1] : x < ths[i - 1]); });
    if (!sn && uneven) sn = "The \u201csay yes\u201d amounts go up and down from round to round. That is not a mistake: it is how the strategy's designer tuned them, and the table shows them as designed.";
    var little = (seller ? 100 - sit.value : sit.value) < 5, shown = {};
    rows.forEach(function (r) { shown[fmt.mine(r.offer)] = 1; if (typeof r.accept === "number") shown[fmt.mine(r.accept)] = 1; });
    // a note about uneven limits makes no sense next to a table whose amounts all come out the same
    if (sn && /\bpoints?\b/.test(sn)) sn += " (A point is 1% of your likely range, here " + fmt.raw(+((sit.high - sit.low) / 100).toPrecision(6)) + ".)";
    if (sn && !little && Object.keys(shown).length > 1) { $("steps-note").hidden = false; $("steps-note").textContent = sn; }
    var c = B.ctx(M.makeState(sit.role, sit.value, [])), floor = M.betterOf(sit.role, pl.walkAway, c.res), ul = $("rules");
    if (little) ul.appendChild(el("li", {}, [el("b", { text: "Little room: " }), "your walk-away price is at or near the " +
      (seller ? "high" : "low") + " end of the likely range, so there is almost nothing to haggle over and most prices in the plan come out the same."]));
    ul.appendChild(el("li", {}, [el("b", { text: "Your limit: " }), "never agree to " + (seller ? "less than " : "more than ") + fmt.mine(floor) +
      " with this plan. If nothing better is on offer at the end, walk away: no deal beats a bad deal."]));
    ul.appendChild(el("li", {}, [el("b", { text: "Take your time: " }), "waiting costs nothing in this game, so most deals close in the last round."]));
    var cs = (s.cheat_sheet || {})[sit.role];
    if (cs && cs.length) {
      $("rule-behind").hidden = false;
      cs.forEach(function (line) { $("cheat-list").appendChild(el("li", { text: line })); });
      var exact = sit.scale.toScale(sit.walk), edge = sit.walk < sit.low || sit.walk > sit.high, kept = Math.abs(exact - sit.value) > 1e-9;
      $("cheat-scale").textContent = "The rule is written on a 0 to 100 scale: 0 is the low end of your likely range (" + fmt.raw(sit.low) + ") and 100 is the high end (" + fmt.raw(sit.high) +
        "), so \u201cbid 0\u201d means the bottom of your range and \u201cask 100\u201d the top. Your " + (seller ? "cost" : "value") + " in the rule is your walk-away price, " + fmt.raw(sit.walk) + ", which is " +
        (edge ? "outside the range, so the plan uses the edge of the scale (" + f1(sit.value) + ")." : kept ? "at the edge of the range; the plan keeps it just inside the scale, at " + f1(sit.value) + "."
          : "about " + f1(sit.value) + " on this scale.") +
        " The table above is this rule worked out in your own money, rounded to the nearest " + sit.cur + new Intl.NumberFormat("en-US", { minimumFractionDigits: fmt.nd, maximumFractionDigits: fmt.nd }).format(fmt.inc) + "." +
        (seller ? " In the rule, your answer to their offer counts as the start of your next round; the table shows it in the round where they made the offer." : "");
    }
  }

  function renderWhy(sit, s) {
    var box = clear($("s-why")), mot = (s.motivation || {})[sit.role], seller = sit.role === M.SELLER;
    if (!(mot && mot.length) && !whyText(s)) { $("why").hidden = true; return; }
    box.appendChild(el("p", { class: "muted small", text: seller
      ? "How to read the percentages: \u201cyour room\u201d is the distance from your walk-away price up to the top of your likely range, so \u201c35% of your room\u201d means 35% of the way from your walk-away price to the top. \u201cPoints\u201d are hundredths of your likely range."
      : "How to read the percentages: \u201c60% of your value\u201d means 60% of the way from the bottom of your likely range up to your walk-away price. \u201cPoints\u201d are hundredths of your likely range." }));
    if (mot && mot.length) mot.forEach(function (p) { box.appendChild(leadPara(p)); });
    else box.appendChild(el("p", { text: whyText(s) }));
    // the note on why the AI pick lost (or how the computer-tuned strategy won) is about selling
    if (s.after_test && seller) box.appendChild(el("p", { class: "after-test" }, [el("b", { text: "Looked at after the results were in. " }),
      s.after_test.replace(/^[^:]*\(looked at after the results were in\):\s*/, function (m) { return m.split(" (")[0] + ": "; })]));
  }

  /** A reasoning paragraph whose short opening sentence ("Why one firm last bid.") reads as its heading. */
  function leadPara(p) {
    var m = /^((?:Why|How|What|Where)[^.:]{2,70}[.:])\s+/.exec(p || "");
    return m ? el("p", {}, [el("span", { class: "lead-in", text: m[1] }), " " + p.slice(m[0].length)]) : el("p", { text: p });
  }

  /** Two shares side by side: whole percentages, unless they would round to the same number. */
  function pcPair(a, b) { return a != null && b != null && Math.round(a) === Math.round(b) && Math.abs(a - b) >= 0.05 ? [pc(a), pc(b)] : [pc0(a), pc0(b)]; }

  /** Why we recommend it: the role's numbers against the chosen group, the 10% rule, the runner-up. */
  function reasonParas(data, sit, s, top, rec, forced) {
    var gp = GROUP_PHRASE[sit.opp] || GROUP_PHRASE.all, me = rowOf(rec, s), ti = tierInfo(data, s.tier), rw = roleWord(sit.role), out = [];
    if (!rec || !me) return [s.name + " has no score for these settings."];
    var b = rec.bestU, pair = pcPair(me.U, b && b.strategy.id !== s.id ? b.U : null);
    out.push("As a " + rw + " against " + gp + ", " + s.name + " kept about " + pair[0] + " of what was on the table on average, counting haggles that ended without a deal as zero. " +
      (me.S_adv != null ? "Against an opponent built specifically to beat this strategy, it " + (me.S_adv >= 40 ? "still kept about " : "kept only about ") + pc0(me.S_adv) + "." : ""));
    if (!forced && me.S_adv != null && me.S_adv < 35 && rec.w > 0.5) out.push("That worst case is low. Your slider puts " + (rec.w >= 1 ? "all" : "most") + " of the weight on price, so it counted for " +
      (rec.w >= 1 ? "nothing" : "little") + " in this pick. If the other side might study how you haggle, or could be a program built to exploit you, move the slider toward \u201chard to take advantage of\u201d for a safer plan.");
    if (!forced && b && b.strategy.id !== s.id && me.U < 0.75 * b.U && rec.w < 0.5) out.push("That share is low: the best here on what it keeps, " + b.strategy.name + ", keeps about " + pc0(b.U) + ". Your slider puts " + (rec.w <= 0 ? "all" : "most") +
      " of the weight on not being taken advantage of, so this pick gives up price for safety. If a good price matters to you too, move the slider toward \u201cbest price\u201d.");
    var cut = function (u, sc) { return "Within 10% means the best does at most 10% better: here a share kept of at least " + f1(u) + "% and a mix of at least " + f1(sc) + "."; };
    var rule = "The 10% rule: if a simpler plan comes within 10% of the best, both on what it keeps and on your mix of price and safety, we recommend the simpler one. " + cut(rec.uMin, rec.sMin);
    if (forced) out.push("You picked this strategy from the guide. For your settings we would recommend " + (rec.hand ? rec.hand.strategy.name : rec.pick.strategy.name) + ".");
    else if (top !== s) out.push("You asked for maximum performance. The top scorer for your mix of price and safety, " + top.name + ", kept about " + pc0(rec.pick.U) +
      (rec.pick.S_adv != null ? " (" + pc0(rec.pick.S_adv) + " against an opponent built to beat it)" : "") + ", but it " + playableTxt(top) +
      ". So here is the highest-scoring plan " + (s.tier === 3 ? "you can practice here (the coach works out its moves for you): " : "you can follow by hand: ") + s.name + "." +
      (b && b.U > me.U && b.strategy.id !== top.id && b.strategy.id !== s.id ? " The best on what it keeps, " + b.strategy.name + ", keeps about " + pair[1] + " against your plan's " + pair[0] + "." : ""));
    else if (rec.mode === "max") out.push("It has the top score for your settings. You asked for maximum performance, so we skipped the 10% rule.");
    else if (rec.mode === "simple") out.push("You asked for the plan that is easiest to remember, so we looked only at rules you can memorize: a few numbers you can keep in your head.");
    else if (rec.fallback) {
      var bb = rec.best.strategy, bbPlay = bb.coach !== false, bNo = b.strategy.coach === false, cuts = "a share kept of at least " + f1(rec.puMin) + "% and a mix of at least " + f1(rec.psMin);
      out.push(rule + " Here no plan you can follow by hand comes within 10% of the best on both counts: " + b.strategy.name + " keeps the most (about " + pair[1] + ")" +
        (bNo ? " but " + playableTxt(b.strategy) : "") +
        (bb.id !== b.strategy.id ? ", and " + bb.name + " has the best mix of price and safety" + (bbPlay ? " but keeps only about " + pc0(rec.best.U) + ", far below the best" : bb.coach === false ? " but " + playableTxt(bb) : "") : "") +
        ". So we applied the same rule to the plans you can follow by hand, measured against the best of them" + (me.withinPlayable
          ? " (" + cuts + "): " + s.name + " is the simplest that qualifies."
          : ". None of them reaches both cut-offs (" + cuts + "), so we picked the one with the best mix: " + s.name + ".") +
        (bNo && b.U > me.U && me.U >= rec.puMin - 1e-9 ? " Against these opponents every plan you can follow by hand trails " + b.strategy.name + "; that gap is the cost of a plan that does not need a computer." : ""));
    }
    else if (rec.best.strategy.id === s.id && b.strategy.id === s.id) out.push(rule + " " + s.name + " is the best for your settings, and " + (s.tier === 1 ? "it is already among the simplest plans (memorize it)." : "nothing simpler comes within 10% of it."));
    else {
      var bNot = b.strategy.coach === false, bHarder = !bNot && b.strategy.tier > s.tier;
      var peers = rec.ranked.filter(function (r) { return r.within && r.strategy.coach !== false && r.strategy.tier === s.tier && r.strategy.id !== s.id; });
      out.push(rule + (b.strategy.id === s.id ? " " + s.name + " keeps the most here (about " + pair[0] + ")."
        : " The best here on what it keeps is " + b.strategy.name + ", with about " + pair[1] + (bNot ? ", but it " + playableTxt(b.strategy) : bHarder ? ", but it is harder to follow (" + tierInfo(data, b.strategy.tier).name.toLowerCase() + ")" : "") + ".") +
        (b.strategy.id === s.id ? (s.tier === 1 ? " It is also among the simplest plans (memorize it)." : " Nothing simpler comes within 10% of it.") : bNot || bHarder
          ? " " + s.name + " comes within the 10% and is " + (peers.length ? "among the simplest plans that do (" + ti.name.toLowerCase() + "), and of those it scores highest on your mix." : "the simplest plan that does (" + ti.name.toLowerCase() + ").")
          : " " + s.name + " also comes within the 10%, is just as simple, and scores higher on your mix of price and safety."));
    }
    if (!forced) {
      var near = rec.ranked.filter(function (r) { return r.inPool && r.strategy.id !== s.id && r.strategy.coach !== false && Math.abs(r.score - me.score) <= 2; });
      var nn = near.slice(0, 3).map(function (r) { return r.strategy.name; }), semi = nn.some(function (x) { return x.indexOf(",") >= 0; });
      if (near.length) out.push("This is a close call: " + (nn.length < 2 ? nn[0] : nn.slice(0, -1).join(semi ? "; " : ", ") + (semi ? "; and " : " and ") + nn[nn.length - 1]) +
        (near.length > 1 ? " are" : " is") + " within 2 points of this plan on your mix. The difference is small, so " + (near.length > 1 ? "any of them is a reasonable alternative." : "it is a reasonable alternative."));
    }
    var ru = rec.runnerUp && rec.runnerUp.strategy.id !== s.id ? rec.runnerUp : null;
    if (!forced && ru) out.push("Runner-up: " + ru.strategy.name + ", which kept about " + pc0(ru.U) + (ru.S_adv != null ? " (" + pc0(ru.S_adv) + " against an opponent built to beat it)" : "") + ".");
    return out;
  }

  function renderRec(data, sit, s, top, rec, forced) {
    var rw = roleWord(sit.role), box = $("s-reason");
    $("pie-note").textContent = "How to read the numbers: the pie is the gap between the most the buyer would pay and the least the seller would accept; your share of the pie is the part you keep. " +
      "Each number averages thousands of simulated haggles against test opponents that neither side had practiced against (for the common tactics: the same kinds as in practice, with new settings), and a haggle that ends without a deal counts as 0% for both sides. " +
      "So 50% means you kept half of what was on the table on average, failed haggles included, not that every deal was split evenly." +
      (rec && rec.byRole ? " These numbers are for " + rw + "s only: a breakdown of the final test by role, looked at after the results were in (the study's headline numbers average buying and selling)." : "");
    reasonParas(data, sit, s, top, rec, forced).forEach(function (t) { box.appendChild(el("p", { text: t })); });
    if (data.status !== "final") box.appendChild(el("p", { class: "muted small", text: "Placeholder scores for now." }));
    if (rec) {
      var tb = el("table", { class: "alt-table" });
      tb.appendChild(el("thead", {}, [el("tr", {}, ["Strategy", "How hard", "Share kept", "Worst case", "Your mix", ""].map(function (h, i) { return el("th", { scope: "col", text: h, class: i >= 2 && i <= 4 ? "num" : "" }); }))]));
      var body = el("tbody"), cutDone = false, sMin = rec.fallback && rec.psMin != null ? rec.psMin : rec.sMin;
      rec.ranked.forEach(function (r) {
        var note = r.strategy.id === s.id ? "Your plan" : r.strategy.coach === false ? (r.strategy.tier === 3 ? "Needs a computer; not in the simulator" : "Not in the simulator")
          : (r.within ? "Within 10%" : (r.withinPlayable ? "Within 10% of the best you can play" : ""));
        var cls = r.strategy.id === s.id ? "pick" : (r.within || r.withinPlayable ? "" : "out");
        if (!cutDone && rec.mode !== "max" && r.inPool && r.score < sMin - 1e-9) { cls += " cut"; cutDone = true; }
        body.appendChild(el("tr", { class: cls.trim() }, [
          el("td", { text: r.strategy.name }), el("td", { text: tierInfo(data, r.strategy.tier).name }),
          el("td", { class: "num", text: pc(r.U) }), el("td", { class: "num", text: pc(r.S_adv) }), el("td", { class: "num", text: f1(r.score) }), el("td", { text: note })]));
      });
      tb.appendChild(body);
      $("alts").appendChild(tb);
      $("alts").appendChild(el("p", { class: "muted small", text: "For " + rw + "s against " + (GROUP_PHRASE[sit.opp] || GROUP_PHRASE.all) +
        ". Share kept: your share of the pie. Worst case: what it keeps against an opponent built specifically to beat it. Your mix: the slider's blend of the two." +
        (rec.mode !== "max" ? " The dashed line marks the 10% cut-off on your mix (" + f1(sMin) + "): plans below it are more than 10% behind" +
          (rec.fallback ? " the best plan you can follow by hand" : " the best") + "; a plan also needs a share kept of at least " + f1(rec.fallback && rec.puMin != null ? rec.puMin : rec.uMin) + "%." : "") }));
    }
    // per-group table: this plan (as the role) against the best for the role in the chosen group
    var b = rec && rec.bestU && rec.bestU.strategy.id !== s.id ? rec.bestU.strategy : null;
    $("groups-h").textContent = "How it did as a " + rw + " against each kind of opponent";
    var gt = el("table", { class: "alt-table groups" }), heads = ["Opponents", s.name, "Deals made"].concat(b ? [b.name] : []);
    gt.appendChild(el("thead", {}, [el("tr", {}, heads.map(function (h, i) { return el("th", { scope: "col", text: h, class: i ? "num" : "" }); }))]));
    var gb = el("tbody");
    ["people", "pro", "ai", "all"].forEach(function (g) {
      var mine = roleScores(s, g, sit.role);
      if (!mine) return;
      var th = roleScores(b || s, g, sit.role);
      gb.appendChild(el("tr", { class: g === sit.opp ? "pick" : "" }, [el("td", { text: GROUP_ROW[g] }),
        el("td", { class: "num", text: pc(mine.U) }), el("td", { class: "num", text: mine.deal_rate == null ? "n/a" : Math.round(100 * mine.deal_rate) + "%" })]
        .concat(b ? [el("td", { class: "num", text: th ? pc(th.U) : "n/a" })] : [])));
    });
    gt.appendChild(gb);
    $("s-groups").appendChild(gt);
    $("s-roles").textContent = "Share of the pie kept as a " + rw + ", and how often a deal was made." + (b ? " The last column shows " + b.name + ", the best on this for your settings." : "") +
      " Your choice of opponent is highlighted.";
  }

  function originLabel(s) { return (s.origin && s.origin.label) || ORIGIN_LABEL[s.strategy_class] || ""; }
  /** The closest published ideas that concern this role (an entry may be marked for one role only). */
  function closestFor(o, role) { return ((o && o.closest_published) || []).filter(function (c) { return !c.role || c.role === role; }); }
  function renderOrigin(sit, s) {
    var o = s.origin, lab = originLabel(s), box = $("origin-body"), role = sit.role;
    if (!lab) return;
    $("origin").hidden = false;
    box.appendChild(el("p", { class: "origin-label" }, [icon("spark"), lab]));
    var det = o && forRole(o.detail, role), stm = o && forRole(o.statement, role);
    if (det) box.appendChild(el("p", { text: det }));
    var cp = closestFor(o, role);
    if (cp.length) {
      box.appendChild(el("h3", { class: "origin-sub", text: "The closest published ideas" }));
      box.appendChild(el("ul", { class: "origin-list" }, cp.map(function (c) {
        var df = forRole(c.differs, role);
        return el("li", {}, [el("b", { text: c.name }), c.citation ? el("span", { class: "muted", text: " (" + c.citation + ")" }) : null, df ? el("span", { text: ". " + df }) : null]);
      })));
    }
    if (stm) box.appendChild(el("p", { class: "origin-statement", text: stm }));
  }

  function renderWeak(data, sit, s) {
    var ex = s.exploitability || {}, box = clear($("s-exploit")), rw = roleWord(sit.role), key = "S_adv_" + sit.role;
    var mine = ex[key] != null ? ex[key] : ex.S_adv;
    box.appendChild(el("span", { class: "bubble-icon coral" }, [icon("shield")]));
    box.appendChild(el("h3", { text: "How easy is it to take advantage of?" }));
    if (mine == null) box.appendChild(el("p", { class: "muted", text: "Not measured for this strategy." }));
    else {
      var rk = data.strategies.filter(function (x) { var e = x.exploitability || {}; return (e[key] != null ? e[key] : e.S_adv) != null; })
        .map(function (x) { var e = x.exploitability; return { s: x, v: e[key] != null ? e[key] : e.S_adv }; }).sort(function (a, b) { return b.v - a.v; });
      var pos = rk.map(function (x) { return x.s; }).indexOf(s) + 1;
      var txt = "We used a computer to build opponents designed specifically to beat this strategy. When you are the " + rw + ", the strongest of them " + (mine >= 40 ? "still leaves you about " : "leaves you only about ") + pc0(mine) +
        " of the pie (averaged over all haggles, failed ones counted as 0; 50% would be half the pie on average). That ranks it " + pos + " of " + rk.length + " strategies here.";
      var cs = (s.counters || []).filter(function (c) { return c.when_you_are === sit.role; });
      if (cs.length && cs[0].attacker_name && !GENERIC_ATTACKER.test(cs[0].attacker_name)) txt += " The opponent that did this: " + lowerFirst(cs[0].attacker_name.replace(/\.$/, "")) + ".";
      box.appendChild(el("p", { text: txt }));
      if (ex.S_adv_whitebox != null) {
        var worse = ex.S_adv_whitebox < ex.S_adv - 2;     // "does better" only for a real drop, not a rounding-level one
        box.appendChild(el("p", { class: "wb", text: "An attacker that can read the strategy's rules " + (worse ? "does better: it holds it to about " : "holds it to about ") + pc0(ex.S_adv_whitebox) +
          " (buying and selling combined)." + (worse ? " Knowing exactly how you play is the way to beat this plan, so keep your plan to yourself." : "") }));
      }
    }
    $("weak-note").textContent = (s.weaknesses || []).length ? "The opponents that held it lowest in the final test. These shares are for buying and selling combined; the study did not split them by role." : "";
    var grid = clear($("weak"));
    (s.weaknesses || []).forEach(function (w) {
      grid.appendChild(el("div", { class: "card weak" }, [
        el("h3", {}, [icon("shield"), w.opponent_name]),
        el("div", { class: "share" }, [el("b", { text: pc(w.share) }), " of the pie"]),
        el("dl", {}, [el("dt", { text: "What it cost" }), el("dd", { text: w.why }), el("dt", { text: "Best plan against it" }), el("dd", { text: w.counter })])]));
    });
    if (!(s.weaknesses || []).length) grid.appendChild(el("p", { class: "muted", text: "No standout weakness found." }));
  }

  // ---------- practice simulator ----------
  function initPractice(data, sit, fmt, strategy, q) {
    var coachFn = S.strategyFn(strategy.js_impl, strategy.plan_template);
    var seed = isFinite(num(q.seed)) ? num(q.seed) : Math.floor(Math.random() * 1e9), rand = M.rng(seed);
    var grid = $("bots"), cards = {}, sess = null, bot = null;
    $("offer-cur").textContent = sit.cur;
    var inp = $("offer");
    inp.step = String(sit.scale.inc);
    $("prac-intro").textContent = "Pick an opponent. You play the " + roleWord(sit.role) + "; the bot's walk-away price is hidden and drawn at random, as in the research game. The coach plays " +
      strategy.name + " and shows its move on each turn. Prices move in steps of 1% of your range, so a typed price may be rounded slightly.";
    function botName(b) { return (b.name_by_role && b.name_by_role[M.other(sit.role)]) || b.name; }
    data.bots.forEach(function (b) {
      var card = el("button", { class: "bot-card", type: "button", "aria-pressed": "false", "data-bot": b.id }, [
        el("span", { class: "diff diff-" + b.difficulty, text: b.difficulty + (b.kind === "advanced" ? " · advanced" : "") }),
        el("span", { class: "nm", text: botName(b) }), el("span", { class: "ds", text: roleOnly(b.description, M.other(sit.role)) })]);
      card.addEventListener("click", function () { start(b); });
      cards[b.id] = card; grid.appendChild(card);
    });
    function start(b) {
      bot = b;
      Object.keys(cards).forEach(function (id) { cards[id].setAttribute("aria-pressed", id === b.id ? "true" : "false"); });
      sess = new S.Session({ userRole: sit.role, userValue: sit.value, bot: S.strategyFn(b.js_impl), coach: coachFn, rand: rand });
      $("arena").hidden = false; $("debrief").hidden = true; $("offer-err").hidden = true;
      $("vs").textContent = "You (" + (sit.role === M.SELLER ? "seller" : "buyer") + ") vs " + botName(b);
      render();
      if (sess.userTurn()) inp.focus({ preventScroll: true });
    }
    function say(m, kind) { return el("div", { class: "msg " + kind }, m); }
    function render() {
      var g = sess.game, log = clear($("log")), you = sit.role;
      log.appendChild(say([roleOnly(bot.tip, M.other(you))], "sys"));
      g.moves.forEach(function (mv) {
        // a round header before the seller's move that opens it (not before an acceptance), so an acceptance stays under the round of the offer it accepts
        if (mv.kind !== "accept" && mv.t % 2 === 0 && mv.t < M.T) log.appendChild(say(["Round " + (mv.t / 2 + 1)], "sys"));
        var mine = mv.role === you, who = mine ? "You" : botName(bot), kind = mine ? "you" : "them", body;
        if (mv.kind === "offer") body = [el("span", { class: "who", text: who + (mv.role === M.SELLER ? " ask" + (mine ? "" : "s") : " offer" + (mine ? "" : "s")) }), el("span", { class: "amt", text: fmt.price(mv.price) })];
        else if (mv.kind === "accept") body = [el("span", { class: "who", text: who }), "Accept" + (mine ? "" : "s") + " " + fmt.price(mv.price) + ". Deal!"];
        else if (mv.kind === "walk") body = [el("span", { class: "who", text: who }), mv.t === M.T ? (mine ? "Say no. No deal." : "Says no. No deal.") : (mine ? "Walk away." : "Walks away.")];
        else body = ["Invalid move: no deal."];
        log.appendChild(say(body, kind));
      });
      log.scrollTop = log.scrollHeight;
      var pips = clear($("pips")), t = M.turn(g), cur = g.ended ? -1 : M.roundOf(t) - 1;
      pips.appendChild(document.createTextNode(g.ended ? "Finished" : "Round " + M.roundOf(t) + " of 5"));
      for (var i = 0; i < M.ROUNDS; i++) pips.appendChild(el("i", { class: g.ended || i < cur ? "done" : (i === cur ? "now" : "") }));
      var st = sess.state(), my = sess.userTurn();
      $("moves").hidden = g.ended;
      $("offer-form").hidden = st.finalResponse;
      $("btn-offer").disabled = !my; inp.disabled = !my;
      var acc = $("btn-accept");
      acc.disabled = !my || st.standing === M.NO_PRICE;
      acc.lastChild.textContent = st.standing === M.NO_PRICE ? "Accept" : "Accept " + fmt.price(st.standing);
      $("btn-walk").lastChild.textContent = st.finalResponse ? "Say no (no deal)" : "Walk away";
      if (my && !inp.value) inp.placeholder = st.standing === M.NO_PRICE ? "Your opening price" : "Your price";
      renderCoach();
      if (g.ended) showDebrief();
    }
    function renderCoach() {
      var box = clear($("coach-body"));
      if (!$("coach-on").checked) { box.appendChild(el("p", { class: "muted", text: "The coach is hidden. Play on your own, then compare in the debrief." })); return; }
      if (!sess || sess.game.ended) { box.appendChild(el("p", { class: "muted", text: "Game over. See how you did, then play again." })); return; }
      var a = sess.advice();
      box.appendChild(el("p", { class: "muted small", text: "Your plan, " + strategy.name + ", would now:" }));
      var txt = a.kind === "offer" ? (sit.role === M.SELLER ? "Ask " : "Offer ") + fmt.price(a.price)
        : a.kind === "accept" ? "Accept " + fmt.price(sess.state().standing) : (sess.state().finalResponse ? "Say no" : "Walk away");
      box.appendChild(el("div", { class: "say", text: txt }));
      if (a.kind === "offer") {
        var use = el("button", { class: "btn ghost", type: "button", id: "coach-use" }, ["Use this price"]);
        use.addEventListener("click", function () { inp.value = fmt.plain(a.price); inp.focus(); });
        box.appendChild(use);
      }
    }
    var pendingWarn = null;
    function showErr(m) { var p = $("offer-err"); p.hidden = !m; p.textContent = m || ""; inp.setAttribute("aria-invalid", m ? "true" : "false"); }
    function move(action) {
      var err = sess.act(action);
      if (err) { showErr(err); return; }
      showErr(""); inp.value = ""; render();
    }
    $("offer-form").addEventListener("submit", function (ev) {
      ev.preventDefault();
      var p = num(inp.value);
      if (!isFinite(p)) return showErr("Type a price first.");
      if (p < sit.low || p > sit.high) return showErr("Keep to the likely range, " + fmt.raw(sit.low) + " to " + fmt.raw(sit.high) + ".");
      var price = Math.round(M.clip(sit.scale.toScale(p), 0, 100)), st = sess.state(), seller = sit.role === M.SELLER;
      // warn once (the same price sent again goes through): past your walk-away price, or at least as good as their standing price
      var key = String(p) + "|" + M.turn(sess.game);
      if (pendingWarn !== key) {
        var past = seller ? p < sit.walk : p > sit.walk;
        var crosses = st.standing !== M.NO_PRICE && (seller ? price <= st.standing : price >= st.standing);
        var msg = "";
        if (past) msg = "That is " + (seller ? "below the least you would accept (" : "above the most you would pay (") + fmt.raw(sit.walk) + "). ";
        if (crosses) msg += "Their price is already " + fmt.price(st.standing) + (seller ? ", at or above" : ", at or below") + " this; you could accept their price instead. ";
        if (msg) { pendingWarn = key; return showErr(msg + "Send it again to go ahead anyway."); }
      }
      pendingWarn = null;
      move({ kind: "offer", price: price });
    });
    $("btn-accept").addEventListener("click", function () { move({ kind: "accept" }); });
    $("btn-walk").addEventListener("click", function () { move({ kind: "walk" }); });
    $("coach-on").addEventListener("change", renderCoach);
    function pct(x) { return Math.round(x) + "%"; }
    /** The round of the offer that ended the game: an acceptance at turn t takes the offer made at turn t - 1. */
    function dealRound(g) { return M.roundOf(g.deal ? Math.max(0, g.endTurn - 1) : g.endTurn); }
    function showDebrief() {
      var d = sess.debrief(), g = d.game, box = clear($("debrief")), you = sit.role;
      box.hidden = false;
      var round = dealRound(g);
      box.appendChild(el("h3", { text: g.deal ? "Deal at " + fmt.price(g.price) + " in round " + round : "No deal" }));
      var theirs = fmt.price(d.botValue);
      box.appendChild(el("p", { class: "muted", text: "Their hidden walk-away price was " + theirs + ". The pie, the room between the two walk-away prices, ran from " +
        fmt.price(Math.min(g.cost, g.value)) + " to " + fmt.price(Math.max(g.cost, g.value)) + "." }));
      var bar = el("div", { class: "pie", role: "img", "aria-label": "Your share of the pie: " + pct(d.userShare) }, [el("i")]);
      var w = M.clip(d.userShare, 0, 100);
      bar.firstChild.style.width = w + "%";
      if (you === M.BUYER) bar.firstChild.style.left = "0"; else bar.firstChild.style.right = "0";
      box.appendChild(bar);
      box.appendChild(el("div", { class: "pie-legend" }, [el("span", { text: you === M.BUYER ? "Your part" : "Their part" }), el("span", { text: you === M.BUYER ? "Their part" : "Your part" })]));
      box.appendChild(el("div", { class: "scores" }, [
        el("div", { class: "score" }, [el("b", { text: pct(d.userShare) }), el("span", { text: "Your share of the pie" })]),
        el("div", { class: "score" }, [el("b", { text: d.coachShare == null ? "n/a" : pct(d.coachShare) }), el("span", { text: "What your plan would have got" })]),
        el("div", { class: "score" }, [el("b", { text: "50%" }), el("span", { text: "An even split" })])]));
      box.appendChild(el("p", { class: "muted small", text: "Shares use the exact prices before rounding." }));
      var rp = d.replay, note;
      if (d.userShare < 0) note = "You agreed past your walk-away price, so you lost on this deal. The walk-away rule exists for exactly this.";
      else if (rp) note = "Same bot, same hidden prices, with " + strategy.name + " in your seat: " + (rp.deal ? "deal at " + fmt.price(rp.price) + " in round " + dealRound(rp) + "." : "no deal.");
      if (note) box.appendChild(el("p", { text: note }));
      var again = el("button", { class: "btn", type: "button", id: "btn-again" }, ["Play again", icon("arrow")]);
      again.addEventListener("click", function () { start(bot); });
      var other = el("button", { class: "btn ghost", type: "button" }, ["Try another bot"]);
      other.addEventListener("click", function () { $("bots").scrollIntoView({ behavior: "smooth" }); cards[bot.id].focus({ preventScroll: true }); });
      box.appendChild(el("div", { class: "move-btns" }, [again, other]));
      box.focus({ preventScroll: true });
    }
    if (q.bot && data.bots.some(function (b) { return b.id === q.bot; })) start(data.bots.filter(function (b) { return b.id === q.bot; })[0]);
  }

  // =====================================================================
  // Guide (one role at a time: a buyer/seller toggle re-renders every card)
  // =====================================================================
  function initGuide(data) {
    statusBanner($("guide-status"), data, "the scores");
    var last = recall() || EXAMPLE, box = $("guide"), items = [], q = query();
    var role = q.role === "sell" || (!q.role && last.role === "sell") ? M.SELLER : M.BUYER, filter = "all";
    var botByCode = {};
    data.bots.forEach(function (b) { botByCode[b.code_name] = b; });
    function practiceHref(b) { return "plan.html?" + qs(Object.assign({}, last, { role: role === M.SELLER ? "sell" : "buy", bot: b.id })) + "#practice"; }
    function card(s) {
      var b = botByCode[s.code_name], rw = roleWord(role), sc = roleScores(s, "all", role);
      var kids = [el("div", { class: "kind-tag", text: "Strategy" }), el("h3", { text: s.name }),
        el("div", { class: "meta" }, [tierBadge(data, s.tier), originLabel(s) ? el("span", { class: "origin-badge" }, [icon("spark"), originLabel(s)]) : null]),
        el("p", { text: idea(s, role) })];
      var cs = (s.cheat_sheet || {})[role];
      if (cs && cs.length) {
        kids.push(el("div", { class: "sub", text: "How to play it as the " + rw }));
        kids.push(el("ol", { class: "steps" }, cs.map(function (line) { return el("li", { text: line }); })));
        var sn = (s.steps_note || {})[role];
        if (sn) kids.push(el("p", { class: "muted small", text: sn }));
        kids.push(el("p", { class: "muted small", text: "Prices here are on a 0 to 100 scale: 0 is the low end of the likely price range and 100 the high end. The tool works them out in your own money." }));
      }
      var mot = (s.motivation || {})[role];
      if ((mot && mot.length) || whyText(s)) kids.push(el("details", { class: "more-inline" }, [el("summary", { text: "Why it works" })].concat(
        (mot && mot.length ? mot : [whyText(s)]).map(function (p) { return el("p", { class: "muted", text: p }); }))));
      if (sc && sc.U != null) kids.push(el("p", { class: "small" }, [el("b", { text: "As a " + rw + ": " }), "kept about " + pc0(sc.U) + " of the pie against all test opponents" +
        (sc.S_adv != null ? ", and about " + pc0(sc.S_adv) + " against an opponent built specifically to beat it" : "") + "."]));
      var o = s.origin, odet = o && forRole(o.detail, role), ostm = o && forRole(o.statement, role), ocp = closestFor(o, role);
      if (o && (odet || ocp.length)) {
        var ok = [el("summary", { text: "Where it came from" })];
        if (odet) ok.push(el("p", { class: "muted", text: odet }));
        if (ocp.length) ok.push(el("ul", {}, ocp.map(function (c) {
          var df = forRole(c.differs, role);
          return el("li", { class: "muted" }, [el("b", { text: c.name }), c.citation ? " (" + c.citation + ")" : "", df ? ". " + df : ""]);
        })));
        if (ostm) ok.push(el("p", { class: "muted small", text: ostm }));
        kids.push(el("details", { class: "more-inline" }, ok));
      }
      if (s.coach === false) kids.push(el("p", { class: "muted small", text: "Not in the practice simulator: " + lowerFirst(s.not_in_simulator || "it has not been ported to the browser.") }));
      var cn = (s.counters || []).filter(function (c) { return c.when_you_are === role; })[0];
      if ((s.weaknesses || []).length || cn) {
        kids.push(el("div", { class: "sub", text: "Weak against" }));
        var li = (s.weaknesses || []).map(function (w) { return el("li", {}, [el("b", { text: w.opponent_name + ": " }), w.counter]); });
        if (cn && cn.attacker_name) li.push(el("li", {}, [el("b", { text: "An opponent built to beat it: " }), (GENERIC_ATTACKER.test(cn.attacker_name) ? "" : cn.attacker_name.charAt(0).toUpperCase() + cn.attacker_name.slice(1).replace(/\.?$/, ". ")) +
          "As a " + rw + " you " + (cn.your_share >= 40 ? "still keep" : "keep only") + " about " + pc0(cn.your_share) + " against " + (GENERIC_ATTACKER.test(cn.attacker_name) ? "the strongest one a computer search built." : "it.")]));
        kids.push(el("ul", {}, li));
      }
      if (s.code_name) kids.push(el("p", { class: "muted small code-line" }, ["Code name in the research: ", el("span", { class: "code", text: s.code_name })]));
      var acts = s.coach === false ? [] : [el("a", { class: "btn", href: "./?" + qs({ s: s.id, role: role === M.SELLER ? "sell" : "buy" }) + "#tool" }, ["Use this strategy", icon("arrow")])];
      if (b) acts.push(el("a", { class: "btn ghost", href: practiceHref(b) }, ["Practice against it"]));
      kids.push(el("div", { class: "actions" }, acts));
      return el("article", { class: "card guide-card", id: "s-" + s.id }, kids);
    }
    function botCard(b) {
      return el("article", { class: "card guide-card", id: "s-" + b.id }, [el("div", { class: "kind-tag", text: "Practice bot" }), el("h3", { text: (b.name_by_role && b.name_by_role[M.other(role)]) || b.name }),
        el("div", { class: "meta" }, [el("span", { class: "diff diff-" + b.difficulty, text: b.difficulty })]),
        el("p", { text: roleOnly(b.description, M.other(role)) }), el("div", { class: "sub", text: "How to handle it" }), el("p", { class: "muted", text: roleOnly(b.tip, M.other(role)) }),
        el("div", { class: "actions" }, [el("a", { class: "btn ghost", href: practiceHref(b) }, ["Practice against it"])])]);
    }
    function applyFilter() { items.forEach(function (it) { it.el.hidden = !(filter === "all" || (filter === "bots" ? it.bot : it.tier === +filter.slice(1))); }); }
    function render() {
      clear(box); items = [];
      data.bots.forEach(function (b) { b._merged = false; });
      data.strategies.forEach(function (s) {
        var b = botByCode[s.code_name];
        if (b) b._merged = true;
        var c = card(s); items.push({ el: c, tier: s.tier, bot: !!b }); box.appendChild(c);
      });
      data.bots.filter(function (b) { return !b._merged; }).forEach(function (b) { var c = botCard(b); items.push({ el: c, tier: 0, bot: true }); box.appendChild(c); });
      applyFilter();
      Array.prototype.forEach.call(document.querySelectorAll(".role-toggle [data-role]"), function (x) { x.setAttribute("aria-pressed", x.getAttribute("data-role") === role ? "true" : "false"); });
      var rn = $("guide-role-note");
      if (rn) rn.textContent = "Showing every strategy as the " + roleWord(role) + ". The numbers are the " + roleWord(role) + "'s share of the pie in the final test (a haggle without a deal counts as 0%), a breakdown by role looked at after the results were in.";
    }
    Array.prototype.forEach.call(document.querySelectorAll(".role-toggle [data-role]"), function (btn) {
      btn.addEventListener("click", function () {
        role = btn.getAttribute("data-role") === M.SELLER ? M.SELLER : M.BUYER;
        try { history.replaceState(null, "", "?" + qs({ role: role === M.SELLER ? "sell" : "buy" }) + location.hash); } catch (e) { /* ignore */ }
        render();
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll(".filter"), function (btn) {
      btn.addEventListener("click", function () {
        filter = btn.getAttribute("data-f");
        Array.prototype.forEach.call(document.querySelectorAll(".filter"), function (x) { x.setAttribute("aria-pressed", x === btn ? "true" : "false"); });
        applyFilter();
      });
    });
    render();
  }

  // =====================================================================
  // Research (study.html): every number from data.research.findings and data.strategies
  // =====================================================================
  function initResearch(data) {
    var F = (data.research || {}).findings, D = (F || {}).design || {};
    if (data.status !== "final" || !F) {
      var st = $("r-status"); st.hidden = false; st.textContent = "The final results are not in yet; this page fills in once they are.";
      return;
    }
    var steps = [
      ["AI agents design strategies", D.agents + " AI agents in " + D.islands + " teams wrote strategies as computer code over " + D.generations +
        " design cycles, learning from each other's results and trying to beat each other's strategies."],
      ["The conventional toolkit", "Alongside them: textbook theory, published negotiation programs, common tactics and computer tuning, in which a computer tries thousands of settings of a fixed 26-number strategy template by trial and error and keeps the best (" +
        D.control_seeds + " separate tuning runs)."],
      ["One final test, the same for both", D.ranking_set + " finalists, including each side's pick, played once against " + D.opponents +
        " test opponents that neither side had seen: common tactics, published programs, strategies written by other AI agents and computer models of human hagglers (not real people)."],
      ["A stress test", "For every strategy, a computer built opponents designed specifically to beat it. The share a strategy keeps against the strongest of them is its worst-case share."]];
    steps.forEach(function (x, i) { $("r-steps").appendChild(el("div", { class: "card" }, [el("span", { class: "num", text: String(i + 1) }), el("h3", { text: x[0] }), el("p", { class: "muted", text: x[1] })])); });
    var P = F.primary, W = F.without_H, box = $("r-main");
    box.appendChild(el("div", { class: "duel" }, [
      el("div", {}, [el("span", { class: "muted small", text: "The AI agents' pick" }), el("b", { text: P.A }), el("span", { class: "big", text: pc(P.U_A) })]),
      el("div", {}, [el("span", { class: "muted small", text: "The computer-tuned strategy" }), el("b", { text: P.C }), el("span", { class: "big", text: pc(P.U_C) })])]));
    box.appendChild(el("p", { text: "Share of the pie kept against the " + P.opponents + " test opponents that neither side had seen, averaged over every haggle (a haggle that ends without a deal counts as 0% for both sides). " +
      "The test decided before seeing the results compared the two picks: difference " + f1(P.delta) + " points (95% confidence interval " + f1(P.ci[0]) + " to " + f1(P.ci[1]) +
      ": the range the true difference very likely lies in, with the uncertainty measured across the test opponents, not only across the simulated games), labeled “" + P.label + "”" +
      (/worse/.test(P.label) ? ", the label fixed in advance for an interval that lies wholly below zero: the AI agents' pick did worse" : "") + ". The computer-tuned strategy also had the better worst-case share (" + pc(P.S_adv_C) + " against " + pc(P.S_adv_A) + ")." +
      (F.whitebox ? " Against an attacker that can read the strategy's rules the order reverses: " + P.C + " keeps " + pc(F.whitebox.C) + " and " + P.A + " " + pc(F.whitebox.A) +
        "; every strategy written by the AI agents (" + pc(F.whitebox.ai_min) + " to " + pc(F.whitebox.ai_max) + ") keeps more than every computer-tuned one (" +
        pc(F.whitebox.control_min) + " to " + pc(F.whitebox.control_max) + ")." : "") }));
    if (W) box.appendChild(el("p", { class: "muted", text: "Leaving out the computer models of human hagglers, the gap is smaller but still there: " + f1(W.delta) +
      " points (95% CI " + f1(W.ci[0]) + " to " + f1(W.ci[1]) + ")." }));
    if ((F.family1 || []).length) {
      var sg = function (x) { return (x > 0 ? "+" : "") + f1(x); };
      box.appendChild(el("p", { class: "muted", text: "The AI agents' pick against simpler yardsticks (decided before seeing the results; the intervals are adjusted because " + F.family1.length + " comparisons were made at once): " +
        F.family1.map(function (x) {
          return (x.label === "no clear difference" ? "no clear difference from " : x.label === "AI pick lower" ? "below " : "above ") + x.name + " (" +
            (x.name.indexOf("(") < 0 && CLASS_PHRASE[x.strategy_class] ? CLASS_PHRASE[x.strategy_class] + "; " : "") + sg(x.delta) + " points, 95% CI " + f1(x.ci[0]) + " to " + f1(x.ci[1]) + ")";
        }).join("; ") + "." }));
    }
    var Q = F.rule10, rb = $("r-rule"), T = F.prespec_rule10;
    if (T) rb.appendChild(el("p", { text: "Decided before seeing the results: the AI agents' pick, " + T.A + ", is itself a cheat sheet, so the rule was not needed for it; it keeps " +
      pc(T.ratio) + " more than its own simplified version, " + T.T + (T.ci ? " (95% CI " + pc(T.ci[0]) + " to " + pc(T.ci[1]) + ")" : "") + "." }));
    if (Q && Q.best && Q.pick) {
      rb.appendChild(el("p", { class: "sub", text: "Across all strategies (looked at after the results were in):" }));
      rb.appendChild(el("p", { text: "The 10% rule: if a simpler strategy comes within 10% of the best, use the simpler one. The best on share of the pie against the test opponents is " + Q.best.name +
        " (" + pc(Q.best.U) + "; " + pc(Q.best.S_adv) + " worst-case share), the computer-tuned strategy, which needs a computer." }));
      rb.appendChild(el("p", { text: Q.pick.name + ", a cheat sheet " + (CLASS_PHRASE[Q.pick.strategy_class] || "") + ", kept " + pc(Q.pick.U) + " and " + pc(Q.pick.S_adv) +
        ". " + Q.best.name + " keeps " + pc(Q.ratio) + " more (95% CI " + pc(Q.ci[0]) + " to " + pc(Q.ci[1]) + "), under 10% on the estimate, so a person following the rule uses " +
        Q.pick.name + ". These numbers average buying and selling; HaggleLab's tool applies a version of the same rule to the user's own role (also looked at after the results were in), so for a buyer or a seller alone it may suggest another plan." }));
      if (Q.pocket) rb.appendChild(el("p", { text: "Against the best memorize-it rule, " + Q.pocket.name + " (" + pc(Q.pocket.U) + "), the gap is " + pc(Q.pocket_ratio) + " (95% CI " +
        pc(Q.pocket_ci[0]) + " to " + pc(Q.pocket_ci[1]) + "): above 10% on the estimate, although the interval includes 10%." }));
      rb.appendChild(el("p", { class: "muted small", text: "Looked at after the results were in (exploratory): computed in hindsight on the final test's results." }));
    }
    var L = F.league, lb = $("r-learn");
    if (L) {
      lb.appendChild(el("p", { text: "On the measure that does not reward gaming the attackers the agents could see (the balanced score: half share of the pie, half worst-case share against opponents built to beat them, new ones included), the AI agents' competition barely moved over " +
        L.generations + " design cycles: median " + L.robust_median.map(f1).join(" → ") + ", best " + L.robust_best.map(f1).join(" → ") + "." }));
      var HL2 = L.heldout_leaders;
      if (HL2 && HL2.I && HL2.II) lb.appendChild(el("p", { text: "Against the test opponents, each team's leading strategy improved from the first design cycle to the second (team 1 " +
        pc(HL2.I[0]) + " to " + pc(HL2.I[1]) + ", team 2 " + pc(HL2.II[0]) + " to " + pc(HL2.II[1]) + ") and then fell back (" + pc(HL2.I[2]) + ", " + pc(HL2.II[2]) +
        "), mostly against opponents written by AI agents. After the second cycle the agents switched to firm, readable floors that resist attackers but close fewer deals with unseen opponents (looked at after the results were in)." }));
      lb.appendChild(el("p", { class: "muted", text: "So more design cycles did not make the strategies harder to beat, at least over this short run." }));
    }
    var FS = F.fair_shot, fb = $("r-fair");
    if (FS && fb) {
      var mins = FS.gen_minutes.slice(0, -1).join(", ") + " and " + FS.gen_minutes[FS.gen_minutes.length - 1];
      var bs = FS.ai_beat_all_but_one_S2 || [];
      [["Fair in the protocol's sense.", " Same game, same practice opponents, same scoring and selection rule, and both sides stopped after the same " + FS.gen_minutes.length + " design cycles."],
       ["But the AI agents were handicapped.", " They never saw the computer tuning's strategies or scores, did not know it was the comparison, and never ran the tuning tool that was in their workspace. They tried " +
         FS.agent_candidates.toLocaleString("en-US") + " candidates in design cycles lasting about " + mins + " minutes; the " + FS.control_seeds + " tuning runs together tried " +
         FS.control_evals.toLocaleString("en-US") + " and played " + f1(FS.games_ratio) + " times as many games. The short cycles were a departure from the plan, listed in the protocol."],
       ["The computer tuning's lead comes from one of its " + FS.control_seeds + " runs.", bs.length ? " " + bs.length + " of the " + FS.ai_entries + " AI-written entries, " + bs.slice(0, 2).join(" and ") +
         " among them, beat " + (FS.control_seeds - 1) + " of the " + FS.control_seeds + " tuning winners on the balanced score against the test opponents (half share of the pie, half worst-case share)." : ""],
       ["The AI agents' pick looked better than it was when it was chosen.", " A small attacker run at selection time overstated how hard " + P.A + " is to beat (" + pc(FS.A_sadv_selection) +
         ", against " + pc(FS.A_sadv_final) + " in the final test)."],
       ["What it means.", " This is a result about AI design against computer tuning, at this budget, in one short run. It does not show that AI agents cannot beat computer tuning."]
      ].forEach(function (x) { fb.appendChild(el("p", {}, [el("b", { text: x[0] }), x[1]])); });
      fb.appendChild(el("p", { class: "muted small", text: "Looked at after the results were in (exploratory)." }));
    }
    var PO = F.population, pb = $("r-pop");
    if (PO && pb) {
      pb.appendChild(el("p", { text: "Computer tuning ran " + PO.n_controls + " times; its pick is the best of the " + PO.n_controls + " winners. Against the other " + (PO.n_controls - 1) +
        " (" + pc(PO.ctrl_U[0]) + " to " + pc(PO.ctrl_U[1]) + " of the pie; " + pc(PO.ctrl_Sadv[0]) + " to " + pc(PO.ctrl_Sadv[1]) + " worst-case share), the best entries of the " +
        PO.n_agents + " AI agents (" + pc(PO.ai_U[0]) + " to " + pc(PO.ai_U[1]) + "; " + pc(PO.ai_Sadv[0]) + " to " + pc(PO.ai_Sadv[1]) + ") gave up about " +
        f1(PO.med_U[1] - PO.med_U[0]) + " points of share (medians " + pc(PO.med_U[0]) + " against " + pc(PO.med_U[1]) + " for all " + PO.n_controls +
        " tuning winners) and were harder to beat (" + pc(PO.med_Sadv[0]) + " against " + pc(PO.med_Sadv[1]) + " worst-case share). Only the computer-tuned pick beat them on both." }));
      if (PO.method_mean != null) pb.appendChild(el("p", { text: P.A + " was below " + (PO.A_below_all ? "every" : "the average") + " tuning winner (average gap " + f1(PO.method_mean) +
        " points, 95% CI " + f1(PO.method_ci[0]) + " to " + f1(PO.method_ci[1]) + "; decided before seeing the results). The ranges and medians are descriptive." }));
    }
    var tb = $("r-table"), hd = ["Strategy", "Where it came from", "How hard", "Common tactics", "Published programs", "Written by AI agents", "Human models (not real people)", "All", "Worst case", "Rule-reading attacker"];
    tb.appendChild(el("thead", {}, [el("tr", {}, hd.map(function (h, i) { return el("th", { scope: "col", text: h, class: i >= 3 ? "num" : "" }); }))]));
    var body = el("tbody");
    data.strategies.slice().sort(function (a, b) { return b.U_R2 - a.U_R2; }).forEach(function (s) {
      var ex = s.exploitability || {};
      body.appendChild(el("tr", {}, [el("td", {}, [el("b", { text: s.name }), el("br"), el("span", { class: "code", text: s.code_name })]),
        el("td", { text: originLabel(s) || s.strategy_class || "" }), el("td", { text: tierInfo(data, s.tier).name })].concat(
        STRATA.map(function (st) { return el("td", { class: "num", text: dash((s.U_strata || {})[st[0]]) }); }),
        [el("td", { class: "num", text: dash(s.U_R2) }), el("td", { class: "num", text: dash(ex.S_adv) }), el("td", { class: "num", text: dash(ex.S_adv_whitebox) })])));
    });
    tb.appendChild(body);
    var H = F.hardest || [];
    if (H.length) $("r-hard").textContent = "Hardest opponents (lowest median share across the finalists): " +
      H.map(function (h) { return h.name + ", " + pc(h.median_share); }).join("; ") + ".";
  }

  // ---------- boot ----------
  var page = document.body.getAttribute("data-page");
  getData().then(function (data) {
    if (page === "home") initHome(data);
    else if (page === "plan") initPlan(data);
    else if (page === "guide") initGuide(data);
    else if (page === "research2") initResearch(data);
    document.body.setAttribute("data-ready", "1");
  }).catch(function (e) {
    var m = el("div", { class: "banner", role: "alert", text: "Sorry, something went wrong loading HaggleLab's data (" + e.message + ")." });
    var main = $("main"); main.insertBefore(m, main.firstChild);
  });
})();
