/* Draws the view and handles the controls. Every text from the document goes in with textContent. */
(() => {
  "use strict";
  const TEXT = {
    en: {
      from: "From", to: "To", whole: "Whole range", timeline: "Timeline (UTC)", state: "State at the chosen moment", radar: "Radar, whole range",
      table: "All entries as a table", disclaimer: "This picture is not evidence and authorizes no work.", play: "Play", pause: "Pause", noData: "no data",
      side_by_side: "Side by side", presentation_70_30: "Presentation 70/30", hour: "Hour", day: "Day", week: "Week", month: "Month",
      decision: "Decision", gap: "Gap", result: "Result", history: "History", none: "none yet", measured: "measured", moment: "Moment",
      incomplete: "Incomplete record.", complete: "Complete record.", missingSeries: "Missing measurements", missingRadar: "missing radar values", lastRecord: "last entry",
      headers: ["Time (UTC)", "Kind", "Participant", "Content"], measurement: "Measurement",
    },
    pl: {
      from: "Od", to: "Do", whole: "Cały zakres", timeline: "Oś czasu (UTC)", state: "Stan w wybranej chwili", radar: "Radar, cały zakres",
      table: "Wszystkie wpisy w tabeli", disclaimer: "Ten obraz nie jest dowodem i nie upoważnia do żadnej pracy.", play: "Odtwórz", pause: "Pauza", noData: "brak danych",
      side_by_side: "Obok siebie", presentation_70_30: "Prezentacja 70/30", hour: "Godzina", day: "Dzień", week: "Tydzień", month: "Miesiąc",
      decision: "Ustalenie", gap: "Luka", result: "Wynik", history: "Historia", none: "jeszcze brak", measured: "pomiar", moment: "Chwila",
      incomplete: "Zapis niepełny.", complete: "Zapis pełny.", missingSeries: "Brakujące pomiary", missingRadar: "brakujące wartości radaru", lastRecord: "ostatni wpis",
      headers: ["Czas (UTC)", "Rodzaj", "Uczestnik", "Treść"], measurement: "Pomiar",
    },
  };
  const M = AtlasModel;
  const language = navigator.language.toLowerCase().startsWith("pl") ? "pl" : "en";
  const T = TEXT[language];
  const $ = (id) => document.getElementById(id);
  const view = M.prepare(JSON.parse($("view").textContent));
  const { axes } = view;
  const state = {
    layout: view.layout, scale: view.timeline.scale, cursor: view.end, timer: null, hidden: new Set(),
    window: M.scaleWindow(view, { from: view.start, to: view.end }, view.end, view.timeline.scale),
  };

  const time = (t, options) => new Intl.DateTimeFormat(language, { timeZone: "UTC", ...options }).format(t);
  const full = (t) => time(t, { dateStyle: "medium", timeStyle: "short" });
  const amount = (value) => `${new Intl.NumberFormat(language).format(value)} ${axes.unit}`;
  const label = (kind) => view.legend.find((item) => item.kind === kind)?.label ?? T[kind];

  function html(tag, text, className) {
    const element = document.createElement(tag);
    if (text !== undefined) element.textContent = text;
    if (className) element.className = className;
    return element;
  }
  function draw(parent, tag, attributes, text) {
    const element = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
    if (text !== undefined) element.textContent = text;
    parent.append(element);
    return element;
  }
  /** Each kind has its own shape, so nobody has to rely on colour. */
  function mark(parent, kind, x, y) {
    const style = { fill: `var(--${kind})`, stroke: "var(--surface)", "stroke-width": 2 };
    if (kind === "decision") return draw(parent, "circle", { cx: x, cy: y, r: 7, ...style });
    if (kind === "history") return draw(parent, "circle", { cx: x, cy: y, r: 5, fill: "var(--surface)", stroke: "var(--history)", "stroke-width": 2 });
    const points = kind === "gap" ? [[0, -8], [8, 0], [0, 8], [-8, 0]] : [[0, -8], [8, 7], [-8, 7]];
    return draw(parent, "polygon", { points: points.map(([dx, dy]) => `${x + dx},${y + dy}`).join(" "), ...style });
  }
  function icon(kind) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    for (const [name, value] of Object.entries({ viewBox: "0 0 20 20", width: 16, height: 16, "aria-hidden": "true" })) svg.setAttribute(name, value);
    svg.style.width = "16px";
    mark(svg, kind, 10, 10);
    return svg;
  }

  function showTip(x, y, strong, text) {
    const tip = $("tip");
    tip.replaceChildren(html("b", strong), document.createTextNode(text));
    tip.hidden = false;
    tip.style.left = `${Math.max(8, Math.min(x + 14, innerWidth - tip.offsetWidth - 8))}px`;
    tip.style.top = `${y + tip.offsetHeight + 24 > innerHeight ? y - tip.offsetHeight - 14 : y + 14}px`;
  }
  const hideTip = () => { $("tip").hidden = true; };

  function chart() {
    const svg = $("chart");
    // Drawing again removes the focused mark, so remember it.
    const focused = document.activeElement?.dataset?.event;
    const width = Math.max(svg.clientWidth, 260);
    const left = 48;
    const right = width - 12;
    const top = 16;
    const bottom = 196;
    const lane = 70;
    const height = bottom + 34 + view.participants.length * lane;
    const { from, to } = state.window;
    const x = (t) => left + ((t - from) / (to - from)) * (right - left);
    const y = (value) => bottom - ((value - axes.min) / (axes.max - axes.min)) * (bottom - top);
    svg.replaceChildren();
    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.style.height = `${height}px`;
    svg.setAttribute("aria-label", T.timeline);
    const defs = draw(svg, "defs", {});
    const hatch = draw(defs, "pattern", { id: "hatch", width: 8, height: 8, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" });
    draw(hatch, "line", { x1: 0, y1: 0, x2: 0, y2: 8, stroke: "var(--hatch)", "stroke-width": 2 });
    draw(draw(defs, "clipPath", { id: "plot" }), "rect", { x: left - 9, y: 0, width: right - left + 18, height });
    draw(draw(defs, "clipPath", { id: "past" }), "rect", { x: left - 9, y: 0, width: Math.max(0, x(state.cursor) - left + 9), height });

    // The value axis always shows the whole scale of the document, whatever is visible.
    for (let index = 0; index <= 4; index += 1) {
      const value = axes.min + ((axes.max - axes.min) * index) / 4;
      draw(svg, "line", { x1: left, x2: right, y1: y(value), y2: y(value), stroke: "var(--line)" });
      draw(svg, "text", { x: left - 6, y: y(value) + 4, "text-anchor": "end" }, new Intl.NumberFormat(language, { maximumFractionDigits: 1 }).format(value));
    }
    draw(svg, "text", { x: left, y: 8 }, axes.unit);
    const marks = M.ticks(state.window, state.scale);
    let lastLabel = -Infinity;
    for (const t of marks) {
      draw(svg, "line", { x1: x(t), x2: x(t), y1: top, y2: height, stroke: "var(--line)" });
      const midnight = new Date(t).getUTCHours() === 0;
      const text = state.scale === "month" ? time(t, { month: "short", year: "numeric" })
        : state.scale === "hour" && !midnight ? time(t, { hour: "2-digit", minute: "2-digit" }) : time(t, { day: "numeric", month: "short" });
      if (x(t) - lastLabel < 62) continue;
      lastLabel = x(t);
      const nearEnd = x(t) > right - 30;
      draw(svg, "text", { x: nearEnd ? right : x(t), y: bottom + 18, "text-anchor": nearEnd ? "end" : "middle" }, text);
    }
    view.participants.forEach((person, index) => {
      const base = bottom + 34 + index * lane;
      draw(svg, "line", { x1: left, x2: right, y1: base + 56, y2: base + 56, stroke: "var(--line)" });
      draw(svg, "text", { class: "strong", x: left, y: base + 10 }, person.id === person.role ? person.id : `${person.id} (${person.role})`);
    });

    const plot = draw(svg, "g", { "clip-path": "url(#plot)" });
    for (const hole of M.holes(view.series)) {
      const [a, b] = [x(hole.from), Math.max(x(hole.to), x(hole.from) + 4)];
      draw(plot, "rect", { class: "hole", x: a, y: top, width: b - a, height: bottom - top, fill: "url(#hatch)", opacity: 0.45 });
      if (Math.min(b, right) - Math.max(a, left) < 76) continue;
      const middle = (Math.max(a, left) + Math.min(b, right)) / 2;
      draw(plot, "rect", { x: middle - 38, y: top + 8, width: 76, height: 20, rx: 4, fill: "var(--surface)" });
      draw(plot, "text", { class: "strong", x: middle, y: top + 22, "text-anchor": "middle" }, T.noData);
    }
    const value = (parent) => {
      for (const run of M.segments(view.series)) {
        draw(parent, "polyline", { points: run.map((point) => `${x(point.t)},${y(point.value)}`).join(" "), fill: "none", stroke: "var(--ink)", "stroke-width": 2, "stroke-linejoin": "round" });
        for (const point of run) draw(parent, "circle", { cx: x(point.t), cy: y(point.value), r: 4, fill: "var(--ink)", stroke: "var(--surface)", "stroke-width": 2 });
      }
    };
    value(draw(plot, "g", { opacity: 0.25 }));
    value(draw(draw(plot, "g", { "clip-path": "url(#past)" }), "g", {}));

    view.participants.forEach((person, index) => {
      let previous = -Infinity;
      let level = 0;
      for (const event of view.events) {
        if (event.participantId !== person.id || state.hidden.has(event.kind) || event.t < from || event.t > to) continue;
        level = x(event.t) - previous < 16 ? (level + 1) % 3 : 0;
        previous = x(event.t);
        const cy = bottom + 90 + index * lane - level * 15;
        const group = draw(plot, "g", { tabindex: 0, role: "button", opacity: event.t <= state.cursor ? 1 : 0.25, "aria-label": `${label(event.kind)}, ${full(event.t)}, ${person.id}: ${event.summary}` });
        group.dataset.event = event.id;
        draw(group, "circle", { cx: x(event.t), cy, r: 12, fill: "transparent" });
        mark(group, event.kind, x(event.t), cy);
        const tip = () => { const box = group.getBoundingClientRect(); showTip(box.right, box.top, event.summary, `${label(event.kind)}, ${full(event.t)}`); };
        group.addEventListener("pointerenter", tip);
        group.addEventListener("focus", tip);
        group.addEventListener("pointerleave", hideTip);
        group.addEventListener("blur", hideTip);
        const choose = (input) => { input.stopPropagation(); input.preventDefault(); moveTo(event.t); };
        group.addEventListener("click", choose);
        group.addEventListener("keydown", (input) => { if (input.key === "Enter" || input.key === " ") choose(input); });
      }
    });
    if (state.cursor >= from && state.cursor <= to) {
      draw(plot, "line", { id: "cursor", x1: x(state.cursor), x2: x(state.cursor), y1: top, y2: height, stroke: "var(--ink)", "stroke-dasharray": "4 3", "pointer-events": "none" });
    }
    const timeAt = (input) => {
      const box = svg.getBoundingClientRect();
      const position = ((input.clientX - box.left) / box.width) * width;
      return Math.min(Math.max(from + ((position - left) / (right - left)) * (to - from), from), to);
    };
    svg.onclick = (input) => moveTo(timeAt(input));
    svg.onpointermove = (input) => {
      if (input.target.closest("[data-event]")) return;
      const near = view.series.filter((point) => point.t >= from && point.t <= to).sort((a, b) => Math.abs(a.t - timeAt(input)) - Math.abs(b.t - timeAt(input)))[0];
      if (near) showTip(input.clientX, input.clientY, near.state === "observed" ? amount(near.value) : T.noData, full(near.t));
    };
    svg.onpointerleave = hideTip;
    if (focused) [...svg.querySelectorAll("[data-event]")].find((item) => item.dataset.event === focused)?.focus({ preventScroll: true });
  }

  function radar() {
    const svg = $("radar");
    const { dimensions } = view.radar;
    const width = Math.max(svg.clientWidth, 200);
    const radius = Math.min(width / 2 - 70, 120);
    const centre = { x: width / 2, y: radius + 40 };
    const at = (index, share) => {
      const angle = (index / dimensions.length) * 2 * Math.PI - Math.PI / 2;
      return { x: centre.x + Math.cos(angle) * radius * share, y: centre.y + Math.sin(angle) * radius * share };
    };
    const share = (value) => Math.min(Math.max((value - axes.min) / (axes.max - axes.min), 0), 1);
    svg.replaceChildren();
    svg.setAttribute("viewBox", `0 0 ${width} ${2 * radius + 80}`);
    svg.style.height = `${2 * radius + 80}px`;
    svg.setAttribute("aria-label", `${T.radar}: ${dimensions.map((item) => `${item.name} ${item.state === "observed" ? amount(item.value) : T.noData}`).join(", ")}`);
    for (const ring of [0.25, 0.5, 0.75, 1]) draw(svg, "circle", { cx: centre.x, cy: centre.y, r: radius * ring, fill: "none", stroke: "var(--line)" });
    const known = dimensions.map((item, index) => (item.state === "observed" ? at(index, share(item.value)) : null));
    if (known.length > 2 && known.every(Boolean)) draw(svg, "polygon", { points: known.map((p) => `${p.x},${p.y}`).join(" "), fill: "var(--ink)", "fill-opacity": 0.1, stroke: "none" });
    dimensions.forEach((item, index) => {
      const edge = at(index, 1);
      const observed = item.state === "observed";
      draw(svg, "line", { x1: centre.x, y1: centre.y, x2: edge.x, y2: edge.y, stroke: observed ? "var(--line)" : "var(--hatch)", "stroke-width": observed ? 1 : 2, "stroke-dasharray": observed ? "none" : "3 4" });
      const next = (index + 1) % dimensions.length;
      if (next !== index && known[index] && known[next]) draw(svg, "line", { x1: known[index].x, y1: known[index].y, x2: known[next].x, y2: known[next].y, stroke: "var(--ink)", "stroke-width": 2 });
      const place = at(index, 1 + 16 / radius);
      const anchor = Math.abs(place.x - centre.x) < 4 ? "middle" : place.x > centre.x ? "start" : "end";
      const down = place.y > centre.y + 4 ? 12 : place.y < centre.y - 4 ? -14 : 0;
      draw(svg, "text", { class: "strong", x: place.x, y: place.y + down, "text-anchor": anchor }, item.name);
      draw(svg, "text", { x: place.x, y: place.y + down + 14, "text-anchor": anchor }, observed ? amount(item.value) : T.noData);
    });
    for (const point of known.filter(Boolean)) draw(svg, "circle", { cx: point.x, cy: point.y, r: 5, fill: "var(--ink)", stroke: "var(--surface)", "stroke-width": 2 });
  }

  function summary() {
    const now = M.stateAt(view, state.cursor);
    $("value").textContent = now.value === null ? T.noData : amount(now.value);
    $("value-note").textContent = now.point ? `${T.measured}: ${full(now.point.t)}` : "";
    $("kinds").replaceChildren(...M.KINDS.flatMap((kind) => {
      const { count, last } = now.kinds[kind];
      const name = html("dt");
      name.append(icon(kind), document.createTextNode(`${label(kind)}: ${count}`));
      const text = html("dd", last ? last.summary : T.none);
      if (last) text.append(html("div", `${full(last.t)}, ${last.participantId}`, "muted"));
      else text.className = "muted";
      return [name, text];
    }));
  }

  function controls() {
    $("main").dataset.layout = state.layout;
    for (const button of document.querySelectorAll("[data-layout-choice]")) button.setAttribute("aria-pressed", button.dataset.layoutChoice === state.layout);
    for (const button of document.querySelectorAll("[data-scale]")) button.setAttribute("aria-pressed", button.dataset.scale === state.scale);
    for (const button of document.querySelectorAll("[data-kind]")) button.setAttribute("aria-pressed", !state.hidden.has(button.dataset.kind));
    $("from").value = new Date(state.window.from).toISOString().slice(0, 16);
    $("to").value = new Date(state.window.to).toISOString().slice(0, 16);
    $("play").textContent = state.timer === null ? T.play : T.pause;
    $("seek").value = Math.round(((state.cursor - view.start) / (view.end - view.start)) * 1000);
    $("seek").setAttribute("aria-valuetext", full(state.cursor));
    $("clock").textContent = full(state.cursor);
  }
  function render() { controls(); chart(); summary(); }

  function pause() { clearInterval(state.timer); state.timer = null; }
  function moveTo(t) {
    pause();
    state.cursor = t;
    if (t < state.window.from || t > state.window.to) {
      const length = state.window.to - state.window.from;
      state.window = M.windowAt(view, t - length / 2, length);
    }
    render();
  }
  function tick() {
    const next = M.step(view, state.window, state.cursor);
    Object.assign(state, { cursor: next.cursor, window: next.window });
    if (next.ended) pause();
    render();
  }
  function play() {
    if (state.timer !== null) { pause(); render(); return; }
    if (state.cursor >= view.end) {
      state.cursor = view.start;
      state.window = M.windowAt(view, view.start, state.window.to - state.window.from);
    }
    state.timer = setInterval(tick, Math.max(view.timeline.playback.sliderMs, view.timeline.playback.minSliderMs));
    render();
  }

  function button(parent, text, data, act) {
    const element = html("button", text);
    element.type = "button";
    Object.assign(element.dataset, data);
    element.addEventListener("click", () => { act(); render(); });
    parent.append(element);
    return element;
  }

  document.documentElement.lang = language;
  document.title = $("title").textContent = view.viewId;
  $("period").textContent = `${full(view.start)} – ${full(view.end)}`;
  for (const element of document.querySelectorAll("[data-text]")) element.textContent = T[element.dataset.text];
  $("seek").setAttribute("aria-label", T.moment);
  for (const layout of ["side_by_side", "presentation_70_30"]) button($("layouts"), T[layout], { layoutChoice: layout }, () => { state.layout = layout; $("main").dataset.layout = layout; radar(); });
  for (const scale of ["hour", "day", "week", "month"]) button($("scales"), T[scale], { scale }, () => { state.window = M.scaleWindow(view, state.window, state.cursor, scale); state.scale = scale; });
  for (const kind of M.KINDS) button($("legend"), label(kind), { kind }, () => { if (!state.hidden.delete(kind)) state.hidden.add(kind); }).prepend(icon(kind));
  $("whole").addEventListener("click", () => { state.window = { from: view.start, to: view.end }; render(); });
  $("play").addEventListener("click", play);
  $("seek").addEventListener("input", () => moveTo(view.start + ($("seek").value / 1000) * (view.end - view.start)));
  for (const id of ["from", "to"]) $(id).addEventListener("change", () => {
    const [from, to] = ["from", "to"].map((name) => Date.parse(`${$(name).value}Z`));
    if (from < to) state.window = { from: Math.max(from, view.start), to: Math.min(to, view.end) };
    if (state.window.from >= state.window.to) state.window = { from: view.start, to: view.end };
    render();
  });

  const whole = M.completeness(view);
  $("notice").replaceChildren(html("strong", whole.complete ? T.complete : T.incomplete), html("span",
    `${T.missingSeries}: ${whole.seriesMissing}/${whole.seriesTotal}, ${T.missingRadar}: ${whole.radarMissing}/${whole.radarTotal}, ${T.lastRecord}: ${whole.lastRecord === null ? T.noData : full(whole.lastRecord)}.`));
  const rows = [
    ...view.events.map((event) => [event.t, label(event.kind), event.participantId, event.summary]),
    ...view.series.map((point) => [point.t, T.measurement, "", point.state === "observed" ? amount(point.value) : T.noData]),
  ].sort((a, b) => a[0] - b[0]);
  const row = (cells, tag) => { const line = html("tr"); line.append(...cells.map((cell) => html(tag, cell))); return line; };
  $("table").append(row(T.headers, "th"), ...rows.map(([t, ...cells]) => row([full(t), ...cells], "td")));
  render();
  radar();
  let size = innerWidth;
  addEventListener("resize", () => { if (innerWidth !== size) { size = innerWidth; chart(); radar(); } });
})();
