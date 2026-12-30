// Shows saved forecasts from docs/saved. It never runs a model and sends nothing anywhere.
{
  const $ = (id) => document.getElementById(id);
  const DAY = 864e5, BEFORE = 56, AFTER = 28, HORIZONS = [7, 14, 28], ALARM = 1 / 3, JUMP = 1.3;
  const FOODS = ["tomato", "onion", "potato"];
  const METHODS = {
    lightgbm: "LightGBM, our model", combined: "LightGBM + Chronos-3", ready_made: "Chronos-3, ready-made",
    logistic: "Logistic regression", sarimax: "SARIMAX", averages: "Month and mandi averages",
  };
  const RULES = {
    always: "Always buy early", averages: "Month and mandi averages", logistic: "Logistic regression",
    ready_made: "Chronos-3, ready-made", lightgbm: "LightGBM, our model", perfect: "Knowing the future",
  };
  const files = {}, state = { food: "tomato", mandi: null, week: 0, open: false, days: "all" };
  let calls = {}, summary = null;
  try { calls = JSON.parse(localStorage.getItem("mandiwatch-calls")) || {}; } catch { /* private mode */ }

  // --- Small helpers ---------------------------------------------------------------------------
  const esc = (x) => String(x).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const time = (iso) => Date.parse(`${iso}T00:00:00Z`);
  const say = (ms, how) => new Date(ms).toLocaleDateString("en-IN", { timeZone: "UTC", ...how });
  const short = (ms) => say(ms, { day: "numeric", month: "short" });
  const long = (ms) => say(ms, { day: "numeric", month: "short", year: "numeric" });
  const rupees = (x) => `₹${x < 20 ? x.toFixed(1) : Math.round(x)}`;
  const share = (x) => `${Math.round(100 * x)}%`;
  const signed = (x) => { const t = Math.abs(100 * x).toFixed(1); return `${t === "0.0" ? "" : x > 0 ? "+" : "−"}${t}%`; };
  const file = () => files[state.food];
  const mandi = () => file().mandis.find((m) => m.id === state.mandi);
  const monday = () => time(file().mondays[state.week]);
  const week = () => mandi().weeks[state.week];
  const key = () => `${state.food}/${state.mandi}/${file().mondays[state.week]}`;
  // Price on a day counted from the forecast Monday. Null means no report, never 0.
  const priceOn = (m, day) => m.prices[(monday() - time(file().first)) / DAY + day] ?? null;

  // --- Why the model said so -------------------------------------------------------------------
  const SPAN = { 7: "in a week", 14: "in 2 weeks", 28: "in 4 weeks", 56: "in 8 weeks", 91: "in 3 months" };
  const moved = (who, v, when) => {
    const n = Math.round(100 * Math.abs(v));
    return n ? `${who} ${v > 0 ? "up" : "down"} ${n}% ${when}` : `${who} level ${when}`;
  };
  const beside = (v, up, down) => `${Math.round(100 * Math.abs(v))}% ${v >= 0 ? up : down}`;
  const WORDS = {
    commodity_key: (v, push) => `${title(state.food)} prices jump ${push > 0 ? "more" : "less"} often than the other foods`,
    latest_against_week: (v) => `The latest price is ${beside(v, "above", "below")} this week's average`,
    change_since_7: (v) => moved("The price is", v, SPAN[7]),
    change_since_14: (v) => moved("The price is", v, SPAN[14]),
    change_since_28: (v) => moved("The price is", v, SPAN[28]),
    change_since_56: (v) => moved("The price is", v, SPAN[56]),
    change_since_91: (v) => moved("The price is", v, SPAN[91]),
    change_since_364: (v) => moved("The price is", v, "on a year ago"),
    next_14_last_year: (v) => moved("Last year the price went", v, "in these 2 weeks"),
    against_year: (v) => `The price is ${beside(v, "above", "below")} its average for the year`,
    spread_28: (v) => `Daily prices have swung by about ${Math.round(100 * v)}% this month`,
    reports_28: (v) => `It reported a price on ${v} of the last 28 days`,
    state_since_7: (v) => moved("Prices in the state are", v, SPAN[7]),
    state_since_14: (v) => moved("Prices in the state are", v, SPAN[14]),
    state_since_28: (v) => moved("Prices in the state are", v, SPAN[28]),
    india_since_7: (v) => moved("Prices across India are", v, SPAN[7]),
    india_since_14: (v) => moved("Prices across India are", v, SPAN[14]),
    india_since_28: (v) => moved("Prices across India are", v, SPAN[28]),
    against_india: (v) => `It is ${beside(v, "dearer", "cheaper")} than the typical mandi`,
    day_of_year: () => `The time of year: ${say(monday(), { month: "long" })}`,
    days_to_festival: (v) => (v ? `The next festival is ${v} day${v === 1 ? "" : "s"} away` : "A festival falls today"),
    is_main_harvest: (v) => (v ? "It is a main harvest month" : "It is not a main harvest month"),
  };
  const title = (word) => word[0].toUpperCase() + word.slice(1);

  // --- The chart -------------------------------------------------------------------------------
  function drawChart(animate) {
    const svg = $("chart"), W = svg.clientWidth, H = svg.clientHeight, w = week(), m = mandi();
    if (!W) return;
    const shown = known(), edge = { l: 44, r: 14, t: 22, b: 30 };
    const x = (d) => edge.l + ((d + BEFORE) / (BEFORE + AFTER)) * (W - edge.l - edge.r);
    const points = [];
    for (let d = -BEFORE; d <= AFTER; d++) {
      const p = priceOn(m, d);
      if (p !== null && (d <= 0 || shown)) points.push([d, p]);
    }
    // Before the reveal, the scale must not give away the later prices.
    const all = points.map((p) => p[1]);
    if (w) all.push(w.base * JUMP, ...w.ranges.flat());
    if (!all.length) { svg.innerHTML = ""; return; }
    const top = Math.max(...all) * 1.06, step = niceStep(top / 4);
    const y = (v) => H - edge.b - (v / top) * (H - edge.t - edge.b);
    let out = "";
    for (let v = 0; v <= top; v += step) {
      out += `<line class="grid" x1="${edge.l}" x2="${W - edge.r}" y1="${y(v)}" y2="${y(v)}"/><text x="${edge.l - 8}" y="${y(v) + 4}" text-anchor="end">₹${v}</text>`;
    }
    for (const d of W < 480 ? [-56, -28, 28] : [-56, -42, -28, -14, 14, 28]) {
      out += `<text x="${x(d)}" y="${H - 8}" text-anchor="${d === AFTER ? "end" : d === -BEFORE ? "start" : "middle"}">${short(monday() + d * DAY)}</text>`;
    }
    out += `<line class="today" x1="${x(0)}" x2="${x(0)}" y1="${edge.t - 6}" y2="${H - edge.b}"/><text class="strong" x="${x(0)}" y="${H - 8}" text-anchor="middle">${short(monday())}</text>`;
    if (w) {
      const up = w.ranges.map((r, i) => `${x(HORIZONS[i])},${y(r[2])}`), low = w.ranges.map((r, i) => `${x(HORIZONS[i])},${y(r[0])}`).reverse();
      const start = `${x(0)},${y(w.base)}`, line = w.base * JUMP;
      out += `<polygon class="fan" points="${start} ${up.join(" ")} ${low.join(" ")}"/>`;
      out += `<line class="jump" x1="${x(0)}" x2="${x(14)}" y1="${y(line)}" y2="${y(line)}"/>`;
      out += `<polyline class="mid" points="${start} ${w.ranges.map((r, i) => `${x(HORIZONS[i])},${y(r[1])}`).join(" ")}"/>`;
      out += w.ranges.map((r, i) => `<circle class="middot" cx="${x(HORIZONS[i])}" cy="${y(r[1])}" r="5"/>`).join("");
    }
    const past = points.filter((p) => p[0] <= 0), later = points.filter((p) => p[0] > 0);
    out += `<g>${priceLine(past, x, y)}</g>`;
    if (later.length) out += `<g class="${animate ? "later" : ""}">${priceLine([...past.slice(-1), ...later], x, y)}</g>`;
    if (w) out += `<text class="strong halo" x="${x(0) + 7}" y="${y(w.base * JUMP) - 7}">Jump: over ${rupees(w.base * JUMP)}</text>`;
    svg.innerHTML = `${out}<line id="cross" class="cross" y1="${edge.t}" y2="${H - edge.b}" visibility="hidden"/>`;
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    svg.onpointermove = (e) => {
      const at = e.clientX - svg.getBoundingClientRect().left;
      const d = Math.round(((at - edge.l) / (W - edge.l - edge.r)) * (BEFORE + AFTER) - BEFORE);
      if (d < -BEFORE || d > AFTER) return hideTip();
      const p = d <= 0 || shown ? priceOn(m, d) : null, i = HORIZONS.indexOf(d);
      const lines = [long(monday() + d * DAY)];
      if (d <= 0 || shown) lines.push(p === null ? "No report" : `Price ${rupees(p)} per kg`);
      if (w && i >= 0) lines.push(`Forecast ${rupees(w.ranges[i][1])}, from ${rupees(w.ranges[i][0])} to ${rupees(w.ranges[i][2])}`);
      if (d > 0 && !shown && i < 0) lines.push("Make your call to see it");
      const tip = $("tip");
      tip.innerHTML = lines.map(esc).join("<br>");
      tip.hidden = false;
      tip.style.left = `${Math.min(Math.max(0, x(d) - tip.offsetWidth / 2), W - tip.offsetWidth)}px`;
      for (const end of ["x1", "x2"]) $("cross").setAttribute(end, x(d));
      $("cross").setAttribute("visibility", "visible");
    };
    svg.onpointerleave = hideTip;
  }
  const hideTip = () => { $("tip").hidden = true; $("cross")?.setAttribute("visibility", "hidden"); };
  const niceStep = (raw) => { const p = 10 ** Math.floor(Math.log10(raw)); return Math.max(1, [1, 2, 5, 10].find((n) => n * p >= raw) * p); };
  function priceLine(points, x, y) {
    // A gap of more than 4 days is left open, so missing prices look missing.
    let path = "", last = null;
    for (const [d, p] of points) { path += `${last === null || d - last > 4 ? "M" : "L"}${x(d)},${y(p)}`; last = d; }
    return `<path class="real" d="${path}"/>${points.map(([d, p]) => `<circle class="dot" cx="${x(d)}" cy="${y(p)}" r="2.6"/>`).join("")}`;
  }

  // --- The forecast panel ----------------------------------------------------------------------
  const known = () => key() in calls || !week() || week().jump === null;
  function drawPanel() {
    const w = week(), usual = summary[state.food].usual;
    $("why").hidden = $("call").hidden = !w;
    if (!w) {
      $("chance").innerHTML = `<p class="result">No forecast this week</p><p>This mandi reported fewer than 3 prices in the week, so the model does not guess.</p>`;
      return;
    }
    $("chance").innerHTML = `<div class="number"><b>${share(w.chance)}</b><span>chance of a jump<br>by ${short(monday() + 14 * DAY)}</span></div>
      <div class="meter"><i style="width:${100 * w.chance}%"></i><u style="left:${100 * usual}%"></u></div>
      <p class="meter-text">The mark shows a usual week for ${state.food}: ${share(usual)}. A jump means over ${rupees(w.base * JUMP)} per kg, 30% above this week's average of ${rupees(w.base)}.</p>`;
    $("why").innerHTML = `<h4>What moved the forecast most</h4><ul class="why">${w.why.map(([name, v, push]) =>
      `<li class="${push > 0 ? "up" : "down"}"><b>${push > 0 ? "▲ Raises" : "▼ Lowers"}</b><span>${esc(WORDS[name](v, push))}</span></li>`).join("")}</ul>`;
    drawCall(w);
  }
  function drawCall(w) {
    const box = $("call"), end = short(monday() + 14 * DAY);
    if (w.jump === null) {
      box.innerHTML = `<p class="result">We cannot say what happened</p><p>There were fewer than 6 reports in the next 14 days, so this week was left out of the test.</p>`;
      return;
    }
    if (!(key() in calls)) {
      box.innerHTML = `<h4>Your call: will it jump by ${end}?</h4><div class="choices"><button type="button" data-call="yes">It will jump</button><button type="button" data-call="no">It won't</button></div><button type="button" class="link" data-call="skip">Just show me</button>`;
      return;
    }
    const jumped = w.jump > 0, { mine } = calls[key()], alarm = w.chance >= ALARM;
    const what = jumped ? `It jumped on ${short(monday() + w.jump * DAY)}` : "It did not jump";
    const you = mine === "skip" ? "" : (mine === "yes") === jumped ? "You called it. " : "You missed this one. ";
    const model = alarm === jumped ? (alarm ? "The model raised the alarm, rightly." : "The model stayed quiet, rightly.") : alarm ? "The model raised a false alarm." : "The model missed it.";
    const t = tally();
    box.innerHTML = `<p class="result">${what}</p><p>${you}${model}</p>${t.n ? `<div class="tally"><span>You <b>${t.you}</b> of ${t.n}</span><span>Model <b>${t.model}</b> of ${t.n}</span><button type="button" class="link" id="reset">Start over</button></div>` : "<br>"}<button type="button" class="solid" id="next">Try another week</button>`;
  }
  function tally() {
    const t = { n: 0, you: 0, model: 0 };
    for (const { mine, you, model } of Object.values(calls)) {
      if (mine === "skip") continue;
      t.n++;
      t.you += you;
      t.model += model;
    }
    return t;
  }
  function drawNumbers() {
    const w = week(), shown = known();
    $("numbers").innerHTML = w ? `<tr><th>Rupees per kg</th><th>Low</th><th>Middle</th><th>High</th><th>Real</th></tr>${w.ranges.map((r, i) =>
      `<tr><td>${short(monday() + HORIZONS[i] * DAY)}</td>${r.map((v) => `<td>${v.toFixed(1)}</td>`).join("")}<td>${shown ? w.later[i]?.toFixed(1) ?? "not known" : "hidden"}</td></tr>`).join("")}` : "";
  }

  // --- Every mandi -----------------------------------------------------------------------------
  function drawList() {
    const rows = file().mandis.map((m) => ({ m, w: m.weeks[state.week] })).sort((a, b) => (b.w?.chance ?? -1) - (a.w?.chance ?? -1));
    const some = rows.filter((r) => r.w && r.w.jump !== null), alarms = some.filter((r) => r.w.chance >= ALARM);
    const right = alarms.filter((r) => r.w.jump > 0).length, jumps = some.filter((r) => r.w.jump > 0).length;
    $("mandis-title").textContent = `Every ${state.food} mandi on ${long(monday())}`;
    $("mandis-sub").textContent = state.open
      ? `${jumps} of ${some.length} jumped within 14 days. The model raised ${alarms.length ? `${alarms.length} alarm${alarms.length === 1 ? "" : "s"} (a chance of 1 in 3 or more), and ${right} ${right === 1 ? "was" : "were"} right` : "no alarms"}.`
      : "Highest chance of a jump first. Choose one to open it above.";
    $("outcomes").textContent = state.open ? "Hide what happened" : "Show what happened";
    $("outcomes").setAttribute("aria-pressed", state.open);
    $("list").className = state.open ? "open" : "";
    $("list").innerHTML = rows.map(({ m, w }) => {
      const out = !w ? "" : w.jump === null ? "Not known" : w.jump ? `▲ Day ${w.jump}` : "No jump";
      return `<li><button type="button" data-mandi="${m.id}" aria-current="${m.id === state.mandi}"><span>${esc(m.name)}<small>${esc(m.state)}</small></span>${w
        ? `<span class="bar"><i style="width:${100 * w.chance}%"></i></span><span class="pc">${share(w.chance)}</span>${state.open ? `<span class="out ${w.jump ? "yes" : ""}">${out}</span>` : ""}`
        : '<span class="none">Too few reports for a forecast</span>'}</button></li>`;
    }).join("");
  }

  // --- Scorecard -------------------------------------------------------------------------------
  function drawScores() {
    $("verdicts").innerHTML = FOODS.map((food) => {
      const s = summary[food], held = Object.values(s.inside);
      return `<article class="${food === state.food ? "on" : ""}"><h3>${title(food)}</h3><p>${s.passes ? "✓ Passes our rule" : "✗ Does not pass our rule"}</p><dl>
        <div><dd>${share(s.right)}</dd><dt>of ${s.alarms} alarms were right</dt></div>
        <div><dd>${share(s.caught)}</dd><dt>of ${s.jumps} jumps were caught</dt></div>
        <div><dd>${Math.round(100 * Math.min(...held))}–${share(Math.max(...held))}</dd><dt>of prices fell in the range. Target: 80%</dt></div></dl></article>`;
    }).join("");
    const s = summary[state.food], scores = s.scores[state.days], names = Object.keys(METHODS).sort((a, b) => scores[b][0] - scores[a][0]);
    for (const b of document.querySelectorAll("[data-days]")) b.setAttribute("aria-pressed", b.dataset.days === state.days);
    $("rivals-title").textContent = `Against the rivals, for ${state.food}`;
    const top = Math.max(...names.map((n) => scores[n][2])) * 1.04;
    $("rivals").innerHTML = rows(names.map((n) => [n, METHODS[n], scores[n], scores[n][0].toFixed(2)]), 0, top, scores.guessing, `Guessing ${scores.guessing.toFixed(2)}`);
    const money = Object.keys(RULES).map((n) => [n, RULES[n], s.money[n], signed(s.money[n][0])]);
    const low = Math.min(...money.map((m) => m[2][1])) * 1.05, high = Math.max(...money.map((m) => m[2][2])) * 1.05;
    $("money-title").textContent = `Would acting on it save money on ${state.food}?`;
    $("money").innerHTML = rows(money, low, high, 0, "No saving");
    const ours = s.money.lightgbm;
    $("money-line").textContent = ours[0] === 0
      ? `For ${state.food}, our model's chance never got high enough to buy early, so it saved nothing.`
      : ours[1] > 0 ? "Our model saved money, by more than luck could explain."
      : "Our model's saving could be luck: its line crosses the no-saving mark.";
  }
  function rows(data, low, high, mark, label) {
    const at = (v) => (100 * (v - low)) / (high - low);
    return `<div class="rows">${data.map(([name, words, [v, a, b], text]) =>
      `<div class="${name === "lightgbm" ? "main" : ""}"><span>${words}</span><span class="track"><u style="left:${at(mark)}%"></u><i style="left:${at(a)}%;width:${at(b) - at(a)}%"></i><b style="left:${at(v)}%"></b></span><output>${text}</output></div>`).join("")}
      <div class="axis"><span style="position:static;transform:none"></span><div><span style="left:${Math.min(86, Math.max(14, at(mark)))}%">${label}</span></div><span></span></div></div>`;
  }

  // --- Moving around ---------------------------------------------------------------------------
  function drawControls() {
    const groups = {};
    for (const m of file().mandis) (groups[m.state] ||= []).push(m);
    $("mandi").innerHTML = Object.entries(groups).map(([place, list]) =>
      `<optgroup label="${esc(place)}">${list.map((m) => `<option value="${m.id}">${esc(m.name)}</option>`).join("")}</optgroup>`).join("");
    $("mandi").value = state.mandi;
    $("monday").innerHTML = file().mondays.map((d, i) => `<option value="${i}">${long(time(d))}</option>`).join("");
    $("monday").value = state.week;
    $("before").disabled = state.week === 0;
    $("after").disabled = state.week === file().mondays.length - 1;
    for (const b of document.querySelectorAll("[data-pick]")) b.setAttribute("aria-pressed", b.dataset.pick === state.food);
  }
  function draw(animate) {
    const m = mandi();
    document.documentElement.dataset.food = state.food;
    drawControls();
    $("chart-title").textContent = `${title(state.food)} at ${m.name}, ${m.state}`;
    $("chart-sub").textContent = `Rupees per kg, 8 weeks before and 4 weeks after ${long(monday())}`;
    drawPanel();
    drawChart(animate);
    drawNumbers();
    drawList();
    drawScores();
    hideTip();
    history.replaceState(null, "", `#${key()}`);
  }
  async function load(name) {
    const answer = await fetch(`saved/${name}.json`);
    if (!answer.ok) throw new Error(`${name}: ${answer.status}`);
    return answer.json();
  }
  async function go(change) {
    const next = { ...state, ...change };
    try {
      summary ||= await load("summary");
      files[next.food] ||= await load(next.food);
    } catch {
      $("problem").textContent = "The saved forecasts could not be loaded. Check your connection and reload the page.";
      $("problem").hidden = false;
      return;
    }
    $("problem").hidden = true;
    Object.assign(state, next);
    const f = file();
    if (!f.mandis.some((m) => m.id === state.mandi)) state.mandi = f.mandis[0].id;
    state.week = Math.min(Math.max(0, state.week), f.mondays.length - 1);
    draw(false);
  }
  function random() {
    const open = file().mandis.flatMap((m) => m.weeks.map((w, i) => [m.id, i, w])).filter(([id, i, w]) => w && w.jump !== null && !(`${state.food}/${id}/${file().mondays[i]}` in calls));
    if (!open.length) return;
    const [id, i] = open[Math.floor(Math.random() * open.length)];
    go({ mandi: id, week: i, open: false });
  }
  function call(mine) {
    const w = week(), jumped = w.jump > 0;
    calls[key()] = { mine, you: (mine === "yes") === jumped, model: w.chance >= ALARM === jumped };
  }
  function keep() { try { localStorage.setItem("mandiwatch-calls", JSON.stringify(calls)); } catch { /* private mode */ } }

  async function fromLink() {
    const [food, id, day] = decodeURIComponent(location.hash.slice(1)).split("/");
    if (!FOODS.includes(food) || !day) return false;
    await go({ food });
    const i = file()?.mondays.indexOf(day) ?? -1;
    if (file()) await go({ mandi: +id, week: i < 0 ? state.week : i });
    return true;
  }

  document.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b || !summary) return;
    if (b.dataset.pick) go({ food: b.dataset.pick, open: false });
    else if (b.dataset.days) { state.days = b.dataset.days; drawScores(); }
    else if (b.dataset.mandi) { go({ mandi: +b.dataset.mandi }); $("replay").scrollIntoView(); }
    else if (b.dataset.call) { call(b.dataset.call); keep(); draw(true); $("next").focus({ preventScroll: true }); }
    else if (b.id === "before" || b.id === "after") go({ week: state.week + (b.id === "after" ? 1 : -1), open: false });
    else if (b.id === "random" || b.id === "next") random();
    else if (b.id === "reset") { calls = {}; keep(); draw(false); }
    else if (b.id === "outcomes") { state.open = !state.open; drawList(); }
  });
  $("mandi").addEventListener("change", (e) => go({ mandi: +e.target.value }));
  $("monday").addEventListener("change", (e) => go({ week: +e.target.value, open: false }));
  addEventListener("hashchange", fromLink);
  const watch = new ResizeObserver(() => file() && drawChart(false));
  watch.observe($("chart"));
  // A plain starting point, not a week picked because the model did well.
  fromLink().then((found) => found || go({ food: "tomato", week: 0 }));
}
