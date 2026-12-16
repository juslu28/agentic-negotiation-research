/* HaggleLab pages: home (the tool and the plain-language summary), plan (recommendation, reasoning, weaknesses,
   five-round plan, practice simulator), guide and research (study.html).
   Data: data/hagglelab.json (docs/hagglelab_data.md). Every result number shown is read from that file at render
   time. Everything runs in the browser; nothing is sent anywhere. */
(function () {
  "use strict";
  var HL = window.HL, M = HL.model, B = HL.bots, R = HL.recommend, S = HL.simulate;
  var ICONS = (document.body && document.body.getAttribute("data-page") === "research2" ? "/" : "") + "img/icons.svg#i-";
  var EXAMPLE = { role: "buy", walk: "9500", low: "8000", high: "11000", cur: "$", opp: "all", prio: "50", pick: "rule" };
  var PICKS = ["rule", "simple", "max"];
  var STRATA = [["C_R", "Common haggling tactics"], ["L_R", "Published negotiation agents"], ["A_R", "AI-written opponents"],
    ["H_R", "Models of human hagglers (synthetic, not people)"]];
  var GROUP_STRATA = { people: ["C_R", "H_R"], pro: ["L_R"], ai: ["A_R"], all: ["C_R", "L_R", "A_R", "H_R"] };
  var GROUP_PHRASE = { all: "all the held-out opponents", people: "everyday hagglers (common tactics and synthetic models of human hagglers, not people)",
    pro: "published negotiation agents", ai: "AI-written opponents" };
  var CLASS_PHRASE = { ai: "written by an AI agent", control: "found by automated search", pocket: "a pocket rule found by search",
    theory: "from bargaining theory", published: "a published negotiation agent", tactics: "a common haggling tactic", derived: "a version of the AI league's pick" };
  var HARD_PHRASE = { control: "it is a rule with many tuned numbers", published: "it is a published negotiation agent with its own timetable",
    theory: "it keeps a running estimate of how stubborn the other side is" };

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
  function tierInfo(data, t) { return (data.tiers || []).filter(function (x) { return x.tier === t; })[0] || { name: "Tier " + t, short: "" }; }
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
  function find(list, pred) { for (var i = 0; i < (list || []).length; i++) if (pred(list[i])) return list[i]; return null; }
  function formatter(sit) {
    var inc = sit.scale.inc, dec = Math.max(0, -Math.round(Math.log10(inc)));
    var nf = new Intl.NumberFormat(undefined, { minimumFractionDigits: dec > 0 ? Math.min(dec, 2) : 0, maximumFractionDigits: Math.min(dec, 2) });
    return {
      price: function (x) { return sit.cur + nf.format(Math.round(sit.scale.toPrice(x) / inc) * inc); },
      raw: function (p) { return sit.cur + nf.format(p); },
      plain: function (x) { return +(Math.round(sit.scale.toPrice(x) / inc) * inc).toFixed(Math.min(dec, 2)); }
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
    if (P) out.push({ id: "primary", icon: "target", cls: "", title: "The AI agents' pick did not beat automated search",
      value: pc(P.U_A) + " vs " + pc(P.U_C),
      text: "Against " + P.opponents + " opponents it had never met, " + P.A + " (the AI league's pick) kept " + pc(P.U_A) +
        " of the pie and " + P.C + " (the automated search's pick) " + pc(P.U_C) + ". The difference is " + f1(P.delta) +
        " points (95% confidence interval " + f1(P.ci[0]) + " to " + f1(P.ci[1]) + "): the AI pick did worse, not better." });
    if (Q && Q.best && Q.pick) out.push({ id: "rule10", icon: "trophy", cls: "sun", title: "The search pick needs a computer; an AI-written cheat sheet comes within about 10%",
      value: Q.pick.name,
      text: Q.best.name + " kept the most of the pie (" + pc(Q.best.U) + ") and was the hardest to take advantage of by a searched attacker (" + pc(Q.best.S_adv) +
        (WB ? "; an attacker that reads its code holds it to " + pc(WB.C) + ", below every AI-written plan, " + pc(WB.ai_min) + " to " + pc(WB.ai_max) : "") +
        "), but it is a rule with many tuned numbers that you cannot follow by hand. " + Q.pick.name + ", a cheat sheet " +
        (CLASS_PHRASE[Q.pick.strategy_class] || "") + ", kept " + pc(Q.pick.U) + " (" + pc(Q.pick.S_adv) + " against its toughest attacker). " +
        Q.best.name + " earns " + pc(Q.ratio) + " more surplus (95% CI " + pc(Q.ci[0]) + " to " + pc(Q.ci[1]) +
        "): the estimate is under the 10% rule's limit, but the interval reaches above it, so the margin is not certain. HaggleLab recommends " + Q.pick.name + " with that caveat. Worked out after the test (exploratory)." });
    if (L && L.robust_median && L.robust_median.length) out.push({ id: "learning", icon: "spark", cls: "plum", title: "More rounds of discovery did not make the agents more robust",
      value: L.robust_median.map(f1).join(" → "),
      text: "The agents' robust score (half surplus, half the share kept against the toughest attacker, freshly searched ones included) stayed flat over " + L.generations +
        " rounds of discovery: the median went " + L.robust_median.map(f1).join(", ") + " and the best " + L.robust_best.map(f1).join(", ") +
        (L.heldout_leaders ? ", and each island leader's score on the held-out opponents fell in the last round" : "") + "." });
    if (H.length) out.push({ id: "hardest", icon: "shield", cls: "coral", title: "A few opponents beat almost everyone",
      value: H.slice(0, 2).map(function (h) { return h.name.replace(/ \(published agent\)$/, ""); }).join(" and "),
      text: "Lowest median share across the ranked strategies: " + H.map(function (h) { return h.name + " (" + pc(h.median_share) + ")"; }).join("; ") +
        ". All three are published negotiation agents; the first two won international agent-negotiation competitions." });
    return out;
  }
  function renderFound(data) {
    var box = clear($("found-cards")), cards = foundCards(data), F = (data.research || {}).findings || {};
    Array.prototype.forEach.call(document.querySelectorAll("[data-count=bots]"), function (e) { e.textContent = String(data.bots.length); });
    if (!cards) {
      $("found-summary").textContent = "The final results are not in yet. These cards fill in once they are.";
      ["The AI agents' pick against automated search", "The best plan a person can follow", "Did the agents keep improving?", "The hardest opponents"].forEach(function (t) {
        box.appendChild(el("div", { class: "card result-card" }, [el("h3", { text: t }), el("span", { class: "pending" }, [icon("clock"), "Result pending"])]));
      });
      return;
    }
    var P = F.primary || {}, Q = F.rule10 || {}, FS = F.fair_shot, lf = $("limit-fair");
    if (FS && lf) {
      lf.hidden = false;
      lf.appendChild(el("b", { text: "A short AI league against a large search." }));
      lf.appendChild(document.createTextNode(" The AI agents' " + FS.gen_minutes.length + " rounds of discovery lasted about " + FS.gen_minutes.slice(0, -1).join(", ") + " and " +
        FS.gen_minutes[FS.gen_minutes.length - 1] + " minutes. They tried " + FS.agent_candidates.toLocaleString("en-US") + " candidate strategies in all, never used the search tool in their workspace and never saw the search's strategies or scores. The search's pick is the best of " +
        FS.control_seeds + " searches that together evaluated " + FS.control_evals.toLocaleString("en-US") + " candidates. So the result is about AI design instead of search at this budget; it does not show that AI agents cannot beat search. (Checked after the test; exploratory.)"));
    }
    $("found-summary").textContent = "In short: " + P.A + ", the AI agents' own pick, did worse than " + P.C + ", the automated search's pick. " +
      (Q.pick ? "But " + Q.pick.name + ", a cheat sheet " + (CLASS_PHRASE[Q.pick.strategy_class] || "") + ", has the best balance of surplus and safety among the plans a person can follow by hand (worked out after the test, exploratory)." : "");
    cards.forEach(function (c) {
      box.appendChild(el("div", { class: "card result-card", "data-finding": c.id }, [el("span", { class: "bubble-icon " + c.cls }, [icon(c.icon)]),
        el("h3", { text: c.title }), el("div", { class: "value", text: c.value }), el("p", { class: "muted", text: c.text })]));
    });
  }

  // =====================================================================
  // Plan
  // =====================================================================
  function initPlan(data) {
    var q = query(), sit = situation(q);
    if (!sit.ok) {
      var box = $("plan-error"); box.hidden = false;
      box.appendChild(el("h1", { class: "h3", text: "Let's set up your plan first" }));
      box.appendChild(el("p", { class: "muted", text: "We need your walk-away price and a likely price range (with the high end above the low end)." }));
      box.appendChild(el("p", {}, [el("a", { class: "btn", href: "./#tool" }, ["Go to the tool", icon("arrow")])]));
      return;
    }
    if ((sit.role === M.BUYER && sit.walk < sit.low) || (sit.role === M.SELLER && sit.walk > sit.high)) {
      var eb = $("plan-error"); eb.hidden = false;
      eb.appendChild(el("h1", { class: "h3", text: "Check your numbers" }));
      eb.appendChild(el("p", { class: "muted", text: "Your walk-away price is outside the likely range on the wrong side, so a deal in that range would leave you worse off than walking away. Check your numbers, or widen the range to include your walk-away price." }));
      eb.appendChild(el("p", {}, [el("a", { class: "btn", href: "./?" + qs({ role: q.role, walk: q.walk, low: q.low, high: q.high, cur: q.cur, opp: q.opp, prio: q.prio, pick: sit.pick }) + "#tool" }, ["Change my numbers", icon("arrow")])]));
      return;
    }
    var fmt = formatter(sit);
    var rec = R.recommend(data.strategies, { group: sit.opp, role: sit.role, w: 1 - sit.prio / 100, mode: sit.pick });
    var shown = rec && rec.pick.strategy, exec = rec && (rec.hand ? rec.hand.strategy : rec.pick.strategy), forced = false;
    if (q.s) {
      var f = find(data.strategies, function (x) { return x.id === q.s; });
      if (f) { shown = f; forced = true; if (f.coach !== false) exec = f; }
    }
    if (!shown || !exec) { $("plan-error").hidden = false; $("plan-error").textContent = "No strategy matches these settings."; return; }
    $("plan").hidden = false;
    $("change").href = "./?" + qs({ role: q.role, walk: q.walk, low: q.low, high: q.high, cur: q.cur, opp: q.opp, prio: q.prio, pick: sit.pick }) + "#tool";
    statusBanner($("plan-status"), data, "these recommendations");
    var group = find(data.groups, function (g) { return g.id === sit.opp; });
    var chips = [(sit.role === M.SELLER ? "Selling" : "Buying"), "Walk-away " + fmt.raw(sit.walk), "Range " + fmt.raw(sit.low) + " to " + fmt.raw(sit.high),
      "Other side: " + (group ? group.name.toLowerCase() : sit.opp), prioWords(sit.prio),
      { rule: "Best balance (10% rule)", simple: "Easiest to remember", max: "Maximum performance" }[sit.pick]];
    chips.forEach(function (c) { $("situation").appendChild(el("li", { text: c })); });
    if (sit.walk < sit.low || sit.walk > sit.high)      // only the side in the user's favour gets here (see above)
      $("situation").appendChild(el("li", { text: "Your walk-away price is outside the likely range, so any price in the range works for you. The plan treats it as the edge of the range." }));
    document.title = shown.name + " · Your haggling plan · HaggleLab";
    renderStrategy(data, sit, shown, rec, forced);
    renderGroups(data, sit, shown, rec);
    renderWeak(data, shown);
    renderHow(data, sit, fmt, shown, exec, rec);
    initPractice(data, sit, fmt, exec, q);
    if (location.hash === "#practice") setTimeout(function () { $("practice").scrollIntoView(); }, 0);
  }

  function rowOf(rec, s) { return rec && find(rec.ranked, function (r) { return r.strategy.id === s.id; }); }
  function playableTxt(s) { return s.coach === false ? (s.tier === 3 ? "needs a computer" : "is not in our simulator") : "is harder to follow"; }

  /** Why this strategy, in words, from the recommender's numbers. */
  function reasonText(data, sit, s, rec, forced) {
    var gp = GROUP_PHRASE[sit.opp] || "the held-out opponents", me = rowOf(rec, s), ti = tierInfo(data, s.tier);
    if (!rec || !me) return s.name + " has no score for these settings.";
    var mine = s.name + " kept " + pc(me.U) + " of the pie against " + gp + ", and " + pc(me.S_adv) + " against its toughest attacker.";
    var top = rec.ranked[0], topU = rec.ranked.reduce(function (m, r) { return r.U > m.U ? r : m; }, rec.ranked[0]);
    if (forced) return "You picked this strategy from the guide. " + mine + " For your settings we would recommend " + rec.pick.strategy.name +
      (rec.hand ? " as the yardstick, and " + rec.hand.strategy.name + " to follow by hand." : ".");
    if (rec.yardstick) return mine + " No strategy scores higher for your settings. But " + (HARD_PHRASE[s.strategy_class] || "it needs a computer") + " (" + ti.name.toLowerCase() +
      "), so you cannot follow it by hand in the middle of a haggle. Use it as the yardstick: the plan to follow by hand is " + rec.hand.strategy.name +
      ", which kept " + pc(rec.hand.U) + " and " + pc(rec.hand.S_adv) + " (the best earns " + f1(100 * (topU.U / rec.hand.U - 1)) + "% more surplus).";
    if (rec.mode === "max") return mine + " It has the top score for your settings. You asked for maximum performance, so we skipped the 10% rule.";
    if (rec.mode === "simple") return "You asked for the plan that is easiest to remember, so we looked only at pocket rules: a few numbers you can keep in your head. " + mine +
      (top.strategy.id !== s.id ? " For comparison, the strongest strategy overall, " + top.strategy.name + ", kept " + pc(top.U) + " and " + pc(top.S_adv) +
        "; it " + playableTxt(top.strategy) + "." : "");
    var rule = "Our rule: if a simpler plan comes within 10% of the best, both on surplus and on your mix of surplus and safety, use the simpler one.";
    if (rec.fallback) return "The strongest strategy on surplus here, " + rec.bestU.strategy.name + " (" + pc(rec.bestU.U) + "), " + playableTxt(rec.bestU.strategy) +
      ", and no plan you can follow by hand comes within 10% of its surplus against " + gp + ". So we applied the rule among the plans you can follow. " + mine;
    if (rec.best.strategy.id === s.id) return mine + " It is the strongest strategy for your settings, and nothing simpler comes within 10% of it.";
    var b = rec.bestU;
    return "The strongest strategy here is " + b.strategy.name + ": it kept " + pc(b.U) + " of the pie and " + pc(b.S_adv) + " against its toughest attacker, but it " +
      playableTxt(b.strategy) + ". " + rule + " " + mine + " " + b.strategy.name + " earns " + f1(100 * (b.U / me.U - 1)) + "% more surplus, which is within the 10%, and " +
      s.name + " is the simplest plan that qualifies: " + ti.name.toLowerCase() + " (" + ti.short.charAt(0).toLowerCase() + ti.short.slice(1) + ").";
  }

  function renderStrategy(data, sit, s, rec, forced) {
    $("s-name").textContent = s.name;
    $("s-desc").textContent = s.description;
    $("s-tier").appendChild(tierBadge(data, s.tier));
    $("s-code").textContent = "code name: " + s.code_name;
    $("s-why").textContent = s.why;
    if (s.after_test) $("s-why").parentNode.appendChild(el("p", { class: "muted", text: s.after_test }));
    $("s-eyebrow").textContent = forced ? "The strategy you picked from the guide" : rec.yardstick ? "Top performer for your settings: the yardstick"
      : rec.mode === "simple" ? "Your easiest-to-remember plan" : rec.mode === "max" ? "Top performer for your settings" : "Your recommended strategy";
    var pick = $("s-pick");
    pick.appendChild(el("b", { text: tierInfo(data, s.tier).name + ". " }));
    pick.appendChild(document.createTextNode(s.coach === false ? "Not in the practice simulator: " + (s.not_in_simulator || "") : tierInfo(data, s.tier).short + "."));
    $("s-reason").textContent = reasonText(data, sit, s, rec, forced) + (data.status !== "final" ? " (Placeholder scores for now.)" : "");
    if (!rec) return;
    var tb = el("table", { class: "alt-table" });
    tb.appendChild(el("thead", {}, [el("tr", {}, ["Strategy", "How hard", "Surplus", "Safety", "Score", ""].map(function (h, i) { return el("th", { text: h, class: i >= 2 && i <= 4 ? "num" : "" }); }))]));
    var body = el("tbody");
    rec.ranked.forEach(function (r) {
      var note = r.strategy.id === s.id ? "This plan" : r.strategy.coach === false ? "Not in the simulator" : (r.within ? "Within 10%" : (r.withinPlayable ? "Within 10% (playable)" : ""));
      body.appendChild(el("tr", { class: r.strategy.id === s.id ? "pick" : (r.within || r.withinPlayable ? "" : "out") }, [
        el("td", { text: r.strategy.name }), el("td", { text: tierInfo(data, r.strategy.tier).name }),
        el("td", { class: "num", text: f1(r.U) }), el("td", { class: "num", text: f1(r.S_adv) }), el("td", { class: "num", text: f1(r.score) }), el("td", { text: note })]));
    });
    tb.appendChild(body);
    $("alts").appendChild(tb);
    $("alts").appendChild(el("p", { class: "muted small", text: "Surplus: share of the pie kept against " + (GROUP_PHRASE[sit.opp] || "") +
      ". Safety: share kept against its toughest attacker. Score: your slider's mix of the two." }));
  }

  /** Per-group table: this strategy against the strongest strategy (by surplus) for the same opponents. */
  function renderGroups(data, sit, s, rec) {
    var b = rec && rec.bestU && rec.bestU.strategy.id !== s.id ? rec.bestU.strategy : null, mark = GROUP_STRATA[sit.opp] || [];
    var tb = el("table", { class: "alt-table groups" }), heads = ["Opponents", s.name].concat(b ? [b.name] : []);
    tb.appendChild(el("thead", {}, [el("tr", {}, heads.map(function (h, i) { return el("th", { text: h, class: i ? "num" : "" }); }))]));
    var body = el("tbody");
    STRATA.forEach(function (st) {
      if (!s.U_strata || s.U_strata[st[0]] == null) return;
      body.appendChild(el("tr", { class: mark.indexOf(st[0]) >= 0 && sit.opp !== "all" ? "pick" : "" }, [el("td", { text: st[1] }),
        el("td", { class: "num", text: pc(s.U_strata[st[0]]) })].concat(b ? [el("td", { class: "num", text: pc((b.U_strata || {})[st[0]]) })] : [])));
    });
    body.appendChild(el("tr", { class: sit.opp === "all" ? "pick" : "" }, [el("td", {}, [el("b", { text: "All four groups, weighted equally" })]),
      el("td", { class: "num", text: pc(s.U_R2) })].concat(b ? [el("td", { class: "num", text: pc(b.U_R2) })] : [])));
    tb.appendChild(body);
    $("s-groups").appendChild(tb);
    var vals = STRATA.filter(function (st) { return s.U_strata && s.U_strata[st[0]] != null; });
    var hi = vals.reduce(function (m, st) { return s.U_strata[st[0]] > s.U_strata[m[0]] ? st : m; }, vals[0]);
    var lo = vals.reduce(function (m, st) { return s.U_strata[st[0]] < s.U_strata[m[0]] ? st : m; }, vals[0]);
    var ar = ((s.scores || {}).all || {}).by_role || {}, txt = "";
    if (hi && lo) txt = "Strongest against " + hi[1].toLowerCase() + ", weakest against " + lo[1].toLowerCase() + ". ";
    if (ar.seller && ar.buyer) txt += "As a seller it kept " + pc(ar.seller.U) + " (deals in " + Math.round(100 * ar.seller.deal_rate) + "% of games); as a buyer " +
      pc(ar.buyer.U) + " (deals in " + Math.round(100 * ar.buyer.deal_rate) + "%).";
    $("s-roles").textContent = txt;
  }

  function renderWeak(data, s) {
    var ex = s.exploitability || {}, box = clear($("s-exploit"));
    box.appendChild(el("span", { class: "bubble-icon coral" }, [icon("shield")]));
    box.appendChild(el("h3", { text: "How easy is it to take advantage of?" }));
    if (ex.S_adv == null) box.appendChild(el("p", { class: "muted", text: "Not measured for this strategy." }));
    else {
      var rk = data.strategies.filter(function (x) { return (x.exploitability || {}).S_adv != null; }).sort(function (a, b) { return b.exploitability.S_adv - a.exploitability.S_adv; });
      var pos = rk.indexOf(s) + 1, txt = "An automated attacker searched for the opponent that takes the most from it. Even against that attacker it keeps " + pc(ex.S_adv) +
        " of the pie (an even split is 50%); that ranks it " + pos + " of " + rk.length + " strategies here.";
      var cs = (s.counters || []).map(function (c) { return "as a " + c.when_you_are + ", " + pc(c.your_share) + " against " + c.attacker_name; });
      if (cs.length) txt += " Its toughest attackers: " + cs.join("; ") + ".";
      box.appendChild(el("p", { text: txt }));
      if (ex.S_adv_whitebox != null) box.appendChild(el("p", { class: "wb", text: "An attacker that has read its code " + (ex.S_adv_whitebox < ex.S_adv - 0.05 ? "does better: it holds it to " : "holds it to ") +
        pc(ex.S_adv_whitebox) + (ex.S_adv_whitebox < ex.S_adv - 0.05 ? ". Knowing exactly how it plays is the way to beat it, so keep your plan to yourself." : ".") }));
    }
    var grid = clear($("weak"));
    (s.weaknesses || []).forEach(function (w) {
      grid.appendChild(el("div", { class: "card weak" }, [
        el("h3", {}, [icon("shield"), w.opponent_name]),
        el("div", { class: "share" }, [el("b", { text: pc(w.share) }), " of the pie"]),
        el("dl", {}, [el("dt", { text: "What it cost" }), el("dd", { text: w.why }), el("dt", { text: "Best plan against it" }), el("dd", { text: w.counter })])]));
    });
    if (!(s.weaknesses || []).length) grid.appendChild(el("p", { class: "muted", text: "No standout weakness found." }));
  }

  function roundText(sit, k, price, last, thr) {
    var take = thr == null ? "" : (sit.role === M.SELLER ? " Accept any offer of " + thr + " or more." : "");
    if (sit.role === M.SELLER) {
      if (k === 0) return "Open by asking " + price + ".";
      return (last ? "Your last ask: " + price + "." : "If no deal yet, ask " + price + ".") + take;
    }
    var acc = thr == null ? "" : "If they ask " + thr + " or less, accept. ";
    if (k === 0) return "They name a price first. " + acc + "Otherwise offer " + price + ".";
    return last ? acc + "Otherwise make your final offer: " + price + ". They can only accept it or walk away." : acc + "Otherwise offer " + price + ".";
  }

  function renderHow(data, sit, fmt, shown, s, rec) {
    if (s !== shown) {
      var r = rowOf(rec, s), note = $("exec-note"); note.hidden = false;
      note.appendChild(el("h3", {}, [icon("spark"), "Your plan to follow by hand: " + s.name]));
      note.appendChild(el("p", { text: shown.name + " " + (shown.tier === 3 ? "needs a computer" : "is not in our simulator") + (shown.not_in_simulator ? ": " + shown.not_in_simulator.replace(/\.$/, "") : "") +
        ". So the rounds, the cheat sheet and the practice games below use " + s.name + " (" + tierInfo(data, s.tier).name.toLowerCase() + ")" +
        (r ? ", which kept " + pc(r.U) + " of the pie and " + pc(r.S_adv) + " against its toughest attacker." : ".") }));
      note.appendChild(el("p", { class: "meta" }, [tierBadge(data, s.tier), el("span", { class: "code", text: "code name: " + s.code_name })]));
    }
    var cs = (s.cheat_sheet || {})[sit.role];
    if (cs && cs.length) {
      $("cheat").hidden = false;
      $("cheat-h").textContent = "Cheat sheet: " + s.name + (sit.role === M.SELLER ? ", selling" : ", buying");
      cs.forEach(function (line) { $("cheat-list").appendChild(el("li", { text: line })); });
      $("cheat").appendChild(el("p", { class: "muted small", text: "The cheat sheet works on a 0 to 100 scale: 0 is the low end of your range, 100 the high end. The five rounds below are the same plan in your own money." }));
    }
    var tpl = s.plan_template[sit.role], c = B.ctx(M.makeState(sit.role, sit.value, [])), ol = $("rounds");
    var pl = S.planOf(s, sit.role, sit.value), sched = pl.sched, acc = pl.acc;
    $("rounds-intro").textContent = (sit.role === M.SELLER ? "As the seller you name a price first in each round." : "As the buyer you answer the seller's price in each round, and you name the last price.") +
      " These are your prices if the other side doesn't budge; the coach in the practice games adjusts them live.";
    for (var k = 0; k < M.ROUNDS; k++) {
      var x = sched[k], last = k === M.ROUNDS - 1, thr = acc[k] == null ? null : fmt.price(acc[k]);
      var bar = el("div", { class: "bar", "aria-hidden": "true" }, [el("i")]);
      bar.firstChild.style.width = Math.round(x) + "%";
      ol.appendChild(el("li", { class: "round" + (last ? " last" : "") }, [
        el("div", { class: "rn", text: "Round " + (k + 1) + (last ? " · last" : "") }),
        el("div", { class: "px", text: fmt.price(x) }),
        el("p", { class: "do", text: roundText(sit, k, fmt.price(x), last, thr) }), bar]));
    }
    // the walk-away price: the worst price the plan above names or accepts (the coach's own code), never past the limit
    var floor = M.betterOf(sit.role, pl.walkAway, c.res), rules = $("rules");
    function rule(ic, cls, title, text, list) {
      var body = [el("h3", { text: title }), el("p", { class: "muted", text: text })];
      if (list && list.length) body.push(el("ul", { class: "reactions" }, list.map(function (r) { return el("li", { text: "If " + r["if"] + ": " + r.then + "." }); })));
      rules.appendChild(el("div", { class: "card rule" }, [el("span", { class: "bubble-icon " + cls }, [icon(ic)]), el("div", {}, body)]));
    }
    if (sit.role === M.SELLER) {
      var fin = acc[M.ROUNDS];
      rule("check", "", "Your final answer", "After their last offer you can only say yes or no. " + (fin == null ? "Say no to anything." :
        "Say yes to " + fmt.price(fin) + " or more, otherwise no."));
    } else rule("check", "", "Your last word", "Your fifth price is final: the seller can only accept it or walk away.");
    rule("walk", "coral", "Walk-away rule", "Never agree to " + (sit.role === M.SELLER ? "less than " : "more than ") + fmt.price(floor) +
      ". If that's the best on offer at the end, walk away: no deal beats a bad deal.");
    if ((tpl.reactions || []).length) rule("chat", "sun", "If-then reactions", "Things to watch for:", tpl.reactions);
    else rule("clock", "sun", "Pace yourself", "Waiting costs nothing in this game, so don't rush. Most deals close in the last round.");
    $("prac-intro").textContent = "Pick an opponent. Its walk-away price is hidden and drawn at random, as in the research game. The coach plays " + s.name + " and shows its move on each turn." +
      " Prices move in steps of 1% of your range, so a typed price may be rounded slightly.";
  }

  // ---------- practice simulator ----------
  function initPractice(data, sit, fmt, strategy, q) {
    var coachFn = S.strategyFn(strategy.js_impl, strategy.plan_template);
    var seed = isFinite(num(q.seed)) ? num(q.seed) : Math.floor(Math.random() * 1e9), rand = M.rng(seed);
    var grid = $("bots"), cards = {}, sess = null, bot = null;
    $("offer-cur").textContent = sit.cur;
    var inp = $("offer");
    inp.step = String(sit.scale.inc);
    data.bots.forEach(function (b) {
      var card = el("button", { class: "bot-card", type: "button", "aria-pressed": "false", "data-bot": b.id }, [
        el("span", { class: "diff diff-" + b.difficulty, text: b.difficulty + (b.kind === "advanced" ? " · advanced" : "") }),
        el("span", { class: "nm", text: b.name }), el("span", { class: "ds", text: b.description })]);
      card.addEventListener("click", function () { start(b); });
      cards[b.id] = card; grid.appendChild(card);
    });
    function start(b) {
      bot = b;
      Object.keys(cards).forEach(function (id) { cards[id].setAttribute("aria-pressed", id === b.id ? "true" : "false"); });
      sess = new S.Session({ userRole: sit.role, userValue: sit.value, bot: S.strategyFn(b.js_impl), coach: coachFn, rand: rand });
      $("arena").hidden = false; $("debrief").hidden = true; $("offer-err").hidden = true;
      $("vs").textContent = "You (" + (sit.role === M.SELLER ? "seller" : "buyer") + ") vs " + b.name;
      render();
      if (sess.userTurn()) inp.focus({ preventScroll: true });
    }
    function say(m, kind) { return el("div", { class: "msg " + kind }, m); }
    function render() {
      var g = sess.game, log = clear($("log")), you = sit.role;
      log.appendChild(say([bot.tip], "sys"));
      g.moves.forEach(function (mv) {
        if (mv.t % 2 === 0 && mv.t < M.T) log.appendChild(say(["Round " + (mv.t / 2 + 1)], "sys"));
        var mine = mv.role === you, who = mine ? "You" : bot.name, kind = mine ? "you" : "them", body;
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
      move({ kind: "offer", price: Math.round(M.clip(sit.scale.toScale(p), 0, 100)) });
    });
    $("btn-accept").addEventListener("click", function () { move({ kind: "accept" }); });
    $("btn-walk").addEventListener("click", function () { move({ kind: "walk" }); });
    $("coach-on").addEventListener("change", renderCoach);
    function pct(x) { return Math.round(x) + "%"; }
    function showDebrief() {
      var d = sess.debrief(), g = d.game, box = clear($("debrief")), you = sit.role;
      box.hidden = false;
      var round = Math.min(M.ROUNDS, Math.floor(g.endTurn / 2) + 1);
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
      else if (rp) note = "Same bot, same hidden prices, with " + strategy.name + " in your seat: " + (rp.deal ? "deal at " + fmt.price(rp.price) + " in round " + Math.min(5, Math.floor(rp.endTurn / 2) + 1) + "." : "no deal.");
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
  // Guide
  // =====================================================================
  function initGuide(data) {
    statusBanner($("guide-status"), data, "the scores");
    var last = recall() || EXAMPLE, box = $("guide"), items = [];
    var botByCode = {};
    data.bots.forEach(function (b) { botByCode[b.code_name] = b; });
    function practiceHref(b) { return "plan.html?" + qs(Object.assign({}, last, { bot: b.id })) + "#practice"; }
    data.strategies.forEach(function (s) {
      var b = botByCode[s.code_name];
      if (b) b._merged = true;
      var kids = [el("div", { class: "kind-tag", text: "Strategy" }), el("h3", { text: s.name }),
        el("div", { class: "meta" }, [tierBadge(data, s.tier), el("span", { class: "code", text: s.code_name })]),
        el("p", { text: s.description }), el("div", { class: "sub", text: "Strengths" }), el("p", { class: "muted", text: s.why })];
      var cs = s.cheat_sheet;
      if (cs && cs.seller && cs.buyer) {
        kids.push(el("div", { class: "sub", text: "Cheat sheet" }));
        kids.push(el("p", { class: "muted small", text: "Selling: " + cs.seller.join(" ") }));
        kids.push(el("p", { class: "muted small", text: "Buying: " + cs.buyer.join(" ") }));
      }
      if (s.after_test) kids.push(el("p", { class: "muted small", text: s.after_test }));
      if (s.coach === false) kids.push(el("p", { class: "muted small", text: "Not in the practice simulator: " + (s.not_in_simulator || "not ported.") }));
      if ((s.weaknesses || []).length) {
        kids.push(el("div", { class: "sub", text: "Weak against" }));
        kids.push(el("ul", {}, s.weaknesses.map(function (w) { return el("li", {}, [el("b", { text: w.opponent_name + ": " }), w.counter]); })));
      }
      var acts = s.coach === false ? [] : [el("a", { class: "btn", href: "./?" + qs({ s: s.id }) + "#tool" }, ["Use this strategy", icon("arrow")])];
      if (b) acts.push(el("a", { class: "btn ghost", href: practiceHref(b) }, ["Practise against it"]));
      kids.push(el("div", { class: "actions" }, acts));
      var card = el("article", { class: "card guide-card", id: "s-" + s.id }, kids);
      items.push({ el: card, tier: s.tier, bot: !!b }); box.appendChild(card);
    });
    data.bots.filter(function (b) { return !b._merged; }).forEach(function (b) {
      var card = el("article", { class: "card guide-card", id: "s-" + b.id }, [el("div", { class: "kind-tag", text: "Practice bot" }), el("h3", { text: b.name }),
        el("div", { class: "meta" }, [el("span", { class: "diff diff-" + b.difficulty, text: b.difficulty }), el("span", { class: "code", text: b.code_name })]),
        el("p", { text: b.description }), el("div", { class: "sub", text: "How to handle it" }), el("p", { class: "muted", text: b.tip }),
        el("div", { class: "actions" }, [el("a", { class: "btn ghost", href: practiceHref(b) }, ["Practise against it"])])]);
      items.push({ el: card, tier: 0, bot: true }); box.appendChild(card);
    });
    Array.prototype.forEach.call(document.querySelectorAll(".filter"), function (btn) {
      btn.addEventListener("click", function () {
        var f = btn.getAttribute("data-f");
        Array.prototype.forEach.call(document.querySelectorAll(".filter"), function (x) { x.setAttribute("aria-pressed", x === btn ? "true" : "false"); });
        items.forEach(function (it) { it.el.hidden = !(f === "all" || (f === "bots" ? it.bot : it.tier === +f.slice(1))); });
      });
    });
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
      ["AI agents invent", D.agents + " AI agents on " + D.islands + " islands wrote strategies as code over " + D.generations +
        " rounds of discovery, learning from each other's results and attacking each other's strategies."],
      ["Automated search", "In parallel, a plain automated search tuned a flexible rule with many numbers, from " + D.control_seeds + " different starting points."],
      ["One final test, the same for both", D.ranking_set + " strategies, including each side's pick, played once against " + D.opponents +
        " opponents no strategy had met: common tactics, published agents, AI-written strategies and synthetic models of human hagglers."],
      ["A stress test", "For every strategy, an automated attacker searched for the opponent that takes the most from it."]];
    steps.forEach(function (x, i) { $("r-steps").appendChild(el("div", { class: "card" }, [el("span", { class: "num", text: String(i + 1) }), el("h3", { text: x[0] }), el("p", { class: "muted", text: x[1] })])); });
    var P = F.primary, W = F.without_H, box = $("r-main");
    box.appendChild(el("div", { class: "duel" }, [
      el("div", {}, [el("span", { class: "muted small", text: "AI league's pick" }), el("b", { text: P.A }), el("span", { class: "big", text: pc(P.U_A) })]),
      el("div", {}, [el("span", { class: "muted small", text: "Automated search's pick" }), el("b", { text: P.C }), el("span", { class: "big", text: pc(P.U_C) })])]));
    box.appendChild(el("p", { text: "Share of the pie kept against the " + P.opponents + " held-out opponents. The pre-specified test compared the two picks: difference " +
      f1(P.delta) + " points (95% CI " + f1(P.ci[0]) + " to " + f1(P.ci[1]) + "), labelled “" + P.label + "”. The search pick was also harder to take advantage of (" +
      pc(P.S_adv_C) + " against its toughest attacker, against " + pc(P.S_adv_A) + ")." +
      (F.whitebox ? " Against an attacker that has read its code the order reverses: " + P.C + " keeps " + pc(F.whitebox.C) + " and " + P.A + " " + pc(F.whitebox.A) +
        "; every AI-written strategy (" + pc(F.whitebox.ai_min) + " to " + pc(F.whitebox.ai_max) + ") keeps more than every search winner (" +
        pc(F.whitebox.control_min) + " to " + pc(F.whitebox.control_max) + ")." : "") }));
    if (W) box.appendChild(el("p", { class: "muted", text: "Leaving out the synthetic models of human hagglers, the gap is smaller but still there: " + f1(W.delta) +
      " points (95% CI " + f1(W.ci[0]) + " to " + f1(W.ci[1]) + ")." }));
    if ((F.family1 || []).length) {
      var sg = function (x) { return (x > 0 ? "+" : "") + f1(x); };
      box.appendChild(el("p", { class: "muted", text: "The AI pick against simpler yardsticks (pre-specified, corrected for " + F.family1.length + " comparisons): " +
        F.family1.map(function (x) {
          return (x.label === "no clear difference" ? "no clear difference from " : x.label === "AI pick lower" ? "below " : "above ") + x.name + " (" +
            (x.name.indexOf("(") < 0 && CLASS_PHRASE[x.strategy_class] ? CLASS_PHRASE[x.strategy_class] + "; " : "") + sg(x.delta) + " points, 95% CI " + f1(x.ci[0]) + " to " + f1(x.ci[1]) + ")";
        }).join("; ") + "." }));
    }
    var Q = F.rule10, rb = $("r-rule"), T = F.prespec_rule10;
    if (T) rb.appendChild(el("p", { text: "Pre-specified: the AI pick, " + T.A + ", is itself a cheat sheet, so the rule was not needed for it; it earns " +
      pc(T.ratio) + " more than its own simplified version, " + T.T + (T.ci ? " (95% CI " + pc(T.ci[0]) + " to " + pc(T.ci[1]) + ")" : "") + "." }));
    if (Q && Q.best && Q.pick) {
      rb.appendChild(el("p", { class: "sub", text: "Across all strategies (exploratory):" }));
      rb.appendChild(el("p", { text: "The owner's rule: if a simpler strategy comes within 10% of the best, use the simpler one. The best on held-out surplus is " + Q.best.name +
        " (" + pc(Q.best.U) + "; " + pc(Q.best.S_adv) + " against its toughest attacker), a rule found by automated search that needs a computer." }));
      rb.appendChild(el("p", { text: Q.pick.name + ", a cheat sheet " + (CLASS_PHRASE[Q.pick.strategy_class] || "") + ", kept " + pc(Q.pick.U) + " and " + pc(Q.pick.S_adv) +
        ". " + Q.best.name + " earns " + pc(Q.ratio) + " more surplus (95% CI " + pc(Q.ci[0]) + " to " + pc(Q.ci[1]) + "), under 10% on the estimate, so a person following the rule uses " +
        Q.pick.name + ". That is HaggleLab's default recommendation." }));
      if (Q.pocket) rb.appendChild(el("p", { text: "Against the best pocket rule, " + Q.pocket.name + " (" + pc(Q.pocket.U) + "), the gap is " + pc(Q.pocket_ratio) + " (95% CI " +
        pc(Q.pocket_ci[0]) + " to " + pc(Q.pocket_ci[1]) + "): above 10% on the estimate, although the interval includes 10%." }));
      rb.appendChild(el("p", { class: "muted small", text: "Exploratory: " + Q.label.replace(/^EXPLORATORY\s*\(?/, "").replace(/\)$/, "") + "." }));
    }
    var L = F.league, lb = $("r-learn");
    if (L) {
      lb.appendChild(el("p", { text: "On the measure that does not reward gaming the attackers the agents could see (the robust score: half surplus, half the share kept against the toughest attacker, freshly searched ones included), the league barely moved over " +
        L.generations + " rounds: median " + L.robust_median.map(f1).join(" → ") + ", best " + L.robust_best.map(f1).join(" → ") + "." }));
      var HL2 = L.heldout_leaders;
      if (HL2 && HL2.I && HL2.II) lb.appendChild(el("p", { text: "On the held-out opponents, each island's leader improved from the first round to the second (island I " +
        pc(HL2.I[0]) + " to " + pc(HL2.I[1]) + ", island II " + pc(HL2.II[0]) + " to " + pc(HL2.II[1]) + ") and then fell back (" + pc(HL2.I[2]) + ", " + pc(HL2.II[2]) +
        "), mostly against AI-written opponents. After the second round the agents switched to firm, readable floors that resist attackers but close fewer deals with unseen opponents (checked after the test; exploratory)." }));
      lb.appendChild(el("p", { class: "muted", text: "So more rounds of AI discovery did not make the strategies more robust, at least over this short run." }));
    }
    var FS = F.fair_shot, fb = $("r-fair");
    if (FS && fb) {
      var mins = FS.gen_minutes.slice(0, -1).join(", ") + " and " + FS.gen_minutes[FS.gen_minutes.length - 1];
      var bs = FS.ai_beat_all_but_one_S2 || [];
      [["Fair in the protocol's sense.", " Same game, same development opponents, same scoring and selection rule, and the search's budget was matched to the league's games, per search."],
       ["But the AI agents were handicapped.", " They never saw the search's strategies or scores, did not know a search was the comparator, and never ran the search tool that was in their workspace. They tried " +
         FS.agent_candidates.toLocaleString("en-US") + " candidates in rounds lasting about " + mins + " minutes; the " + FS.control_seeds + " searches together evaluated " +
         FS.control_evals.toLocaleString("en-US") + " and played " + f1(FS.games_ratio) + " times as many games. The short rounds were a departure from the plan (Deviation 8)."],
       ["The search's lead comes from one of its " + FS.control_seeds + " starting points.", bs.length ? " " + bs.length + " of the " + FS.ai_entries + " AI-written entries, " + bs.slice(0, 2).join(" and ") +
         " among them, beat " + (FS.control_seeds - 1) + " of the " + FS.control_seeds + " search winners on the balanced held-out score (half surplus, half safety)." : ""],
       ["The AI pick was overrated when it was chosen.", " A small attacker search at selection time overstated how hard " + P.A + " is to take advantage of (" + pc(FS.A_sadv_selection) +
         ", against " + pc(FS.A_sadv_final) + " in the final test)."],
       ["What it means.", " This is a result about AI design instead of search, at this budget, in one short run. It does not show that AI agents cannot beat search."]
      ].forEach(function (x) { fb.appendChild(el("p", {}, [el("b", { text: x[0] }), x[1]])); });
      fb.appendChild(el("p", { class: "muted small", text: "Checked after the test (exploratory)." }));
    }
    var PO = F.population, pb = $("r-pop");
    if (PO && pb) {
      pb.appendChild(el("p", { text: "The search ran from " + PO.n_controls + " starting points; its pick is the best of the " + PO.n_controls + " winners. Against the other " + (PO.n_controls - 1) +
        " (" + pc(PO.ctrl_U[0]) + " to " + pc(PO.ctrl_U[1]) + " of the pie; " + pc(PO.ctrl_Sadv[0]) + " to " + pc(PO.ctrl_Sadv[1]) + " against the toughest attacker), the best entries of the " +
        PO.n_agents + " AI agents (" + pc(PO.ai_U[0]) + " to " + pc(PO.ai_U[1]) + "; " + pc(PO.ai_Sadv[0]) + " to " + pc(PO.ai_Sadv[1]) + ") gave up about " +
        f1(PO.med_U[1] - PO.med_U[0]) + " points of surplus (medians " + pc(PO.med_U[0]) + " against " + pc(PO.med_U[1]) + " for all " + PO.n_controls +
        " search winners) and were harder to take advantage of (" + pc(PO.med_Sadv[0]) + " against " + pc(PO.med_Sadv[1]) + "). Only the search's pick beat them on both." }));
      if (PO.method_mean != null) pb.appendChild(el("p", { text: P.A + " was below " + (PO.A_below_all ? "every" : "the average") + " search winner (average gap " + f1(PO.method_mean) +
        " points, 95% CI " + f1(PO.method_ci[0]) + " to " + f1(PO.method_ci[1]) + "; pre-specified). The ranges and medians are descriptive." }));
    }
    var tb = $("r-table"), hd = ["Strategy", "Made by", "How hard", "Common tactics", "Published agents", "AI-written", "Human models (synthetic)", "All", "Toughest attacker", "Code-reading attacker"];
    tb.appendChild(el("thead", {}, [el("tr", {}, hd.map(function (h, i) { return el("th", { text: h, class: i >= 3 ? "num" : "" }); }))]));
    var body = el("tbody");
    data.strategies.slice().sort(function (a, b) { return b.U_R2 - a.U_R2; }).forEach(function (s) {
      var ex = s.exploitability || {};
      body.appendChild(el("tr", {}, [el("td", {}, [el("b", { text: s.name }), el("br"), el("span", { class: "code", text: s.code_name })]),
        el("td", { text: CLASS_PHRASE[s.strategy_class] || s.strategy_class || "" }), el("td", { text: tierInfo(data, s.tier).name })].concat(
        STRATA.map(function (st) { return el("td", { class: "num", text: f1((s.U_strata || {})[st[0]]) }); }),
        [el("td", { class: "num", text: f1(s.U_R2) }), el("td", { class: "num", text: f1(ex.S_adv) }), el("td", { class: "num", text: f1(ex.S_adv_whitebox) })])));
    });
    tb.appendChild(body);
    var H = F.hardest || [];
    if (H.length) $("r-hard").textContent = "Hardest opponents (lowest median share across the ranked strategies): " +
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
