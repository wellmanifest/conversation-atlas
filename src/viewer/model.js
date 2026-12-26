/* Time, state and gaps of one view. No DOM here, so Node can test it. All times are in milliseconds, UTC. */
"use strict";
const AtlasModel = (() => {
  const HOUR = 3600000;
  const DAY = 24 * HOUR;
  // A month has no fixed length. This value only sizes the window; the ticks follow the calendar.
  const UNIT = { hour: HOUR, day: DAY, week: 7 * DAY, month: 30 * DAY };
  const MAX_TICKS = 24;
  const KINDS = ["decision", "gap", "result", "history"];
  const ms = (timestamp) => Date.parse(timestamp);

  function prepare(view) {
    const byTime = (a, b) => a.t - b.t;
    return {
      ...view,
      start: ms(view.timeline.rangeStart),
      end: ms(view.timeline.rangeEnd),
      series: view.series.map((point) => ({ ...point, t: ms(point.timestamp) })).sort(byTime),
      events: view.events.map((event) => ({ ...event, t: ms(event.timestamp) })).sort(byTime),
    };
  }

  /** A window of the wanted length that stays inside the range. */
  function windowAt(view, from, length) {
    const size = Math.min(length, view.end - view.start);
    const start = Math.min(Math.max(from, view.start), view.end - size);
    return { from: start, to: start + size };
  }

  /** The unit sets the grid. A window with too many grid lines is narrowed around the cursor. */
  function scaleWindow(view, current, cursor, unit) {
    let length = current.to - current.from;
    if (length < UNIT[unit]) length = view.end - view.start;
    if (length > MAX_TICKS * UNIT[unit]) {
      length = MAX_TICKS * UNIT[unit];
      return windowAt(view, cursor - length / 2, length);
    }
    return windowAt(view, current.from, length);
  }

  function ticks({ from, to }, unit) {
    const result = [];
    const date = new Date(from);
    date.setUTCMinutes(0, 0, 0);
    if (unit !== "hour") date.setUTCHours(0);
    if (unit === "week") date.setUTCDate(date.getUTCDate() - ((date.getUTCDay() + 6) % 7));
    if (unit === "month") date.setUTCDate(1);
    while (date.getTime() <= to) {
      if (date.getTime() >= from) result.push(date.getTime());
      if (unit === "month") date.setUTCMonth(date.getUTCMonth() + 1);
      else date.setTime(date.getTime() + UNIT[unit]);
    }
    if (!result.length) result.push(from); // shorter than one unit: name at least the start
    const every = Math.ceil(result.length / MAX_TICKS);
    return result.filter((_, index) => index % every === 0);
  }

  /** Runs of neighbouring observed points. A missing point always breaks the line. */
  function segments(series) {
    const runs = [[]];
    for (const point of series) {
      if (point.state === "observed") runs[runs.length - 1].push(point);
      else runs.push([]);
    }
    return runs.filter((run) => run.length);
  }

  /** Where the value is not known: from the last point before to the first point after. */
  function holes(series) {
    const result = [];
    series.forEach((point, index) => {
      if (point.state === "observed") return;
      const before = series[index - 1] ?? point;
      const after = series[index + 1] ?? point;
      const last = result[result.length - 1];
      if (last && index && series[index - 1].state === "missing") last.to = after.t;
      else result.push({ from: before.t, to: after.t });
    });
    return result;
  }

  /** What was known at one moment. `value` is null when the newest measurement is missing. */
  function stateAt(view, t) {
    const past = view.events.filter((event) => event.t <= t);
    const point = view.series.filter((item) => item.t <= t).pop() ?? null;
    return {
      point,
      value: point && point.state === "observed" ? point.value : null,
      kinds: Object.fromEntries(KINDS.map((kind) => {
        const items = past.filter((event) => event.kind === kind);
        return [kind, { count: items.length, last: items[items.length - 1] ?? null }];
      })),
    };
  }

  function completeness(view) {
    const missing = (items) => items.filter((item) => item.state === "missing").length;
    const lastRecord = Math.max(...view.events.map((event) => event.t), ...view.series.filter((point) => point.state === "observed").map((point) => point.t));
    const result = {
      seriesMissing: missing(view.series), seriesTotal: view.series.length,
      radarMissing: missing(view.radar.dimensions), radarTotal: view.radar.dimensions.length,
      lastRecord: Number.isFinite(lastRecord) ? lastRecord : null,
    };
    return { ...result, complete: !result.seriesMissing && !result.radarMissing && result.lastRecord === view.end };
  }

  /** One step of the playback: a hundredth of the window. The window turns like a page. */
  function step(view, current, cursor) {
    const length = current.to - current.from;
    const next = Math.min(cursor + length / 100, view.end);
    const inside = next >= current.from && next <= current.to;
    return { cursor: next, window: inside ? current : windowAt(view, next, length), ended: next >= view.end };
  }

  return { KINDS, UNIT, completeness, holes, prepare, scaleWindow, segments, stateAt, step, ticks, windowAt };
})();
if (typeof module !== "undefined") module.exports = AtlasModel;
