"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const M = require("../src/viewer/model.js");

const HOUR = M.UNIT.hour;
const at = (day, hour = 0) => Date.UTC(2026, 11, day, hour);
const iso = (t) => new Date(t).toISOString();
const point = (t, value) => ({ timestamp: iso(t), value, state: value === null ? "missing" : "observed" });
const event = (id, t, kind) => ({ id, timestamp: iso(t), kind, participantId: "p", summary: id });
const view = (series, events = [], from = at(1), to = at(31), dimensions = [{ name: "a", value: 1, state: "observed" }]) =>
  M.prepare({ timeline: { rangeStart: iso(from), rangeEnd: iso(to) }, series, events, radar: { dimensions } });

test("a missing measurement breaks the line and leaves a hole, a real zero does neither", () => {
  const gap = view([point(at(2), 5), point(at(3), null), point(at(4), null), point(at(5), 0)]);
  assert.deepEqual(M.segments(gap.series).map((run) => run.map((item) => item.value)), [[5], [0]]);
  assert.deepEqual(M.holes(gap.series), [{ from: at(2), to: at(5) }]);
  const zero = view([point(at(2), 5), point(at(3), 0), point(at(4), 5)]);
  assert.equal(M.segments(zero.series).length, 1);
  assert.deepEqual(M.holes(zero.series), []);
});

test("the state at a moment holds only the past and never invents a value", () => {
  const item = view([point(at(2), 0), point(at(4), null)], [event("late", at(5), "gap"), event("early", at(3), "gap")]);
  assert.equal(M.stateAt(item, at(1)).value, null);
  assert.equal(M.stateAt(item, at(1)).point, null);
  assert.equal(M.stateAt(item, at(3)).value, 0);
  assert.equal(M.stateAt(item, at(3)).kinds.gap.last.id, "early");
  assert.equal(M.stateAt(item, at(4)).value, null);
  assert.equal(M.stateAt(item, at(5)).kinds.gap.count, 2);
  assert.equal(M.stateAt(item, at(5)).kinds.result.last, null);
});

test("grid lines follow the calendar in UTC", () => {
  const window = { from: at(1, 5), to: at(31) };
  assert.equal(M.ticks({ from: at(1, 5), to: at(1, 9) }, "hour").length, 5);
  assert.equal(M.ticks({ from: at(1, 5), to: at(4) }, "day")[0], at(2));
  assert.deepEqual(M.ticks(window, "week"), [at(7), at(14), at(21), at(28)]); // Mondays
  assert.deepEqual(M.ticks({ from: Date.UTC(2027, 0, 15), to: Date.UTC(2027, 3, 1) }, "month"), [1, 2, 3].map((month) => Date.UTC(2027, month, 1)));
  assert.deepEqual(M.ticks({ from: at(2), to: at(5) }, "month"), [at(2)]);
  assert.ok(M.ticks(window, "hour").length <= 24);
});

test("a small unit narrows the window around the cursor and stays in the range", () => {
  const item = view([point(at(2), 1)]);
  const all = { from: item.start, to: item.end };
  assert.deepEqual(M.scaleWindow(item, all, at(10, 12), "hour"), { from: at(10), to: at(11) });
  assert.deepEqual(M.scaleWindow(item, all, item.end, "hour"), { from: at(30), to: at(31) });
  assert.deepEqual(M.scaleWindow(item, { from: at(10), to: at(11) }, at(10), "month"), all);
  assert.deepEqual(M.scaleWindow(item, { from: at(10), to: at(12) }, at(10), "day"), { from: at(10), to: at(12) });
});

test("playback moves evenly, turns the page and stops at the end", () => {
  const item = view([point(at(2), 1)]);
  let window = { from: at(1), to: at(11) };
  let cursor = item.start;
  let ended = false;
  let steps = 0;
  while (!ended && steps < 1000) {
    const next = M.step(item, window, cursor);
    if (!next.ended) assert.ok(Math.abs(next.cursor - cursor - 2.4 * HOUR) < 1);
    assert.ok(next.cursor >= next.window.from && next.cursor <= next.window.to);
    assert.equal(next.window.to - next.window.from, 10 * M.UNIT.day);
    ({ cursor, window, ended } = next);
    steps += 1;
  }
  assert.equal(cursor, item.end);
  assert.ok(steps >= 300 && steps <= 301);
});

test("a record is complete only with every value and an entry at its end", () => {
  const events = [event("last", at(31), "result")];
  assert.equal(M.completeness(view([point(at(2), 0)], events)).complete, true);
  assert.equal(M.completeness(view([point(at(2), 0)])).complete, false);
  assert.equal(M.completeness(view([point(at(2), null)], events)).complete, false);
  assert.equal(M.completeness(view([point(at(2), 0)], events, at(1), at(31), [{ name: "a", value: null, state: "missing" }])).complete, false);
  assert.equal(M.completeness(view([point(at(2), null)])).lastRecord, null);
});
