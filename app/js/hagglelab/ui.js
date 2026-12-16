/* HaggleLab pages: home (the tool), plan (recommendation, five-round plan, practice simulator) and guide.
   Data: data/hagglelab.json (docs/hagglelab_data.md). Everything runs in the browser; nothing is sent anywhere. */
(function () {
  "use strict";
  var HL = window.HL, M = HL.model, B = HL.bots, R = HL.recommend, S = HL.simulate;
  var ICONS = "img/icons.svg#i-";
  var EXAMPLE = { role: "buy", walk: "9500", low: "8000", high: "11000", cur: "$", opp: "all", prio: "50", simple: "0" };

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
    return fetch("data/hagglelab.json").then(function (r) { if (!r.ok) throw new Error("data/hagglelab.json: " + r.status); return r.json(); });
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
      prio: isFinite(num(q.prio)) ? M.clip(num(q.prio), 0, 100) : 50, simple: q.simple === "1", max: q.max === "1" };
    s.ok = isFinite(s.walk) && isFinite(s.low) && isFinite(s.high) && s.high > s.low;
    if (s.ok) { s.scale = M.makeScale(s.low, s.high); s.value = s.scale.valueOf(s.walk); }
    return s;
  }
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
      if (o.simple != null) form.elements.simple.checked = String(o.simple) === "1" || o.simple === true;
      if (o.max != null && form.elements.max) form.elements.max.checked = String(o.max) === "1" || o.max === true;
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
      if (!isFinite(walk) || walk < 0) { showErr("walk-err", [f.walk], "Enter your walk-away price as a number."); bad = true; } else showErr("walk-err", [f.walk], "");
      if (!isFinite(low) || !isFinite(high) || low < 0) { showErr("range-err", [f.low, f.high], "Enter the low and the high end of the likely range."); bad = true; }
      else if (high <= low) { showErr("range-err", [f.low, f.high], "The high end must be above the low end."); bad = true; }
      else showErr("range-err", [f.low, f.high], "");
      if (bad) { (form.querySelector('[aria-invalid="true"]') || f.walk).focus(); return; }
      var o = { role: f.role.value, walk: walk, low: low, high: high, cur: f.cur.value, opp: f.opp.value, prio: f.prio.value, simple: f.simple.checked ? "1" : "0", max: f.max && f.max.checked ? "1" : "0", s: q.s };
      remember(o);
      location.href = "plan.html?" + qs(o);
    });
    renderFound(data);
  }
  function renderFound(data) {
    var h = data.headline || {}, box = clear($("found-cards")), final = data.status === "final";
    $("found-summary").textContent = final ? (h.summary || "") : "The final tournament is still to come. These are the questions it will answer; the answers appear here once the results are in.";
    (h.items || []).forEach(function (it, i) {
      var kids = [el("span", { class: "bubble-icon " + ["", "sun", "coral", "plum"][i % 4] }, [icon(["target", "trophy", "shield", "flag"][i % 4])]), el("h3", { text: it.title })];
      if (final && it.value != null) {
        kids.push(el("div", { class: "value", text: String(it.value) + (it.unit || "") }));
        if (it.detail) kids.push(el("p", { class: "muted", text: it.detail }));
      } else kids.push(el("span", { class: "pending" }, [icon("clock"), "Result pending"]));
      box.appendChild(el("div", { class: "card result-card" }, kids));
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
    var fmt = formatter(sit);
    var rec = R.recommend(data.strategies, { group: sit.opp, role: sit.role, w: 1 - sit.prio / 100, keepSimple: sit.simple, maxPerformance: sit.max });
    var chosen = rec && rec.pick.strategy, forced = false;
    if (q.s) {
      var f = data.strategies.filter(function (x) { return x.id === q.s && x.coach !== false; })[0];
      if (f) { chosen = f; forced = true; }
    }
    if (!chosen) { $("plan-error").hidden = false; $("plan-error").textContent = "No strategy matches these settings."; return; }
    $("plan").hidden = false;
    $("change").href = "./?" + qs({ role: q.role, walk: q.walk, low: q.low, high: q.high, cur: q.cur, opp: q.opp, prio: q.prio, simple: q.simple, max: q.max }) + "#tool";
    statusBanner($("plan-status"), data, "these recommendations");
    var group = (data.groups || []).filter(function (g) { return g.id === sit.opp; })[0];
    var chips = [(sit.role === M.SELLER ? "Selling" : "Buying"), "Walk-away " + fmt.raw(sit.walk), "Range " + fmt.raw(sit.low) + " to " + fmt.raw(sit.high),
      "Other side: " + (group ? group.name.toLowerCase() : sit.opp), prioWords(sit.prio)];
    if (sit.simple) chips.push("Keep it simple");
    if (sit.max) chips.push("Maximum performance");
    chips.forEach(function (c) { $("situation").appendChild(el("li", { text: c })); });
    if (sit.walk < sit.low || sit.walk > sit.high) {
      var warn = (sit.role === M.SELLER) === (sit.walk > sit.high)
        ? "Your walk-away price is outside the likely range on the wrong side: a deal may not be possible. The plan treats it as the edge of the range."
        : "Your walk-away price is outside the likely range, so any price in the range works for you. The plan treats it as the edge of the range.";
      $("situation").appendChild(el("li", { text: warn }));
    }
    document.title = chosen.name + " · Your haggling plan · HaggleLab";
    renderStrategy(data, sit, fmt, chosen, rec, forced);
    renderRounds(sit, fmt, chosen);
    renderWeak(chosen);
    initPractice(data, sit, fmt, chosen, q);
    if (location.hash === "#practice") setTimeout(function () { $("practice").scrollIntoView(); }, 0);
  }

  function renderStrategy(data, sit, fmt, s, rec, forced) {
    $("s-name").textContent = s.name;
    $("s-desc").textContent = s.description;
    $("s-tier").appendChild(tierBadge(data, s.tier));
    $("s-code").textContent = "code name: " + s.code_name;
    $("s-why").textContent = s.why;
    if (forced) $("s-eyebrow").textContent = "The strategy you picked from the guide";
    var mine = rec && rec.ranked.filter(function (r) { return r.strategy.id === s.id; })[0];
    var pick = $("s-pick");
    pick.appendChild(el("b", { text: tierInfo(data, s.tier).name + ". " }));
    pick.appendChild(document.createTextNode(tierInfo(data, s.tier).short + "."));
    var reason = $("s-reason");
    if (rec) {
      var bestTxt = rec.best.strategy.name + " (" + rec.best.score.toFixed(1) + ")";
      var bestNote = rec.best.strategy.coach === false ? " (not in the simulator, so we use it only as the yardstick)" : "";
      reason.textContent = forced
        ? "You chose this strategy from the guide. For your settings we would recommend " + rec.pick.strategy.name + "."
        : "We score every strategy by how much of the pie it keeps and how hard it is to take advantage of, weighted by your slider, against " +
          "the opponents you picked. The top score is " + bestTxt + bestNote + ". " +
          (rec.maxPerformance ? "You asked for maximum performance, so we pick the top-scoring plan you can practise here"
            : rec.fallback ? "No plan you can practise here is within 10% of the top, so we pick the best one that is"
            : "We then pick the simplest strategy within 10% of the top") +
          (sit.simple ? ", among the simple and moderate ones" : "") + (mine ? ": this one scores " + mine.score.toFixed(1) + "." : ".");
      if (data.status !== "final") reason.textContent += " (Placeholder scores for now.)";
      var tb = el("table", { class: "alt-table" }), head = el("tr", {}, ["Strategy", "How hard", "Score", ""].map(function (h, i) { return el("th", { text: h, class: i === 2 ? "num" : "" }); }));
      tb.appendChild(el("thead", {}, [head]));
      var body = el("tbody");
      rec.ranked.forEach(function (r) {
        body.appendChild(el("tr", { class: r.strategy.id === s.id ? "pick" : (r.within ? "" : "out") }, [
          el("td", { text: r.strategy.name }), el("td", { text: tierInfo(data, r.strategy.tier).name }),
          el("td", { class: "num", text: r.score.toFixed(1) }), el("td", { text: r.strategy.id === s.id ? "Your plan" :
            (r.strategy.coach === false ? "Not in the simulator" : (r.within ? "Within 10%" : "")) })]));
      });
      tb.appendChild(body);
      $("alts").appendChild(tb);
    }
  }

  function roundText(sit, k, price, last) {
    if (sit.role === M.SELLER) {
      if (k === 0) return "Open by asking " + price + ".";
      return last ? "Your last ask: " + price + ". Then they make a final offer, and you say yes or no." : "If no deal yet, ask " + price + ".";
    }
    if (k === 0) return "They name a price first. Answer with " + price + ".";
    return last ? "Your final offer: " + price + ". They can only accept it or walk away." : "If no deal yet, offer " + price + ".";
  }
  /** The strategy's own prices in rounds 1-5 if the other side never moves from its end of the range: the coach
      (js_impl) itself where there is one, so the table and the coach agree; the template otherwise. */
  function scheduleOf(s, sit, tpl, c) {
    var out = [0, 1, 2, 3, 4].map(function (k) { return B.planOffer(tpl, c, k); });
    if (!s.js_impl) return out;
    var fn = B.make(s.js_impl.family, s.js_impl.params || {}), stub = sit.role === M.SELLER ? M.PRICE_MIN : M.PRICE_MAX, hist = [];
    if (sit.role === M.BUYER) hist.push(stub);
    for (var k = 0; k < M.ROUNDS; k++) {
      var a = fn(M.makeState(sit.role, sit.value, hist), hist.slice());
      if (!a || a.kind !== "offer") break;
      out[k] = a.price; hist.push(a.price);
      if (hist.length >= M.T) break;
      hist.push(stub);
    }
    return out;
  }
  function renderRounds(sit, fmt, s) {
    var tpl = s.plan_template[sit.role], c = B.ctx(M.makeState(sit.role, sit.value, [])), ol = $("rounds");
    var sched = scheduleOf(s, sit, tpl, c);
    $("rounds-intro").textContent = (sit.role === M.SELLER ? "As the seller you name a price first in each round." : "As the buyer you answer the seller's price in each round, and you name the last price.") +
      (s.js_impl || (tpl.reactions || []).length ? " These are your prices if the other side doesn't budge; the coach below adjusts them live." : " Stick to the table: it does not depend on what they do.");
    for (var k = 0; k < M.ROUNDS; k++) {
      var x = sched[k], last = k === M.ROUNDS - 1;
      var bar = el("div", { class: "bar", "aria-hidden": "true" }, [el("i")]);
      bar.firstChild.style.width = Math.round(x) + "%";
      ol.appendChild(el("li", { class: "round" + (last ? " last" : "") }, [
        el("div", { class: "rn", text: "Round " + (k + 1) + (last ? " · last" : "") }),
        el("div", { class: "px", text: fmt.price(x) }),
        el("p", { class: "do", text: roundText(sit, k, fmt.price(x), last) }), bar]));
    }
    var floor = M.betterOf(sit.role, B.planFloor(tpl, c), c.res), acc = tpl.accept || {}, accTxt = [];
    if (acc.next !== false) accTxt.push("as soon as their price is at least as good as the price you were about to name");
    if (acc.at_least != null) accTxt.push("whenever they offer " + fmt.price(M.roundSelf(sit.role, B.planPrice(tpl, c, acc.at_least))) + " or better");
    var accept = accTxt.length ? "Accept " + accTxt.join(", or ") + "." : "Don't accept early: let them come to your price.";
    if (sit.role === M.SELLER) {
      var fin = tpl.final && tpl.final.plus != null ? M.roundSelf(sit.role, sit.value + c.s * tpl.final.plus)
        : tpl.final && tpl.final.at_least != null ? M.roundSelf(sit.role, B.planPrice(tpl, c, tpl.final.at_least)) : floor;
      accept += " Final answer after their last offer: yes to " + fmt.price(fin) + " or more, otherwise no.";
    }
    var rules = $("rules");
    function rule(ic, cls, title, text, list) {
      var body = [el("h3", { text: title }), el("p", { class: "muted", text: text })];
      if (list && list.length) body.push(el("ul", { class: "reactions" }, list.map(function (r) { return el("li", { text: "If " + r["if"] + ": " + r.then + "." }); })));
      rules.appendChild(el("div", { class: "card rule" }, [el("span", { class: "bubble-icon " + cls }, [icon(ic)]), el("div", {}, body)]));
    }
    rule("check", "", "When to accept", accept);
    rule("walk", "coral", "Walk-away rule", "Never agree to " + (sit.role === M.SELLER ? "less than " : "more than ") + fmt.price(floor) +
      ". If that's the best on offer after round 5, walk away: no deal beats a bad deal.");
    if ((tpl.reactions || []).length) rule("chat", "sun", "If-then reactions", "Two things to watch for:", tpl.reactions);
    else rule("clock", "sun", "Pace yourself", "Waiting costs nothing in this game, so don't rush. Most deals close in the last round.");
  }

  function renderWeak(s) {
    var box = $("weak");
    (s.weaknesses || []).forEach(function (w) {
      box.appendChild(el("div", { class: "card weak" }, [
        el("h3", {}, [icon("shield"), w.opponent_name]),
        el("dl", {}, [el("dt", { text: "Why it hurts" }), el("dd", { text: w.why }), el("dt", { text: "How to handle it" }), el("dd", { text: w.counter })])]));
    });
    if (!(s.weaknesses || []).length) box.appendChild(el("p", { class: "muted", text: "No standout weakness found yet." }));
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

  // ---------- boot ----------
  var page = document.body.getAttribute("data-page");
  getData().then(function (data) {
    if (page === "home") initHome(data);
    else if (page === "plan") initPlan(data);
    else if (page === "guide") initGuide(data);
    document.body.setAttribute("data-ready", "1");
  }).catch(function (e) {
    var m = el("div", { class: "banner", role: "alert", text: "Sorry, something went wrong loading HaggleLab's data (" + e.message + ")." });
    var main = $("main"); main.insertBefore(m, main.firstChild);
  });
})();
